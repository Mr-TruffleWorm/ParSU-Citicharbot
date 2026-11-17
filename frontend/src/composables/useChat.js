import { computed, ref } from 'vue'
import {
  createEmptyConversation,
  historyBeforeLastUser,
  loadConversations,
  saveConversations,
  sortConversations,
  titleFromQuestion,
} from '../lib/chatStorage.js'

const MAX_QUESTION = 1000
const REQUEST_TIMEOUT_MS = 60_000
const ERROR_REPLY = "Sorry, I couldn't find an answer right now. Please try again."

const conversations = ref(sortConversations(loadConversations()))
const activeId = ref(conversations.value[0].id)
const isWaiting = ref(false)
const lengthHint = ref('')
const abortController = ref(null)
const requestConversationId = ref(null)

function persist() {
  saveConversations(conversations.value)
}

function getActive() {
  return conversations.value.find((c) => c.id === activeId.value) || null
}

const activeConversation = computed(() => getActive())
const activeMessages = computed(() => getActive()?.messages ?? [])

function abortInFlight() {
  if (abortController.value) {
    abortController.value.abort()
    abortController.value = null
  }
  requestConversationId.value = null
  isWaiting.value = false
}

function newChat() {
  abortInFlight()
  const next = createEmptyConversation()
  conversations.value = sortConversations([next, ...conversations.value])
  activeId.value = next.id
  lengthHint.value = ''
  persist()
}

function selectChat(id) {
  if (id === activeId.value) return
  abortInFlight()
  activeId.value = id
  lengthHint.value = ''
}

function deleteChat(id) {
  if (requestConversationId.value === id) {
    abortInFlight()
  }

  const remaining = conversations.value.filter((c) => c.id !== id)
  if (remaining.length === 0) {
    const next = createEmptyConversation()
    conversations.value = [next]
    activeId.value = next.id
  } else {
    conversations.value = sortConversations(remaining)
    if (activeId.value === id) {
      activeId.value = conversations.value[0].id
    }
  }

  lengthHint.value = ''
  persist()
}

function pushError(conv) {
  conv.messages.push({
    role: 'assistant',
    content: ERROR_REPLY,
    ok: false,
  })
  conv.updatedAt = Date.now()
  conversations.value = sortConversations([...conversations.value])
  persist()
}

async function sendMessage(rawText, { isRetry = false } = {}) {
  const question = (rawText || '').trim()
  if (!question) return

  if (question.length > MAX_QUESTION) {
    lengthHint.value = `Questions must be ${MAX_QUESTION} characters or fewer.`
    return
  }
  lengthHint.value = ''

  const conv = getActive()
  if (!conv) return

  if (isWaiting.value) {
    abortInFlight()
  }

  if (!isRetry) {
    if (!conv.messages.some((m) => m.role === 'user')) {
      conv.title = titleFromQuestion(question)
    }
    conv.messages.push({ role: 'user', content: question })
    conv.updatedAt = Date.now()
    conversations.value = sortConversations([...conversations.value])
    persist()
  } else {
    const last = conv.messages[conv.messages.length - 1]
    if (last && last.role === 'assistant' && last.ok === false) {
      conv.messages.pop()
      persist()
    }
  }

  const controller = new AbortController()
  abortController.value = controller
  requestConversationId.value = conv.id
  isWaiting.value = true

  let timedOut = false
  const timeoutId = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, REQUEST_TIMEOUT_MS)

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({
        question,
        history: historyBeforeLastUser(conv.messages),
      }),
    })

    if (requestConversationId.value !== conv.id) return

    let data = null
    try {
      data = await res.json()
    } catch {
      data = null
    }

    if (!res.ok || !data || data.ok === false) {
      pushError(conv)
      return
    }

    conv.messages.push({
      role: 'assistant',
      content: String(data.answer || ''),
      ok: true,
    })
    conv.updatedAt = Date.now()
    conversations.value = sortConversations([...conversations.value])
    persist()
  } catch (err) {
    if (err?.name === 'AbortError') {
      if (timedOut && requestConversationId.value === conv.id) {
        pushError(conv)
      }
      return
    }
    if (requestConversationId.value === conv.id) {
      pushError(conv)
    }
  } finally {
    clearTimeout(timeoutId)
    if (requestConversationId.value === conv.id) {
      isWaiting.value = false
      abortController.value = null
      requestConversationId.value = null
    }
  }
}

function retryLast() {
  const conv = getActive()
  if (!conv || isWaiting.value) return

  let lastUser = null
  for (let i = conv.messages.length - 1; i >= 0; i -= 1) {
    if (conv.messages[i].role === 'user') {
      lastUser = conv.messages[i].content
      break
    }
  }
  if (!lastUser) return
  sendMessage(lastUser, { isRetry: true })
}

export function useChat() {
  return {
    conversations,
    activeId,
    activeConversation,
    activeMessages,
    isWaiting,
    lengthHint,
    newChat,
    selectChat,
    deleteChat,
    sendMessage,
    retryLast,
  }
}
