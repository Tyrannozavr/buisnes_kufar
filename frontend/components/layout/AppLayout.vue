<template>
  <!-- Приложение работает только в светлой теме (см. nuxt.config.ts). -->
  <div
    class="min-h-screen bg-white text-gray-900 pt-14"
    :class="editorLayout ? 'editor-layout' : ''"
  >
    <AppHeader 
      :isSidebarOpen="isSidebarOpen"
      @update:isSidebarOpen="isSidebarOpen = $event"
    />
    <AppNavigation
      :isSidebarOpen="isSidebarOpen"
      @update:isSidebarOpen="isSidebarOpen = $event"
    />
    <main class="min-h-screen">
      <div
        class="mx-auto pt-2 pb-4"
        :class="editorLayout
          ? 'w-full max-w-none px-2'
          : 'max-w-7xl px-4 sm:px-6 md:px-4 lg:px-8'"
      >
        <slot />
      </div>
    </main>
    <AppFooter />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AppHeader from '~/components/layout/AppHeader.vue'
import AppNavigation from './AppNavigation.vue'
import AppFooter from "~/components/layout/AppFooter.vue"

const isSidebarOpen = ref(false)
const route = useRoute()
const editorLayout = computed(() => route.path === '/profile/editor')
</script>