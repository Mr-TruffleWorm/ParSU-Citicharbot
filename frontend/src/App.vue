<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Sidebar from './components/Sidebar.vue'
import TopNav from './components/TopNav.vue'
import ChatInput from './components/ChatInput.vue'
import MessageList from './components/MessageList.vue'
import { useChat } from './composables/useChat.js'

const GREETING =
  "Hello! I'm the ParSU Citicharbot. I can help you with information about the services and transactions in the Partido State University Citizen's Charter. What would you like to know?"

const COLLAPSED_KEY = 'parsu-citicharbot-sidebar-collapsed'

function readCollapsed() {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === '1'
  } catch {
    return false
  }
}

function writeCollapsed(value) {
  try {
    localStorage.setItem(COLLAPSED_KEY, value ? '1' : '0')
  } catch {
    // ignore
  }
}

function focusHamburger() {
  document.querySelector('button[aria-label="Open menu"]')?.focus()
}

const collapsed = ref(readCollapsed())
const drawerOpen = ref(false)
const drawerPanel = ref(null)

const {
  conversations,
  activeId,
  activeMessages,
  isWaiting,
  lengthHint,
  newChat,
  selectChat,
  deleteChat,
  sendMessage,
  retryLast,
} = useChat()

function toggleSidebar() {
  collapsed.value = !collapsed.value
  writeCollapsed(collapsed.value)
}

function openDrawer() {
  drawerOpen.value = true
}

function closeDrawer() {
  drawerOpen.value = false
}

function onSelectFromDrawer(id) {
  selectChat(id)
  closeDrawer()
}

function onNewChat() {
  newChat()
  closeDrawer()
}

function onKeydown(e) {
  if (e.key === 'Escape' && drawerOpen.value) {
    closeDrawer()
  }
}

watch(drawerOpen, async (open) => {
  if (typeof document === 'undefined') return
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) {
    await nextTick()
    const focusable = drawerPanel.value?.querySelector(
      'button:not([tabindex="-1"]), [href], input, select, textarea',
    )
    focusable?.focus?.()
  } else {
    await nextTick()
    focusHamburger()
  }
})

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="flex h-[100dvh] min-h-0 w-full max-w-[100vw] overflow-x-hidden bg-white">
    <Sidebar
      class="hidden md:flex"
      :collapsed="collapsed"
      :conversations="conversations"
      :active-id="activeId"
      @select="selectChat"
      @delete="deleteChat"
    />

    <div class="flex min-h-0 min-w-0 flex-1 flex-col">
      <TopNav
        :collapsed="collapsed"
        :drawer-open="drawerOpen"
        @toggle="toggleSidebar"
        @new-chat="onNewChat"
        @open-drawer="openDrawer"
      />

      <MessageList
        :messages="activeMessages"
        :greeting="GREETING"
        :is-waiting="isWaiting"
        @retry="retryLast"
      />

      <ChatInput
        :disabled="isWaiting"
        :hint="lengthHint"
        @send="sendMessage"
      />
    </div>

    <!-- Mobile drawer -->
    <Teleport to="body">
      <div
        v-if="drawerOpen"
        class="fixed inset-0 z-50 md:hidden"
        role="dialog"
        aria-modal="true"
        aria-label="Conversations"
      >
        <button
          type="button"
          class="absolute inset-0 bg-black/50"
          aria-label="Close menu"
          @click="closeDrawer"
        />
        <div
          ref="drawerPanel"
          class="drawer-panel absolute inset-y-0 left-0 flex h-full w-[min(320px,85vw)] flex-col overflow-hidden bg-navy"
        >
          <Sidebar
            class="!flex !h-full !w-full max-w-none"
            :collapsed="false"
            :conversations="conversations"
            :active-id="activeId"
            @select="onSelectFromDrawer"
            @delete="deleteChat"
          />
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.drawer-panel {
  animation: drawer-in 200ms ease-out;
}

@keyframes drawer-in {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .drawer-panel {
    animation: none;
  }
}
</style>
