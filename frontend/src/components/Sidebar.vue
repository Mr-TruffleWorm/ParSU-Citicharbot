<script setup>
import { MessageSquare, X } from 'lucide-vue-next'
import sealUrl from '../assets/parsu-seal.png'

defineProps({
  collapsed: { type: Boolean, default: false },
  conversations: { type: Array, required: true },
  activeId: { type: String, required: true },
})

defineEmits(['select', 'delete'])
</script>

<template>
  <aside
    class="relative flex h-full shrink-0 flex-col overflow-hidden bg-navy text-white transition-[width] duration-200 ease-out"
    :class="collapsed ? 'w-rail' : 'w-sidebar'"
    aria-label="Conversations sidebar"
  >
    <!-- Decor circles (behind content) -->
    <div
      class="pointer-events-none absolute z-0 rounded-full bg-gold"
      style="width: 280px; height: 280px; left: -90px; bottom: -110px"
      aria-hidden="true"
    />
    <div
      class="pointer-events-none absolute z-0 rounded-full bg-tint"
      style="width: 150px; height: 150px; left: 140px; bottom: -50px"
      aria-hidden="true"
    />

    <!-- Expanded -->
    <div
      v-if="!collapsed"
      class="relative z-10 flex h-full flex-col gap-[14px] px-6 py-7"
    >
      <div class="flex items-center gap-3 pb-[14px]">
        <img
          :src="sealUrl"
          alt=""
          aria-hidden="true"
          class="h-14 w-14 object-contain"
          width="56"
          height="56"
        />
        <div class="min-w-0 leading-[1.2]">
          <p class="truncate text-[15px] font-bold text-white">Partido State University</p>
          <p class="mt-0.5 truncate text-[13px] text-white">Camarines Sur</p>
        </div>
      </div>

      <span
        class="inline-flex w-fit self-start rounded-full bg-gold px-[14px] py-[6px] text-[13px] font-bold text-black"
      >
        Conversations
      </span>

      <nav
        class="flex flex-col gap-[14px] overflow-y-auto"
        aria-label="Conversation list"
      >
        <div
          v-for="c in conversations"
          :key="c.id"
          class="flex min-h-[52px] items-center gap-2.5 rounded-[14px] pr-1"
          :class="c.id === activeId ? 'bg-gold' : 'bg-white'"
        >
          <button
            type="button"
            class="flex min-h-[52px] min-w-0 flex-1 items-center gap-2.5 rounded-[14px] px-[14px] py-2.5 text-left text-[14.5px] text-black"
            :class="c.id === activeId ? 'font-bold' : 'font-medium'"
            :aria-current="c.id === activeId ? 'true' : undefined"
            @click="$emit('select', c.id)"
          >
            <MessageSquare
              :size="18"
              :stroke-width="2"
              class="shrink-0"
              aria-hidden="true"
            />
            <span class="truncate">{{ c.title }}</span>
          </button>
          <button
            type="button"
            class="mr-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-[14px] text-black hover:bg-black/10"
            :aria-label="`Delete conversation ${c.title}`"
            @click.stop="$emit('delete', c.id)"
          >
            <X :size="18" :stroke-width="2.2" aria-hidden="true" />
          </button>
        </div>
      </nav>
    </div>

    <!-- Collapsed rail -->
    <div
      v-else
      class="relative z-10 flex h-full flex-col items-center gap-[14px] px-0 py-7"
    >
      <img
        :src="sealUrl"
        alt=""
        aria-hidden="true"
        class="mb-[14px] h-14 w-14 shrink-0 object-contain"
        width="56"
        height="56"
      />
      <nav class="flex w-full flex-col items-center gap-[14px]" aria-label="Conversation list">
        <button
          v-for="c in conversations"
          :key="c.id"
          type="button"
          class="flex h-[52px] w-[52px] items-center justify-center rounded-[14px] text-black"
          :class="c.id === activeId ? 'bg-gold' : 'bg-white'"
          :title="c.title"
          :aria-label="c.title"
          :aria-current="c.id === activeId ? 'true' : undefined"
          @click="$emit('select', c.id)"
        >
          <MessageSquare :size="20" :stroke-width="2" aria-hidden="true" />
        </button>
      </nav>
    </div>
  </aside>
</template>
