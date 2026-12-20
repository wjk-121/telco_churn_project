<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import Button from '@/components/ui/Button.vue'
import Field from '@/components/ui/Field.vue'
import TextInput from '@/components/ui/TextInput.vue'
import { ApiError, setupApi } from '@/api'
import { pushToast, toastError } from '@/composables/toast'
import { APP } from '@/data'
import { invalidateSetupStatus } from '@/router'

const router = useRouter()

// 区块开始：初始化门禁状态。页面先确认当前请求是否来自服务器本机，再决定显示表单还是提示。
const loading = ref(true)
const statusError = ref('')
const needsInitialization = ref(false)
const localAllowed = ref(false)
const statusMessage = ref('')

async function loadStatus() {
  loading.value = true
  statusError.value = ''
  try {
    const status = await setupApi.status()
    needsInitialization.value = status.needsInitialization
    localAllowed.value = status.localAllowed
    statusMessage.value = status.message
    if (!status.needsInitialization) {
      await router.replace({ name: 'login' })
    }
  } catch (error) {
    // 数据库或基础表异常时只显示错误，不让用户误以为可以创建账号。
    statusError.value = error instanceof ApiError ? error.message : '无法读取初始化状态，请确认后端和数据库已启动'
  } finally {
    loading.value = false
  }
}
// 区块结束：初始化门禁状态。

// 区块开始：超级管理员表单状态和实时密码强度。
const form = reactive({ name: '', phone: '', password: '', confirmPassword: '' })
const errors = ref<Partial<Record<keyof typeof form, string>>>({})
const submitting = ref(false)
const formError = ref('')
const succeeded = ref(false)
const createdUsername = ref('')

const passwordStrength = computed(() => {
  const value = form.password
  if (!value) return { score: 0, label: '等待输入', hint: '建议使用一组容易记住、别人难猜到的长密码。' }
  let score = 0
  if (value.length >= 8) score += 1
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score += 1
  else if (/[a-zA-Z]/.test(value)) score += 1
  if (/\d/.test(value)) score += 1
  if (/[^a-zA-Z\d]/.test(value)) score += 1
  const labels = ['较弱', '一般', '较好', '较强', '很强']
  const hints = [
    '至少输入 8 个字符，建议混合使用字母、数字和符号。',
    '长度已经够用，再加入数字或符号会更稳妥。',
    '这组密码的防猜测能力不错，可以继续保持独特性。',
    '这组密码的防猜测能力较好，继续保持独特性。',
    '这组密码强度很高，请不要在其他系统重复使用。',
  ]
  return { score, label: labels[score], hint: hints[score] }
})

const strengthPercent = computed(() => (passwordStrength.value.score / 4) * 100)

function validateForm() {
  const result: Partial<Record<keyof typeof form, string>> = {}
  if (!form.name.trim()) result.name = '请输入管理员姓名'
  else if (form.name.trim().length > 64) result.name = '姓名不能超过 64 个字符'
  const phone = form.phone.replace(/[\s-]/g, '')
  if (!phone) result.phone = '请输入管理员手机号'
  else if (!/^1[3-9]\d{9}$/.test(phone)) result.phone = '请输入有效的 11 位手机号'
  if (!form.password) result.password = '请输入管理员密码'
  else if (Array.from(form.password).length < 8 || Array.from(form.password).length > 16) result.password = '密码长度需要为 8–16 个字符'
  if (!form.confirmPassword) result.confirmPassword = '请再次输入密码'
  else if (form.password !== form.confirmPassword) result.confirmPassword = '两次输入的密码不一致'
  errors.value = result
  return Object.keys(result).length === 0
}

function clearFieldError(field: keyof typeof form) {
  if (errors.value[field]) {
    const next = { ...errors.value }
    delete next[field]
    errors.value = next
  }
  formError.value = ''
}

async function submit() {
  formError.value = ''
  if (!validateForm()) return
  submitting.value = true
  try {
    const result = await setupApi.createSuperAdmin({
      name: form.name.trim(),
      phone: form.phone.replace(/[\s-]/g, ''),
      password: form.password,
      confirmPassword: form.confirmPassword,
    })
    succeeded.value = true
    createdUsername.value = result.username
    invalidateSetupStatus()
    pushToast('超级管理员已创建，请妥善保管登录信息', 'ok')
  } catch (error) {
    formError.value = error instanceof ApiError ? error.message : '初始化失败，请稍后重试'
    toastError(error, '初始化失败，请检查服务状态')
    if (error instanceof ApiError && error.code === 409) {
      needsInitialization.value = false
    }
  } finally {
    submitting.value = false
  }
}
// 区块结束：超级管理员表单状态和实时密码强度。

onMounted(loadStatus)
</script>

<template>
  <!-- 区块开始：首次初始化页面。桌面端居中，移动端允许自然垂直滚动。 -->
  <main class="setup-page">
    <div class="setup-orbit setup-orbit-a" aria-hidden="true" />
    <div class="setup-orbit setup-orbit-b" aria-hidden="true" />
    <section class="setup-card m-surface" aria-labelledby="setup-title">
      <div class="setup-brand">
        <span class="brand-mark"><span class="brand-dot" /></span>
        <div>
          <b>{{ APP.name }}</b>
          <small>{{ APP.subtitle }}</small>
        </div>
      </div>

      <div v-if="loading" class="setup-loading" aria-live="polite">
        <span class="skeleton setup-skeleton-title" />
        <span class="skeleton setup-skeleton-line" />
        <span class="skeleton setup-skeleton-line is-short" />
        <span class="spinner" aria-hidden="true" />
        <span>正在检查系统初始化状态…</span>
      </div>

      <div v-else-if="statusError" class="setup-state setup-state-danger" role="alert">
        <span class="setup-state-icon"><Icon name="alert" :size="22" /></span>
        <h1>暂时无法打开初始化门禁</h1>
        <p>{{ statusError }}</p>
        <Button variant="secondary" icon="refresh" @click="loadStatus">重新检查</Button>
      </div>

      <div v-else-if="succeeded" class="setup-state setup-state-success" role="status">
        <span class="setup-state-icon"><Icon name="check" :size="22" /></span>
        <span class="eyebrow">INITIALIZATION COMPLETE</span>
        <h1>超级管理员已创建</h1>
        <p>登录账号是刚才设置的手机号 <b class="mono">{{ createdUsername }}</b>。初始化门禁已经关闭，后续请从登录页进入系统。</p>
        <Button variant="primary" block @click="router.replace({ name: 'login' })">前往登录</Button>
      </div>

      <div v-else-if="needsInitialization && !localAllowed" class="setup-state setup-state-remote" role="status">
        <span class="setup-state-icon"><Icon name="lock" :size="22" /></span>
        <span class="eyebrow">SERVER HOST ONLY</span>
        <h1>请在服务器主机完成初始化</h1>
        <p>{{ statusMessage || '检测到还没有超级管理员，请在安装本程序的服务器电脑上打开浏览器设置。' }}</p>
        <div class="setup-note"><Icon name="info" :size="15" />普通用户可以通过局域网使用系统，但首次超管创建只在服务器主机完成。</div>
      </div>

      <div v-else class="setup-form-wrap">
        <span class="eyebrow">FIRST RUN SETUP</span>
        <h1 id="setup-title">设置超级管理员</h1>
        <p class="setup-subtitle">检测到还没有超级管理员，请设置管理员的姓名、手机号和密码。</p>
        <div class="setup-callout"><Icon name="shield" :size="16" /><span>这个账号拥有全系统管理权限，创建后不能从页面注销或删除。</span></div>

        <form class="setup-form" novalidate @submit.prevent="submit">
          <Field label="管理员姓名" required :error="errors.name" hint="用于页面称呼和操作日志显示，最多 64 个字符。">
            <TextInput v-model="form.name" icon="user" placeholder="例如：张明" autocomplete="name" :invalid="!!errors.name" @update:model-value="clearFieldError('name')" />
          </Field>
          <Field label="管理员手机号" required :error="errors.phone" hint="手机号会作为唯一登录账号，可输入空格或短横线。">
            <TextInput v-model="form.phone" type="tel" icon="phone" placeholder="例如：138 0000 0000" autocomplete="tel" :invalid="!!errors.phone" @update:model-value="clearFieldError('phone')" />
          </Field>
          <Field label="管理员密码" required :error="errors.password" :hint="passwordStrength.hint">
            <TextInput v-model="form.password" type="password" icon="lock" placeholder="请输入 8–16 个字符" autocomplete="new-password" :maxlength="16" :invalid="!!errors.password" @update:model-value="clearFieldError('password')" />
            <div class="setup-strength" aria-live="polite">
              <div class="setup-strength-head"><span>密码强度</span><b>{{ passwordStrength.label }}</b></div>
              <div class="setup-strength-track"><span :style="{ width: `${strengthPercent}%` }" /></div>
            </div>
          </Field>
          <Field label="确认密码" required :error="errors.confirmPassword" hint="再次输入同一组密码，确保没有输错。">
            <TextInput v-model="form.confirmPassword" type="password" icon="lock" placeholder="请再次输入密码" autocomplete="new-password" :maxlength="16" :invalid="!!errors.confirmPassword" @update:model-value="clearFieldError('confirmPassword')" />
          </Field>
          <p v-if="formError" class="setup-error" role="alert"><Icon name="alert" :size="15" />{{ formError }}</p>
          <Button type="submit" variant="primary" block :loading="submitting" icon="shield">创建超级管理员</Button>
        </form>
        <p class="setup-footnote"><Icon name="info" :size="14" />初始化只允许在服务器主机提交，局域网用户不会看到账号设置表单。</p>
      </div>
    </section>
    <footer class="setup-footer">{{ APP.name }} · 首次启动安全设置</footer>
  </main>
  <!-- 区块结束：首次初始化页面。 -->
</template>
