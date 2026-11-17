const STORAGE_KEY = 'parsu-citicharbot-conversations'

export function createConversationId() {
  return `c_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`
}

export function createEmptyConversation() {
  return {
    id: createConversationId(),
    title: 'New chat',
    messages: [],
    updatedAt: Date.now(),
  }
}

export function sortConversations(list) {
  return [...list].sort((a, b) => b.updatedAt - a.updatedAt)
}

export function loadConversations() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return [createEmptyConversation()]

    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed) || parsed.length === 0) {
      return [createEmptyConversation()]
    }

    return parsed.map((item) => ({
      id: String(item.id || createConversationId()),
      title: String(item.title || 'New chat'),
      messages: Array.isArray(item.messages) ? item.messages : [],
      updatedAt: Number(item.updatedAt) || Date.now(),
    }))
  } catch {
    return [createEmptyConversation()]
  }
}

export function saveConversations(list) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list))
  } catch {
    // private mode / quota
  }
}

export function titleFromQuestion(question) {
  const text = question.trim()
  return text.length <= 40 ? text : `${text.slice(0, 40)}…`
}

/** Last 6 user/assistant turns before the newest user message. */
export function historyBeforeLastUser(messages) {
  let lastUserIdx = -1
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    if (messages[i].role === 'user') {
      lastUserIdx = i
      break
    }
  }

  const prior = lastUserIdx >= 0 ? messages.slice(0, lastUserIdx) : []
  return prior
    .filter((m) => m.role === 'user' || m.role === 'assistant')
    .slice(-6)
    .map((m) => ({ role: m.role, content: m.content }))
}
