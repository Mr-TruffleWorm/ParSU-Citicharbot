<script setup>
import { nextTick, ref, watch } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { MessageSquare, User } from 'lucide-vue-next'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  greeting: { type: String, required: true },
  isWaiting: { type: Boolean, default: false },
})

defineEmits(['retry'])
const rootEl = ref(null)

marked.setOptions({
  gfm: true,
  breaks: true,
})

function renderBotHtml(text) {
  const dirty = marked.parse(text || '')
  return DOMPurify.sanitize(dirty, {
    ADD_ATTR: ['target', 'rel'],
  })
}

function enhanceLinks(html) {
  return html.replace(
    /<a /g,
    '<a target="_blank" rel="noopener noreferrer" ',
  )
}

function botHtml(content) {
  return enhanceLinks(renderBotHtml(content))
}

async function scrollToBottom() {
  await nextTick()
  const el = rootEl.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

watch(
  () => [props.messages.length, props.isWaiting],
  () => {
    scrollToBottom()
  },
  { flush: 'post' },
)
</script>

<template>
  <div
    ref="rootEl"
    class="min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-4 pb-2 pt-[18px] md:px-6 md:pb-2 md:pt-8"
  >
    <div
      class="mx-auto flex w-full max-w-chat flex-col gap-[18px] text-base leading-[1.6] text-black md:gap-6 md:leading-[1.7]"
    >
      <!-- Greeting: display only -->
      <div class="flex items-start gap-3">
        <div
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy text-white md:h-10 md:w-10"
          aria-hidden="true"
        >
          <MessageSquare class="h-4 w-4 md:h-5 md:w-5" :stroke-width="2" />
        </div>
        <div
          class="bot-bubble max-w-[calc(100%-42px)] rounded-tl-[4px] rounded-tr-[18px] rounded-br-[18px] rounded-bl-[18px] bg-tint px-[14px] py-3 md:max-w-[calc(100%-52px)] md:rounded-tr-[22px] md:rounded-br-[22px] md:rounded-bl-[22px] md:px-5 md:py-[14px]"
        >
          {{ greeting }}
        </div>
      </div>

      <template v-for="(m, i) in messages" :key="i">
        <!-- User -->
        <div v-if="m.role === 'user'" class="flex items-start justify-end gap-3">
          <div
            class="max-w-[80%] whitespace-pre-wrap rounded-tl-[18px] rounded-tr-[4px] rounded-br-[18px] rounded-bl-[18px] bg-gold px-[14px] py-2.5 text-base font-medium leading-[1.6] text-black md:max-w-[75%] md:rounded-tl-[22px] md:rounded-br-[22px] md:rounded-bl-[22px] md:px-5 md:py-3 md:leading-[1.7]"
          >
            {{ m.content }}
          </div>
          <div
            class="box-border flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 border-navy bg-tint text-black md:h-10 md:w-10"
            aria-hidden="true"
          >
            <User class="h-4 w-4 md:h-5 md:w-5" :stroke-width="2" />
          </div>
        </div>

        <!-- Bot -->
        <div v-else class="flex items-start gap-3">
          <div
            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy text-white md:h-10 md:w-10"
            aria-hidden="true"
          >
            <MessageSquare class="h-4 w-4 md:h-5 md:w-5" :stroke-width="2" />
          </div>
          <div
            class="bot-bubble max-w-[calc(100%-42px)] rounded-tl-[4px] rounded-tr-[18px] rounded-br-[18px] rounded-bl-[18px] bg-tint px-[14px] py-3 md:max-w-[calc(100%-52px)] md:rounded-tr-[22px] md:rounded-br-[22px] md:rounded-bl-[22px] md:px-5 md:py-[14px]"
          >
            <div class="bot-md" v-html="botHtml(m.content)" />
            <div v-if="m.ok === false" class="mt-3">
              <button
                type="button"
                class="min-h-11 rounded-full bg-gold px-4 py-2 text-sm font-bold text-black"
                @click="$emit('retry')"
              >
                Retry
              </button>
            </div>
          </div>
        </div>
      </template>

      <!-- Typing indicator -->
      <div
        v-if="isWaiting"
        class="flex items-start gap-3"
        aria-live="polite"
        aria-label="Bot is typing"
      >
        <div
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy text-white md:h-10 md:w-10"
          aria-hidden="true"
        >
          <MessageSquare class="h-4 w-4 md:h-5 md:w-5" :stroke-width="2" />
        </div>
        <div
          class="rounded-tl-[4px] rounded-tr-[18px] rounded-br-[18px] rounded-bl-[18px] bg-tint px-[14px] py-3 md:rounded-tr-[22px] md:rounded-br-[22px] md:rounded-bl-[22px] md:px-5 md:py-[14px]"
        >
          <span class="typing-dots inline-flex gap-1" aria-hidden="true">
            <span class="dot" />
            <span class="dot" />
            <span class="dot" />
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bot-md :deep(p) {
  margin: 0 0 10px;
}
.bot-md :deep(p:last-child) {
  margin-bottom: 0;
}
.bot-md :deep(ul),
.bot-md :deep(ol) {
  margin: 0 0 10px;
  padding-left: 22px;
}
.bot-md :deep(li) {
  margin: 8px 0;
}
.bot-md :deep(li + li) {
  margin-top: 8px;
}
@media (max-width: 767px) {
  .bot-md :deep(li) {
    margin: 6px 0;
  }
  .bot-md :deep(li + li) {
    margin-top: 6px;
  }
}
.bot-md :deep(strong) {
  font-weight: 700;
}
.bot-md :deep(a) {
  color: #042247;
  text-decoration: underline;
  font-weight: 600;
}

.typing-dots .dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #042247;
  animation: blink 1.2s infinite ease-in-out;
}
.typing-dots .dot:nth-child(2) {
  animation-delay: 0.2s;
}
.typing-dots .dot:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes blink {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .typing-dots .dot {
    animation: none;
    opacity: 0.6;
  }
}
</style>
