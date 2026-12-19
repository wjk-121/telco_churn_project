<script setup>
defineProps({
  modelValue: {
    type: String,
    default: 'system',
  },
})

const emit = defineEmits(['update:modelValue'])

const themes = [
  { value: 'light', label: '明亮', icon: '☼' },
  { value: 'dark', label: '暗黑', icon: '◐' },
  { value: 'system', label: '跟随系统', icon: '◌' },
]

// 主题按钮只更新偏好值，真正的 CSS 变量由根组件统一应用，避免多个组件各自改主题。
const selectTheme = (value) => emit('update:modelValue', value)
</script>

<template>
  <!-- 主题切换模块开始：按钮文字和 aria-pressed 同时表达当前选择。 -->
  <div class="theme-switcher" aria-label="选择界面主题" role="group">
    <button
      v-for="theme in themes"
      :key="theme.value"
      type="button"
      class="theme-switcher__button"
      :class="{ 'is-active': modelValue === theme.value }"
      :aria-pressed="modelValue === theme.value"
      :title="theme.label"
      @click="selectTheme(theme.value)"
    >
      <span aria-hidden="true">{{ theme.icon }}</span>
      <span class="sr-only">{{ theme.label }}</span>
    </button>
  </div>
  <!-- 主题切换模块结束。 -->
</template>
