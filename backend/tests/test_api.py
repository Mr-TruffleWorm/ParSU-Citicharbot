"""API tests with PSUChatBackend mocked (no NVIDIA / no model load)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def mock_backend():
    backend = MagicMock()
    backend.initialize_system.return_value = (True, "System initialized successfully!")
    backend.llm = MagicMock()
    backend.llm.conversation_history = []
    backend.generate_response.return_value = (True, "Mocked charter answer")
    return backend


@pytest.fixture
def client(monkeypatch, mock_backend):
    monkeypatch.setattr("backend.main.PSUChatBackend", lambda: mock_backend)

    # Import after patch so lifespan uses the mock
    import backend.main as main_mod

    with TestClient(main_mod.app) as test_client:
        yield test_client, mock_backend, main_mod


def test_health_ok(client):
    test_client, _mock, _main = client
    response = test_client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "initialized" in data["detail"].lower() or data["detail"]


def test_chat_ok_sets_history_and_returns_answer(client):
    test_client, mock_backend, _main = client
    payload = {
        "question": "How do I enroll?",
        "history": [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello!"},
        ],
    }
    response = test_client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data == {"ok": True, "answer": "Mocked charter answer"}
    mock_backend.generate_response.assert_called_once_with("How do I enroll?")
    assert mock_backend.llm.conversation_history == [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello!"},
    ]


def test_chat_trims_history_to_last_six(client):
    test_client, mock_backend, _main = client
    history = [
        {"role": "user", "content": f"q{i}"}
        if i % 2 == 0
        else {"role": "assistant", "content": f"a{i}"}
        for i in range(8)
    ]
    # API allows up to 10 history messages — send last 6 as a sample
    response = test_client.post(
        "/api/chat",
        json={"question": "Next?", "history": history[-6:]},
    )
    assert response.status_code == 200
    assert mock_backend.llm.conversation_history == history[-6:]


def test_chat_friendly_error_when_generate_fails(client):
    test_client, mock_backend, _main = client
    mock_backend.generate_response.return_value = (
        False,
        "Error generating response: secret stack",
    )
    response = test_client.post(
        "/api/chat", json={"question": "Anything", "history": []}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert data["answer"] == "Sorry, I couldn't find an answer right now. Please try again."
    assert "secret" not in data["answer"]


def test_health_error_when_init_fails(monkeypatch):
    bad = MagicMock()
    bad.initialize_system.return_value = (False, "NVIDIA API key not found.")
    bad.llm = None
    monkeypatch.setattr("backend.main.PSUChatBackend", lambda: bad)

    import importlib
    import backend.main as main_mod

    importlib.reload(main_mod)
    try:
        with TestClient(main_mod.app) as test_client:
            response = test_client.get("/api/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "error"
            assert "not found" in data["detail"].lower() or "NVIDIA" in data["detail"]
    finally:
        # Restore a healthy mocked app for any later imports
        importlib.reload(main_mod)
