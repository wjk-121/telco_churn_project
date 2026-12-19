<script setup>
import { computed } from 'vue'

const props = defineProps({
  password: {
    type: String,
    default: '',
  },
  hasValidationError: {
    type: Boolean,
    default: false,
  },
  describedBy: {
    type: String,
    default: 'password-strength-hint',
  },
})

// 这组规则只用于给用户即时提示，真正的密码安全校验必须由服务端再次完成。
const strength = computed(() => {
  const value = props.password
  if (!value) {
    return { level: 0, label: '等待输入', message: '建议使用一组容易记住、别人难猜到的长密码。' }
  }

  let score = 0
  if (value.length >= 8) score += 1
  if (value.length >= 12) score += 1
  if (/[\u3400-\u9fff]/.test(value)) score += 1
  if (/\s/.test(value)) score += 1
  if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score += 1
  if (/\d/.test(value)) score += 1
  if (/[^\p{L}\p{N}\s]/u.test(value)) score += 1
  if (/(.)\1{2,}/.test(value) || /0123|1234|2345|abcd|qwer/i.test(value)) score -= 1

  // 普通密码最多会命中“长度、大小写、数字、符号”这几项，达到 5 分就应当进入满格的“很强”。
  // 之前用 score / 2 会把常见的强密码卡在第 3 格，导致进度条看起来永远差一截。
  const level = value.length < 8
    ? 1
    : score >= 5
      ? 4
      : score >= 4
        ? 3
        : score >= 2
          ? 2
          : 1
  const labels = ['等待输入', '较弱', '一般', '较强', '很强']
  const messages = {
    1: value.length < 8 ? `还需要 ${8 - value.length} 个字符` : '长度合格，但组合过于简单，请再增加一些独特内容。',
    2: '长度已经够用，可以减少重复片段或连续序列。',
    3: '这组密码的防猜测能力较好，继续保持独特性。',
    4: '这组密码较强，建议使用密码管理器保存。',
  }

  // 有明确错误时保留强度条，只换成简短提示，避免把“还差几个字符”重复显示两次。
  const message = props.hasValidationError
    ? '先按上方提示调整，强度会继续随输入更新。'
    : messages[level]

  return { level, label: labels[level], message }
})

const segmentClass = (index) => {
  if (index > strength.value.level) return 'password-strength__segment'
  return `password-strength__segment is-level-${strength.value.level}`
}
</script>

<template>
  <!-- 表单辅助反馈模块开始：只展示密码强度，不保存密码内容。 -->
  <div class="password-strength" :aria-describedby="describedBy" aria-live="polite">
    <div class="password-strength__topline">
      <span class="password-strength__label">密码强度</span>
      <span class="password-strength__value" :class="`is-level-${strength.level}`">{{ strength.label }}</span>
    </div>
    <div class="password-strength__segments" aria-hidden="true">
      <span v-for="index in 4" :key="index" :class="segmentClass(index)" />
    </div>
    <p :id="describedBy" class="password-strength__hint">{{ strength.message }}</p>
  </div>
  <!-- 表单辅助反馈模块结束。 -->
</template>
