<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'verified'])

const mode = ref('slider')
const sliderValue = ref(0)
const selectedIcons = ref([])
const imageCode = ref('')
const challengeVersion = ref(1)
const feedback = ref('')
const isSuccess = ref(false)
const demoStatus = ref('ready')

const iconOptions = [
  { symbol: '⌂', name: '房屋' },
  { symbol: '♢', name: '菱形' },
  { symbol: '✦', name: '星芒' },
  { symbol: '◒', name: '月相' },
  { symbol: '⌁', name: '波纹' },
  { symbol: '⬡', name: '六边形' },
  { symbol: '◉', name: '圆点' },
  { symbol: '⌘', name: '指令' },
  { symbol: '✚', name: '加号' },
]

const tabs = [
  { value: 'slider', label: '滑动拼图', short: '拼图' },
  { value: 'icons', label: '图标点选', short: '点选' },
  { value: 'image', label: '字符图形', short: '字符' },
]

const currentTabLabel = computed(() => tabs.find((tab) => tab.value === mode.value)?.label ?? '安全验证')

// 每次打开或切换题型都重新生成本地演示题，避免旧答案覆盖当前题目。
const resetChallenge = () => {
  sliderValue.value = 0
  selectedIcons.value = []
  imageCode.value = ''
  feedback.value = ''
  isSuccess.value = false
  demoStatus.value = 'ready'
  challengeVersion.value += 1
}

const closePanel = () => {
  emit('update:modelValue', false)
  resetChallenge()
}

const changeMode = (value) => {
  mode.value = value
  resetChallenge()
}

// B01 用状态按钮展示加载、过期、冷却和断网反馈，后续批次再接真实服务端状态。
const previewStatus = (status) => {
  demoStatus.value = status
  isSuccess.value = false
  const messages = {
    ready: '',
    loading: '正在加载安全验证题目，请稍候。',
    expired: '这道题已过期，请点击“换一题”重新获取。',
    cooldown: '操作过于频繁，请在 60 秒后再试。',
    offline: '网络异常，题目没有加载成功。请检查连接后重试。',
  }
  feedback.value = messages[status]
}

const toggleIcon = (index) => {
  if (selectedIcons.value.includes(index)) {
    selectedIcons.value = selectedIcons.value.filter((item) => item !== index)
    return
  }
  if (selectedIcons.value.length < 3) selectedIcons.value.push(index)
}

// 拼图演示只要求滑块到达八成位置，展示跟手、成功和失败三种状态。
const verifySlider = () => {
  if (sliderValue.value < 80) {
    feedback.value = '再向右一点，拼图还没有对齐。'
    return
  }
  markSuccess()
}

// 点选演示要求选择三个图标，实际题目答案由服务端生成，当前不会发送任何数据。
const verifyIcons = () => {
  if (selectedIcons.value.length !== 3) {
    feedback.value = '请点选三个图标后再提交。'
    return
  }
  markSuccess()
}

// 字符演示接受五位以上输入，避免用户需要猜测本地预览的隐藏答案。
const verifyImage = () => {
  if (imageCode.value.trim().length < 5) {
    feedback.value = '请输入图中至少五个字符。'
    return
  }
  markSuccess()
}

const markSuccess = () => {
  feedback.value = '安全验证演示完成，未提交登录或发送申请。'
  isSuccess.value = true
  emit('verified')
}

const submitChallenge = () => {
  if (demoStatus.value !== 'ready') return
  if (mode.value === 'slider') verifySlider()
  if (mode.value === 'icons') verifyIcons()
  if (mode.value === 'image') verifyImage()
}

watch(() => props.modelValue, (visible) => {
  if (visible) resetChallenge()
})
</script>

<template>
  <!-- 人机验证浮层开始：只做 B01 本地演示，不调用接口、不产生凭据。 -->
  <Teleport to="body">
    <Transition name="overlay-fade">
      <div v-if="modelValue" class="captcha-overlay" role="presentation" @click.self="closePanel">
        <section class="captcha-panel" role="dialog" aria-modal="true" aria-labelledby="captcha-title">
          <div class="captcha-panel__header">
            <div>
              <span class="eyebrow">安全验证 · 本地预览</span>
              <h2 id="captcha-title">确认你是真人操作</h2>
              <p>完成下面的小题后，才会继续演示当前动作。</p>
            </div>
            <button type="button" class="icon-button" aria-label="关闭安全验证" @click="closePanel">×</button>
          </div>

          <div class="captcha-tabs" role="tablist" :aria-label="`切换${currentTabLabel}题型`">
            <button
              v-for="tab in tabs"
              :key="tab.value"
              type="button"
              class="captcha-tabs__button"
              :class="{ 'is-active': mode === tab.value }"
              role="tab"
              :aria-selected="mode === tab.value"
              @click="changeMode(tab.value)"
            >
              <span class="captcha-tabs__short">{{ tab.short }}</span>
              <span class="captcha-tabs__long">{{ tab.label }}</span>
            </button>
          </div>

          <div class="captcha-state-preview" role="group" aria-label="切换验证状态预览">
            <span>状态预览</span>
            <button type="button" :class="{ 'is-active': demoStatus === 'ready' }" @click="previewStatus('ready')">正常</button>
            <button type="button" :class="{ 'is-active': demoStatus === 'loading' }" @click="previewStatus('loading')">加载中</button>
            <button type="button" :class="{ 'is-active': demoStatus === 'expired' }" @click="previewStatus('expired')">过期</button>
            <button type="button" :class="{ 'is-active': demoStatus === 'cooldown' }" @click="previewStatus('cooldown')">冷却</button>
            <button type="button" :class="{ 'is-active': demoStatus === 'offline' }" @click="previewStatus('offline')">网络异常</button>
          </div>

          <div class="captcha-demo" :key="challengeVersion">
            <div v-if="demoStatus !== 'ready'" class="captcha-status-view" role="status">
              <span v-if="demoStatus === 'loading'" class="captcha-status-view__spinner" aria-hidden="true" />
              <span v-else class="captcha-status-view__mark" aria-hidden="true">{{ demoStatus === 'offline' ? '!' : demoStatus === 'cooldown' ? '◷' : '↻' }}</span>
              <strong>{{ demoStatus === 'loading' ? '正在准备安全验证' : demoStatus === 'expired' ? '验证题已过期' : demoStatus === 'cooldown' ? '暂时不能继续验证' : '验证服务暂时不可用' }}</strong>
              <p>{{ feedback }}</p>
            </div>
            <div v-else-if="mode === 'slider'" class="captcha-demo__content">
              <div class="puzzle-scene" aria-label="滑动拼图演示图">
                <div class="puzzle-scene__sky" />
                <div class="puzzle-scene__mountain puzzle-scene__mountain--one" />
                <div class="puzzle-scene__mountain puzzle-scene__mountain--two" />
                <div class="puzzle-scene__target" :style="{ left: `${Math.min(sliderValue, 85)}%` }">◆</div>
              </div>
              <label class="captcha-range-label" for="puzzle-range">拖动滑块，让图形与缺口重合</label>
              <input id="puzzle-range" v-model="sliderValue" class="captcha-range" type="range" min="0" max="100" aria-label="拖动拼图滑块" />
            </div>

            <div v-else-if="mode === 'icons'" class="captcha-demo__content">
              <p class="captcha-question">请点选三个形状图标</p>
              <div class="icon-grid" role="group" aria-label="选择三个图标">
                <button
                  v-for="(item, index) in iconOptions"
                  :key="item.name"
                  type="button"
                  class="icon-grid__item"
                  :class="{ 'is-selected': selectedIcons.includes(index) }"
                  :aria-pressed="selectedIcons.includes(index)"
                  :aria-label="item.name"
                  @click="toggleIcon(index)"
                >
                  <span aria-hidden="true">{{ item.symbol }}</span>
                </button>
              </div>
              <p class="captcha-selection-count">已选择 {{ selectedIcons.length }} / 3</p>
            </div>

            <div v-else class="captcha-demo__content">
              <p class="captcha-question">请输入图中的字符</p>
              <div class="image-code" aria-label="字符图形演示">
                <span>Q</span><span>8</span><span>M</span><span>2</span><span>P</span>
              </div>
              <label class="sr-only" for="image-code-input">字符图形答案</label>
              <input id="image-code-input" v-model="imageCode" class="text-input captcha-code-input" autocomplete="off" placeholder="输入至少五个字符" @keyup.enter="submitChallenge" />
              <p class="captcha-help">当前为本地预览，答案不会发送到服务器。</p>
            </div>
          </div>

          <p v-if="feedback" class="captcha-feedback" :class="{ 'is-success': isSuccess }" role="status">{{ feedback }}</p>

          <div class="captcha-panel__footer">
            <button type="button" class="button button--ghost" @click="resetChallenge">换一题</button>
            <button type="button" class="button button--primary" :disabled="isSuccess" @click="submitChallenge">{{ isSuccess ? '已完成演示' : '确认验证' }}</button>
          </div>
          <p class="captcha-panel__privacy">本地界面预览不会提交密码、答案、登录请求或任何个人信息。</p>
        </section>
      </div>
    </Transition>
  </Teleport>
  <!-- 人机验证浮层结束。 -->
</template>
