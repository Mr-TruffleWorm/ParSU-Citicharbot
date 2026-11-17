<script setup>
import { ref, watch } from 'vue'
import { ArrowUp } from 'lucide-vue-next'

const props = defineProps({
  disabled: { type: Boolean, default: false },
  hint: { type: String, default: '' },
})

const emit = defineEmits(['send'])
const text = ref('')

watch(
  () => props.disabled,
  () => {},
)

function onSubmit() {
  if (props.disabled) return
  const value = text.value.trim()
  if (!value) return
  emit('send', value)
  text.value = ''
}

function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    onSubmit()
  }
}
</script>

<template>
  <footer
    class="shrink-0 border-t border-tint bg-white px-4 pb-[calc(14px+env(safe-area-inset-bottom,0px))] pt-2 md:border-t-0 md:px-6 md:pb-3 md:pt-2"
  >
    <div class="mx-auto flex w-full max-w-chat flex-col">
      <form class="flex w-full flex-col gap-1" @submit.prevent="onSubmit">
        <label for="chat-input" class="sr-only">Type your question here</label>
        <div
          class="flex h-input min-w-0 items-center gap-2 rounded-[28px] border-2 border-navy bg-white py-0 pl-[18px] pr-1.5 md:gap-3 md:pl-[22px] md:pr-2"
          :class="disabled ? 'opacity-70' : ''"
        >
          <textarea
            id="chat-input"
            v-model="text"
            rows="1"
            autocomplete="off"
            placeholder="Type your question here"
            :disabled="disabled"
            class="max-h-32 min-h-0 min-w-0 flex-1 resize-none bg-transparent py-3 text-base font-medium text-black placeholder:text-black/65 focus:outline-none disabled:cursor-not-allowed"
            @keydown="onKeydown"
          />
          <button
            type="submit"
            class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gold text-black md:h-[42px] md:w-[42px] disabled:cursor-not-allowed disabled:opacity-60"
            aria-label="Send"
            :disabled="disabled"
          >
            <ArrowUp :size="20" :stroke-width="2.4" aria-hidden="true" />
          </button>
        </div>
        <p v-if="hint" class="mt-1.5 text-center text-xs font-semibold text-black" role="status">
          {{ hint }}
        </p>
        <p class="mt-1.5 text-center text-xs text-black">
          Confirm important details with the concerned university office.
        </p>
      </form>
    </div>
  </footer>
</template>
