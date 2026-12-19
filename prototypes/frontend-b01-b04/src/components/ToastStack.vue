<script setup>
defineProps({
  items: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['dismiss'])
</script>

<template>
  <!-- Toast 通知模块开始：桌面最多显示三条，手机通过 CSS 收敛为两条。 -->
  <div class="toast-stack" aria-live="polite" aria-atomic="false">
    <TransitionGroup name="toast" tag="div">
      <article v-for="toast in items" :key="toast.id" class="toast" :class="`is-${toast.type}`" :role="toast.type === 'error' ? 'alert' : 'status'">
        <span class="toast__mark" aria-hidden="true">{{ toast.type === 'error' ? '!' : toast.type === 'success' ? '✓' : 'i' }}</span>
        <div class="toast__body">
          <strong>{{ toast.title }}</strong>
          <p>{{ toast.message }}</p>
        </div>
        <button type="button" class="toast__close" :aria-label="`关闭${toast.title}`" @click="emit('dismiss', toast.id)">×</button>
      </article>
    </TransitionGroup>
  </div>
  <!-- Toast 通知模块结束。 -->
</template>
