import { computed, ref } from 'vue'

const STORAGE_KEY = 'parsu-citicharbot-conversations'
const MAX_QUESTION = 1000
const REQUEST_TIMEOUT_MS = 60_000

function uid() {
  return `c_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`
}

function freshConversation() {
  return {
    id: uid(),
    title: 'New chat',
    messages: [],
    updatedAt: Date.now(),
  }
}

function readStorage() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return [freshConversation()]
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed) || parsed.length === 0) return [freshConversation()]
    return parsed.map((c) => ({
      id: String(c.id || uid()),
      title: String(c.title || 'New chat'),
      messages: Array.isArray(c.messages) ? c.messages : [],
      updatedAt: Number(c.updatedAt) || Date.now(),
    }))
  } catch {
    return [freshConversation()]
  }
}

function writeStorage(list) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list))
  } catch {
    // ignore quota / private mode
  }
}

function sortByUpdated(list) {
  return [...list].sort((a, b) => b.updatedAt - a.updatedAt)
}

function titleFromQuestion(q) {
  const t = q.trim()
  return t.length <= 40 ? t : `${t.slice(0, 40)}…`
}

const conversations = ref(sortByUpdated(readStorage()))
const activeId = ref(conversations.value[0].id)
const isWaiting = ref(false)
const lengthHint = ref('')
const abortController = ref(null)
const requestConversationId = ref(null)

function persist() {
  writeStorage(conversations.value)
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
  const c = freshConversation()
  conversations.value = sortByUpdated([c, ...conversations.value])
  activeId.value = c.id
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
  const next = conversations.value.filter((c) => c.id !== id)
  if (next.length === 0) {
    const c = freshConversation()
    conversations.value = [c]
    activeId.value = c.id
  } else {
    conversations.value = sortByUpdated(next)
    if (activeId.value === id) {
      activeId.value = conversations.value[0].id
    }
  }
  lengthHint.value = ''
  persist()
}

/** Last 6 user/assistant messages before the current question (3 Q&A pairs; greeting never stored). */
function historyBeforeLastUser(messages) {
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

function pushError(conv) {
  conv.messages.push({
    role: 'assistant',
    content: "Sorry, I couldn't find an answer right now. Please try again.",
    ok: false,
  })
  conv.updatedAt = Date.now()
  conversations.value = sortByUpdated([...conversations.value])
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
    const hasUser = conv.messages.some((m) => m.role === 'user')
    if (!hasUser) {
      conv.title = titleFromQuestion(question)
    }
    conv.messages.push({ role: 'user', content: question })
    conv.updatedAt = Date.now()
    conversations.value = sortByUpdated([...conversations.value])
    persist()
  } else {
    const last = conv.messages[conv.messages.length - 1]
    if (last && last.role === 'assistant' && last.ok === false) {
      conv.messages.pop()
      persist()
    }
  }

  const apiHistory = historyBeforeLastUser(conv.messages)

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
        history: apiHistory,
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
    conversations.value = sortByUpdated([...conversations.value])
    persist()
  } catch (err) {
    if (err?.name === 'AbortError') {
      // User switched/deleted: skip error. Timeout: show error.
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
