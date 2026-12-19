<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import CaptchaPanel from './components/CaptchaPanel.vue'
import PasswordStrength from './components/PasswordStrength.vue'
import ThemeSwitcher from './components/ThemeSwitcher.vue'
import ToastStack from './components/ToastStack.vue'
import WorkspaceShell from './components/WorkspaceShell.vue'

// ===== 页面状态开始 =====
// B01 只保存主题偏好和表单演示状态，不把密码、验证码或其他敏感内容写入本地存储。
const themePreference = ref(localStorage.getItem('telco-churn-theme') || 'system')
const resolvedTheme = ref('light')
const loginMethod = ref('password')
const loginId = ref('')
const password = ref('')
const barkCode = ref('')
const showPassword = ref(false)
const rememberAccount = ref(false)
const needsCaptcha = ref(false)
const captchaOpen = ref(false)
const captchaPassed = ref(false)
const isSubmitting = ref(false)
// 登录预览通过后切换到 B02 工作台。这里仍然是本地演示，不代表真实会话已经建立。
const showWorkspace = ref(false)
const formShake = ref(false)
const showErrors = ref(false)
const touched = reactive({ loginId: false, password: false, barkCode: false })
const toasts = ref([])
let toastId = 0
let shakeTimer
let captchaCloseTimer
let themeMediaQuery

// 主题计算只改变根节点 data-theme，所有颜色仍由 CSS 变量统一管理。
const applyTheme = () => {
  if (themePreference.value === 'system') {
    resolvedTheme.value = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  } else {
    resolvedTheme.value = themePreference.value
  }
  document.documentElement.dataset.theme = resolvedTheme.value
}

const handleSystemThemeChange = () => {
  if (themePreference.value === 'system') applyTheme()
}

onMounted(() => {
  applyTheme()
  themeMediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
  themeMediaQuery.addEventListener?.('change', handleSystemThemeChange)
})

onBeforeUnmount(() => {
  themeMediaQuery?.removeEventListener?.('change', handleSystemThemeChange)
  window.clearTimeout(shakeTimer)
  window.clearTimeout(captchaCloseTimer)
})

watch(themePreference, (value) => {
  localStorage.setItem('telco-churn-theme', value)
  applyTheme()
})

// ===== Toast 通知逻辑开始 =====
// 所有按钮点击都应给出可见反馈，重复提示由调用方合并，自动关闭时间保持一致。
const dismissToast = (id) => {
  toasts.value = toasts.value.filter((toast) => toast.id !== id)
}

const pushToast = (title, message, type = 'info') => {
  const id = ++toastId
  toasts.value = [...toasts.value.slice(-2), { id, title, message, type }]
  window.setTimeout(() => dismissToast(id), 4400)
}
// ===== Toast 通知逻辑结束 =====

// ===== 表单校验逻辑开始 =====
// 邮箱只允许常见的 ASCII 字符。原来的规则使用“非空格、非 @”的宽松写法，中文附加文字也会被误判成合法邮箱。
const isEmail = (value) => {
  if (value.length > 254 || value.includes('..')) return false
  return /^[A-Za-z0-9](?:[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{0,62}[A-Za-z0-9])?@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/.test(value)
}

// 手机号允许用户输入空格或短横线，提交前统一去掉分隔符再按中国大陆 11 位手机号检查。
const isPhoneCandidate = (value) => /^[\d\s-]*$/.test(value)
const normalizePhone = (value) => value.replace(/[\s-]/g, '')
const isPhone = (value) => isPhoneCandidate(value) && /^1[3-9]\d{9}$/.test(normalizePhone(value))
const illegalEmailCharacterPattern = /[\u0000-\u001F\u007F<>()\[\]\\,;:]/
const illegalPasswordCharacterPattern = /[\u0000-\u001F\u007F\u200B-\u200D\uFEFF]/

// 输入中一旦出现明显非法字符，马上显示错误。普通的“还没输完”状态继续等到失焦或提交再提示，避免用户刚输入两个字符就被打断。
const hasObviousLoginIdError = (rawValue) => {
  if (loginMethod.value === 'bark') return !isPhoneCandidate(rawValue) && /[^\d]/.test(rawValue)
  if (isPhoneCandidate(rawValue)) return false
  if (!rawValue.includes('@') && /^\d/.test(rawValue) && /[A-Za-z]/.test(rawValue)) return true
  return /[^\x00-\x7F]/.test(rawValue) || /\s/.test(rawValue) || illegalEmailCharacterPattern.test(rawValue)
}

const loginIdError = computed(() => {
  const rawValue = loginId.value
  if (!showErrors.value && !touched.loginId && !hasObviousLoginIdError(rawValue)) return ''
  const value = rawValue.trim()
  if (!value) return loginMethod.value === 'password' ? '请输入手机号或工作邮箱' : '请输入绑定 Bark 的手机号'
  if (loginMethod.value === 'password') {
    if (isPhone(value)) return ''
    if (!rawValue.includes('@') && /^\d/.test(rawValue) && /[A-Za-z]/.test(rawValue)) return '手机号只能输入数字，可用空格或短横线分隔'
    if (isPhoneCandidate(rawValue)) return '手机号需要 11 位数字，可使用空格或短横线分隔'
    if (/\s/.test(rawValue)) return '工作邮箱不能包含空格'
    if (/[^\x00-\x7F]/.test(rawValue)) return '工作邮箱只支持英文、数字和常用符号，不能包含中文'
    if (illegalEmailCharacterPattern.test(rawValue)) return '工作邮箱包含不支持的字符，请检查后再试'
    if (!isEmail(value)) return '请输入正确的手机号或工作邮箱'
  }
  if (loginMethod.value === 'bark') {
    if (isPhone(value)) return ''
    if (isPhoneCandidate(rawValue)) return '绑定 Bark 的手机号需要 11 位数字，可使用空格或短横线分隔'
    return '绑定 Bark 的手机号只能输入数字'
  }
  return ''
})

const passwordError = computed(() => {
  if (loginMethod.value !== 'password' || (!showErrors.value && !touched.password && !illegalPasswordCharacterPattern.test(password.value))) return ''
  if (!password.value) return '请输入密码'
  if (password.value.length < 8) return `密码还需要 ${8 - password.value.length} 个字符`
  if (password.value.length > 16) return '密码不能超过 16 个字符'
  if (illegalPasswordCharacterPattern.test(password.value)) return '密码不能包含不可见控制字符'
  return ''
})

const barkCodeError = computed(() => {
  if (loginMethod.value !== 'bark' || (!showErrors.value && !touched.barkCode && !/[^\d]/.test(barkCode.value))) return ''
  if (/[^\d]/.test(barkCode.value)) return '验证码只能输入数字'
  if (!/^\d{6}$/.test(barkCode.value)) return '请输入 6 位 Bark 登录验证码'
  return ''
})

const formIsValid = computed(() => !loginIdError.value && !passwordError.value && !barkCodeError.value)

const triggerFormShake = () => {
  formShake.value = false
  window.clearTimeout(shakeTimer)
  requestAnimationFrame(() => {
    formShake.value = true
    shakeTimer = window.setTimeout(() => { formShake.value = false }, 260)
  })
}

const markTouched = (field) => {
  touched[field] = true
}

const resetValidationState = () => {
  showErrors.value = false
  touched.loginId = false
  touched.password = false
  touched.barkCode = false
}

// 点击示例按钮只填入本地演示值，方便负责人快速查看校验、等待和 Toast 状态。
const fillDemo = () => {
  loginMethod.value = 'password'
  loginId.value = 'ops@telco.local'
  // 演示密码必须符合当前 8–16 位规则，否则负责人点“填入演示”后无法继续检查工作台。
  password.value = 'K7!mQ2#zL9@p'
  barkCode.value = ''
  resetValidationState()
  pushToast('已填入演示内容', '这些内容只存在于当前页面，未保存到本机。', 'info')
}

const switchLoginMethod = (method) => {
  loginMethod.value = method
  captchaPassed.value = false
  resetValidationState()
}

const handleSubmit = () => {
  showErrors.value = true
  touched.loginId = true
  touched.password = true
  touched.barkCode = true

  if (!formIsValid.value) {
    triggerFormShake()
    pushToast('请先检查表单', '错误字段已经标在对应输入框下方。', 'error')
    return
  }

  if (needsCaptcha.value && !captchaPassed.value) {
    captchaOpen.value = true
    pushToast('需要安全验证', '完成验证演示后，才会继续当前预览操作。', 'info')
    return
  }

  isSubmitting.value = true
  window.setTimeout(() => {
    isSubmitting.value = false
    captchaPassed.value = false
    showWorkspace.value = true
    pushToast('界面预览完成', '当前为界面预览，未提交登录或发送申请。', 'success')
  }, 780)
}

const handleCaptchaVerified = () => {
  captchaPassed.value = true
  pushToast('安全验证演示完成', '未提交登录、Bark 申请或任何个人信息。', 'success')
  window.clearTimeout(captchaCloseTimer)
  captchaCloseTimer = window.setTimeout(() => { captchaOpen.value = false }, 620)
}

const openRegisterPreview = () => pushToast('邀请注册预览', '注册流程将在后续批次接入，当前没有创建账号。', 'info')
const openForgotPreview = () => pushToast('找回密码预览', '当前为界面预览，未发送邮件或 Bark 消息。', 'info')
const openBarkHelp = () => pushToast('Bark 登录预览', '当前不会发送 Bark 验证码，点击“填入演示”可查看表单状态。', 'info')

// 工作台里的提示统一回到根页面，沿用 B01 已审核的 Toast 位置、颜色和队列规则。
const handleWorkspaceToast = ({ title, message, type }) => pushToast(title, message, type)

// 退出工作台只回到本地登录预览，不清除主题偏好，也不伪造真实退出请求。
const backToLoginPreview = () => {
  showWorkspace.value = false
  pushToast('已回到登录预览', '当前没有真实会话需要退出。', 'info')
}
// ===== 表单校验逻辑结束 =====
</script>

<template>
  <!-- 登录页整体容器开始：主题、品牌背景和响应式布局都从这里向下传递。 -->
  <div class="app-shell" :class="[`theme-${resolvedTheme}`, { 'app-shell--workspace': showWorkspace }]">
    <!-- B02 工作台预览开始：登录页审核通过后从这里进入导航与响应式布局。 -->
    <WorkspaceShell
      v-if="showWorkspace"
      :theme-preference="themePreference"
      :resolved-theme="resolvedTheme"
      @update:theme-preference="themePreference = $event"
      @toast="handleWorkspaceToast"
      @back-to-login="backToLoginPreview"
    />
    <!-- B02 工作台预览结束。 -->

    <!-- B01 登录预览开始：保留原有登录页，便于随时回看已审核的视觉和表单状态。 -->
    <template v-else>
    <!-- 顶部工具栏模块开始：保留产品标识、预览状态和主题切换。 -->
    <header class="topbar page-width">
      <a class="topbar__brand" href="#main-content" aria-label="回到留客台登录内容">
        <span class="brand-mark brand-mark--small" aria-hidden="true">
          <svg viewBox="0 0 44 44" focusable="false"><path d="M7 22c0-8.3 6.7-15 15-15 4.8 0 9.1 2.3 11.8 5.8-2.2-1.4-4.7-2.1-7.4-2.1-7.7 0-13.9 5.6-15 13.1-.2-.6-.4-1.2-.4-1.8Z" /><path d="M37 22c0 8.3-6.7 15-15 15-4.8 0-9.1-2.3-11.8-5.8 2.2 1.4 4.7 2.1 7.4 2.1 7.7 0 13.9-5.6 15-13.1.2.6.4 1.2.4 1.8Z" /></svg>
        </span>
        <span class="topbar__brand-text"><strong>留客台</strong><small>retention desk</small></span>
      </a>
      <div class="topbar__actions">
        <span class="preview-pill"><span class="preview-pill__dot" />界面预览</span>
        <ThemeSwitcher v-model="themePreference" />
      </div>
    </header>
    <!-- 顶部工具栏模块结束。 -->

    <main id="main-content" class="auth-layout page-width">
      <!-- 品牌介绍模块开始：桌面展示产品价值，手机自动收敛为短说明。 -->
      <section class="brand-panel" aria-labelledby="brand-title">
        <div class="brand-panel__orbit brand-panel__orbit--one" aria-hidden="true" />
        <div class="brand-panel__orbit brand-panel__orbit--two" aria-hidden="true" />
        <div class="brand-panel__content">
          <p class="eyebrow eyebrow--on-blue">电信客户流失分析 · 留存工作台</p>
          <h1 id="brand-title">把每一次流失预警<br /><span>变成可跟进的行动。</span></h1>
          <p class="brand-panel__lead">从历史数据、风险预测到团队跟进，让运营团队在同一张工作台上看清重点、安排动作、复盘结果。</p>

          <div class="signal-card" aria-label="系统能力摘要">
            <div class="signal-card__header"><span>今日工作脉络</span><span class="signal-card__status"><i />系统设计预览</span></div>
            <div class="signal-card__line"><span class="signal-card__node is-done">01</span><span>识别高风险客户</span><b>已准备</b></div>
            <div class="signal-card__line"><span class="signal-card__node is-current">02</span><span>安排跟进动作</span><b>待接入</b></div>
            <div class="signal-card__line"><span class="signal-card__node">03</span><span>复盘留存结果</span><b>待接入</b></div>
          </div>

          <ul class="brand-panel__trust-list">
            <li><span class="trust-icon">↗</span><span>按角色展示今天最重要的下一步</span></li>
            <li><span class="trust-icon">◌</span><span>让数据范围、模型口径和操作结果都能追溯</span></li>
          </ul>
        </div>
        <span class="brand-panel__stamp" aria-hidden="true">TELCO<br />RETENTION<br />DESK</span>
      </section>
      <!-- 品牌介绍模块结束。 -->

      <!-- 登录表单模块开始：B01 只做本地演示，真实接口留给后续批次。 -->
      <section class="auth-card-wrap" aria-labelledby="login-title">
        <div class="auth-card">
          <div class="auth-card__heading">
            <div class="heading-row">
              <div>
                <p class="eyebrow">WELCOME BACK</p>
                <h2 id="login-title">登录留客台</h2>
              </div>
              <button type="button" class="text-button" @click="fillDemo">填入演示</button>
            </div>
            <p>使用手机号或工作邮箱进入你的工作台。</p>
          </div>

          <div class="demo-notice" role="status">
            <span class="demo-notice__icon" aria-hidden="true">i</span>
            <p><strong>当前为界面预览</strong><span>不会连接数据库、创建账号或提交登录。</span></p>
          </div>

          <div class="method-switch" role="tablist" aria-label="选择登录方式">
            <button type="button" role="tab" :aria-selected="loginMethod === 'password'" :class="{ 'is-active': loginMethod === 'password' }" @click="switchLoginMethod('password')">密码登录</button>
            <button type="button" role="tab" :aria-selected="loginMethod === 'bark'" :class="{ 'is-active': loginMethod === 'bark' }" @click="switchLoginMethod('bark')">Bark 验证码</button>
          </div>

          <form class="login-form" :class="{ 'is-shaking': formShake }" novalidate @submit.prevent="handleSubmit">
            <!-- 账号字段开始：支持手机号和工作邮箱，输入框下方保留规则说明。 -->
            <div class="form-field" :class="{ 'is-invalid': loginIdError }">
              <div class="form-field__label-row">
                <label for="login-id">{{ loginMethod === 'password' ? '手机号或工作邮箱' : '绑定 Bark 的手机号' }}</label>
                <span class="required-mark">必填</span>
              </div>
              <div class="input-shell">
                <span class="input-shell__icon" aria-hidden="true">@</span>
                <input id="login-id" v-model="loginId" :inputmode="loginMethod === 'password' ? 'email' : 'tel'" :maxlength="loginMethod === 'password' ? 254 : 18" autocomplete="username" :placeholder="loginMethod === 'password' ? '例如 ops@telco.local' : '例如 138 0000 0000'" :aria-invalid="Boolean(loginIdError)" :aria-describedby="loginIdError ? 'login-id-error' : 'login-id-hint'" @blur="markTouched('loginId')" />
                <button v-if="loginId" type="button" class="input-clear" aria-label="清空登录标识" @click="loginId = ''">×</button>
              </div>
              <p v-if="!loginIdError" id="login-id-hint" class="field-hint">{{ loginMethod === 'password' ? '手机号可用空格或短横线分隔，邮箱只支持英文、数字和常用符号。' : '请输入 11 位手机号，空格和短横线会自动按分隔符处理。' }}</p>
              <p v-else id="login-id-error" class="field-error" role="alert">{{ loginIdError }}</p>
            </div>
            <!-- 账号字段结束。 -->

            <!-- 密码字段开始：显示密码按钮与实时强度组件保持独立点击区域。 -->
            <div v-if="loginMethod === 'password'" class="form-field" :class="{ 'is-invalid': passwordError }">
              <div class="form-field__label-row">
                <label for="login-password">密码</label>
                <button type="button" class="field-action" :aria-label="showPassword ? '隐藏密码' : '显示密码'" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</button>
              </div>
              <div class="input-shell">
                <span class="input-shell__icon" aria-hidden="true">••</span>
                <input id="login-password" v-model="password" :type="showPassword ? 'text' : 'password'" autocomplete="current-password" maxlength="16" placeholder="请输入 8–16 个字符" :aria-invalid="Boolean(passwordError)" :aria-describedby="passwordError ? 'password-error' : 'password-strength-hint'" @blur="markTouched('password')" />
                <button type="button" class="input-clear" :aria-label="showPassword ? '隐藏密码' : '显示密码'" @click="showPassword = !showPassword">{{ showPassword ? '◉' : '◌' }}</button>
              </div>
              <p v-if="passwordError" id="password-error" class="field-error" role="alert">{{ passwordError }}</p>
              <!-- 密码强度始终保留。长度错误出现时，错误文字和强度条同时展示，避免用户失去修改方向。 -->
              <PasswordStrength :password="password" :has-validation-error="Boolean(passwordError)" />
            </div>
            <!-- 密码字段结束。 -->

            <!-- Bark 验证码字段开始：只展示表单和等待反馈，不执行外部发送。 -->
            <div v-else class="form-field" :class="{ 'is-invalid': barkCodeError }">
              <div class="form-field__label-row">
                <label for="bark-code">Bark 登录验证码</label>
                <span class="required-mark">6 位</span>
              </div>
              <div class="input-shell">
                <span class="input-shell__icon" aria-hidden="true">#</span>
                <input id="bark-code" v-model="barkCode" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]*" placeholder="请输入手机收到的验证码" :aria-invalid="Boolean(barkCodeError)" :aria-describedby="barkCodeError ? 'bark-code-error' : 'bark-code-hint'" @blur="markTouched('barkCode')" />
                <button type="button" class="code-preview-button" @click="openBarkHelp">预览发送</button>
              </div>
              <p v-if="!barkCodeError" id="bark-code-hint" class="field-hint">Bark 登录码 5 分钟有效，当前不会真的发送消息。</p>
              <p v-else id="bark-code-error" class="field-error" role="alert">{{ barkCodeError }}</p>
            </div>
            <!-- Bark 验证码字段结束。 -->

            <!-- 表单辅助操作开始：本地预览用开关模拟需要人机验证的情况。 -->
            <div class="form-options">
              <label class="check-control"><input v-model="rememberAccount" type="checkbox" /><span class="check-control__box" aria-hidden="true" /><span>记住登录账号</span></label>
              <button type="button" class="text-button text-button--muted" @click="openForgotPreview">忘记密码？</button>
            </div>
            <label class="demo-toggle"><input v-model="needsCaptcha" type="checkbox" /><span class="demo-toggle__track" aria-hidden="true"><i /></span><span><strong>模拟需要安全验证</strong><small>打开后，提交时会显示三种验证码题型</small></span></label>
            <!-- 表单辅助操作结束。 -->

            <button type="submit" class="button button--primary button--submit" :disabled="isSubmitting">
              <span v-if="isSubmitting" class="button-spinner" aria-hidden="true" />
              <span>{{ isSubmitting ? '正在检查…' : '进入工作台' }}</span>
              <span v-if="!isSubmitting" aria-hidden="true">↗</span>
            </button>
          </form>

          <div class="auth-divider"><span>还没有账号？</span></div>
          <!-- “没有账号”区域只放邀请注册入口。Bark 属于登录方式，已放在上方的登录方式切换区。 -->
          <div class="auth-secondary-actions">
            <button type="button" class="button button--secondary" @click="openRegisterPreview">邀请注册</button>
          </div>
          <p class="auth-card__footnote">首次使用请在服务器主机完成超级管理员初始化。普通用户通过局域网地址访问，数据库连接信息只在服务器控制台显示。</p>
        </div>
      </section>
      <!-- 登录表单模块结束。 -->
    </main>

    <!-- 页面底部状态模块开始：让演示边界和后续入口保持可见。 -->
    <footer class="page-footer page-width">
      <span>留客台 · 电信客户流失分析与留存系统</span>
      <span class="page-footer__meta"><i />B01 界面预览 · 未连接业务服务</span>
    </footer>
    <!-- 页面底部状态模块结束。 -->

    </template>
    <!-- B01 登录预览结束。 -->

    <ToastStack :items="toasts" @dismiss="dismissToast" />
    <CaptchaPanel v-model="captchaOpen" @verified="handleCaptchaVerified" />
  </div>
  <!-- 登录页整体容器结束。 -->
</template>
