<script setup>
import { Menu, Plus } from 'lucide-vue-next'
import sealUrl from '../assets/parsu-seal.png'

defineProps({
  collapsed: { type: Boolean, default: false },
  drawerOpen: { type: Boolean, default: false },
})

defineEmits(['toggle', 'new-chat', 'open-drawer'])
</script>

<template>
  <header
    class="relative h-topnav shrink-0 overflow-hidden border-b-[3px] border-gold bg-navy text-white"
  >
    <!-- Desktop seal overlay -->
    <img
      :src="sealUrl"
      alt=""
      aria-hidden="true"
      class="pointer-events-none absolute hidden object-contain opacity-35 md:block"
      style="right: 20px; top: -62px; width: 170px; height: 170px"
    />
    <!-- Mobile seal overlay -->
    <img
      :src="sealUrl"
      alt=""
      aria-hidden="true"
      class="pointer-events-none absolute object-contain opacity-35 md:hidden"
      style="right: -10px; top: -50px; width: 150px; height: 150px"
    />

    <!-- Desktop bar -->
    <div
      class="relative z-10 hidden h-full items-center justify-between px-5 md:flex"
    >
      <div class="flex min-w-0 items-center gap-[14px]">
        <button
          type="button"
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gold text-black"
          :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
          :aria-expanded="!collapsed"
          @click="$emit('toggle')"
        >
          <Menu :size="20" :stroke-width="2.4" aria-hidden="true" />
        </button>

        <h1
          class="m-0 truncate text-[18px] font-bold tracking-[-0.01em] text-white"
        >
          ParSU Citicharbot
        </h1>
      </div>

      <button
        type="button"
        class="relative inline-flex min-h-10 shrink-0 items-center justify-center gap-1.5 rounded-xl bg-gold px-[14px] text-sm font-semibold text-black"
        aria-label="New chat"
        @click="$emit('new-chat')"
      >
        <Plus :size="16" :stroke-width="2.4" aria-hidden="true" />
        New chat
      </button>
    </div>

    <!-- Mobile bar: menu + brand + icon-only add (no labeled New chat) -->
    <div
      class="relative z-10 flex h-full items-center gap-1 px-2 md:hidden"
    >
      <button
        type="button"
        class="flex h-11 w-11 shrink-0 items-center justify-center bg-transparent text-white"
        aria-label="Open menu"
        :aria-expanded="drawerOpen"
        @click="$emit('open-drawer')"
      >
        <Menu :size="24" :stroke-width="2.4" aria-hidden="true" />
      </button>

      <img
        :src="sealUrl"
        alt=""
        aria-hidden="true"
        class="mx-1 h-9 w-9 object-contain"
        width="36"
        height="36"
      />

      <h1
        class="m-0 min-w-0 flex-1 truncate text-[17px] font-bold text-white"
      >
        ParSU Citicharbot
      </h1>

      <button
        type="button"
        class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gold text-black"
        aria-label="New chat"
        @click="$emit('new-chat')"
      >
        <Plus :size="20" :stroke-width="2.4" aria-hidden="true" />
      </button>
    </div>
  </header>
</template>
