<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import CustomerListPreview from './CustomerListPreview.vue'
import ThemeSwitcher from './ThemeSwitcher.vue'

// ===== 工作台状态开始 =====
// B02 只演示导航和布局。这里的角色、指标、通知和客户数量都是内存里的假数据，后续接接口时再替换。
const props = defineProps({
  themePreference: {
    type: String,
    default: 'system',
  },
  resolvedTheme: {
    type: String,
    default: 'light',
  },
})

const emit = defineEmits(['update:themePreference', 'back-to-login', 'toast'])

const activePage = ref('today')
const selectedRole = ref('主管')
const sidebarCollapsed = ref(false)
const mobileMenuOpen = ref(false)
const roleMenuOpen = ref(false)
const profileMenuOpen = ref(false)
const notificationOpen = ref(false)
const searchOpen = ref(false)
const privacyMode = ref(false)
const reduceMotion = ref(false)
const announcementVisible = ref(true)
const confirmOpen = ref(false)
const riskPanelState = ref('ready')
const selectedRiskFilter = ref('')
const riskDetailOpen = ref(false)
const isRefreshing = ref(false)
const navigationLoading = ref(false)
const lastUpdated = ref('刚刚')
const searchText = ref('')
const workspaceSearch = ref(null)
let navigationTimer
let refreshTimer
let riskStateTimer

// 角色只控制演示时可见的导航项。正式权限会由服务端再次核对，前端隐藏菜单不能替代权限校验。
const roleDefinitions = {
  主管: { description: '查看团队指标、安排跟进并复盘结果', initials: '主' },
  分析师: { description: '管理数据集、训练实验和模型版本', initials: '分' },
  专员: { description: '处理本人待办并记录客户跟进', initials: '专' },
}

const navigationGroups = [
  {
    label: '工作台',
    icon: '⌂',
    items: [
      { id: 'today', label: '今日工作', hint: '风险与待办总览', icon: '↗', roles: ['主管', '分析师', '专员'] },
      { id: 'team', label: '团队概览', hint: '工作量与完成率', icon: '◎', roles: ['主管'] },
    ],
  },
  {
    label: '数据中心',
    icon: '▦',
    items: [
      { id: 'datasets', label: '数据集', hint: '版本与质量', icon: '▤', roles: ['主管', '分析师'] },
      { id: 'imports', label: '导入记录', hint: '任务与错误行', icon: '⇩', roles: ['主管', '分析师'] },
    ],
  },
  {
    label: '模型与预测',
    icon: '◌',
    items: [
      { id: 'experiments', label: '训练实验', hint: '参数与进度', icon: '△', roles: ['主管', '分析师'] },
      { id: 'predictions', label: '风险预测', hint: '单条与批量', icon: '⌁', roles: ['主管', '分析师', '专员'] },
    ],
  },
  {
    label: '客户跟进',
    icon: '◍',
    items: [
      { id: 'tasks', label: '我的待办', hint: '今天需要完成', icon: '✓', roles: ['主管', '专员'] },
      { id: 'assignment', label: '团队分派', hint: '安排跟进任务', icon: '⇄', roles: ['主管'] },
    ],
  },
]

const pageMeta = {
  today: { title: '今日工作', subtitle: '先处理最需要行动的客户，再回看团队进度。', eyebrow: '工作台 / 今日工作' },
  team: { title: '团队概览', subtitle: '查看当前团队的风险范围、工作量与完成情况。', eyebrow: '工作台 / 团队概览' },
  datasets: { title: '数据集', subtitle: '管理导入版本、字段质量和可用于预测的数据范围。', eyebrow: '数据中心 / 数据集' },
  imports: { title: '导入记录', subtitle: '查看数据导入任务、进度和需要修正的错误行。', eyebrow: '数据中心 / 导入记录' },
  experiments: { title: '训练实验', subtitle: '记录模型参数、训练进度和待审核的实验结果。', eyebrow: '模型与预测 / 训练实验' },
  predictions: { title: '风险预测', subtitle: '使用已发布的模型试算单个客户或一批名单。', eyebrow: '模型与预测 / 风险预测' },
  tasks: { title: '我的待办', subtitle: '按优先级完成今天的客户联系和结果记录。', eyebrow: '客户跟进 / 我的待办' },
  assignment: { title: '团队分派', subtitle: '在确认范围和工作量后，把客户分派给合适的专员。', eyebrow: '客户跟进 / 团队分派' },
}

const activePageMeta = computed(() => pageMeta[activePage.value] || pageMeta.today)
const currentRole = computed(() => roleDefinitions[selectedRole.value])
const visibleNavigationGroups = computed(() => navigationGroups
  .map((group) => ({ ...group, items: group.items.filter((item) => item.roles.includes(selectedRole.value)) }))
  .filter((group) => group.items.length > 0))

const activePageItem = computed(() => navigationGroups
  .flatMap((group) => group.items)
  .find((item) => item.id === activePage.value) || navigationGroups[0].items[0])

const selectedRiskRow = computed(() => riskRows.value.find((row) => row.key === selectedRiskFilter.value) || null)

const maskedValue = (value) => privacyMode.value ? '•••' : value
const metrics = computed(() => [
  { label: '本批成功预测', value: maskedValue('94'), unit: '人', trend: '+8.4%', tone: 'blue', note: '当前演示名单' },
  { label: '高风险客户', value: maskedValue('21'), unit: '人', trend: '22.3%', tone: 'danger', note: '需要优先跟进' },
  { label: '可分派', value: maskedValue('46'), unit: '人', trend: '48.9%', tone: 'signal', note: '已排除重复任务' },
  { label: '今日待回访', value: maskedValue('23'), unit: '人', trend: '6 已逾期', tone: 'accent', note: '按团队时区计算' },
])

const riskRows = computed(() => [
  { key: 'high', label: '高风险', count: maskedValue('21'), rawCount: '21', ratio: '22.3%', percent: 22.3, width: '22%', rotate: '-90', tone: 'danger', description: '优先查看已经超过计划时间或近期行为明显变差的客户。' },
  { key: 'medium', label: '中风险', count: maskedValue('31'), rawCount: '31', ratio: '33.0%', percent: 33, width: '33%', rotate: '-10', tone: 'warning', description: '适合结合套餐、合约和近期联系结果继续判断。' },
  { key: 'low', label: '低风险', count: maskedValue('42'), rawCount: '42', ratio: '44.7%', percent: 44.7, width: '45%', rotate: '109', tone: 'safe', description: '当前没有明显流失信号，可以保留在常规观察范围。' },
])

const searchResults = computed(() => {
  const query = searchText.value.trim().toLowerCase()
  const entries = [
    { type: '页面', title: '今日工作', detail: '查看风险与待办总览', id: 'today' },
    { type: '页面', title: '团队概览', detail: '查看工作量与完成率', id: 'team' },
    { type: '客户', title: 'C-202612-0186', detail: '高风险 · 需要今天回访', id: 'tasks' },
    { type: '任务', title: '导入记录 #20261219-03', detail: '已完成 · 1,200 行', id: 'imports' },
  ]
  if (!query) return entries.slice(0, 2)
  return entries.filter((entry) => `${entry.title}${entry.detail}${entry.type}`.toLowerCase().includes(query))
})
// ===== 工作台状态结束 =====

// ===== 通用反馈逻辑开始 =====
// 子组件只负责发出“发生了什么”，Toast 的队列仍由根页面统一管理，保证全站样式和数量规则一致。
const notify = (title, message, type = 'info') => emit('toast', { title, message, type })

const selectPage = (pageId) => {
  const pageItem = navigationGroups.flatMap((group) => group.items).find((item) => item.id === pageId)
  if (pageItem && !pageItem.roles.includes(selectedRole.value)) {
    notify('当前角色暂不可访问', `${selectedRole.value}没有“${pageItem.label}”权限，请切换到有权限的角色。`, 'error')
    return
  }
  if (pageId === activePage.value) {
    mobileMenuOpen.value = false
    return
  }
  activePage.value = pageId
  mobileMenuOpen.value = false
  roleMenuOpen.value = false
  navigationLoading.value = true
  window.clearTimeout(navigationTimer)
  navigationTimer = window.setTimeout(() => {
    navigationLoading.value = false
    notify('页面已切换', `${pageMeta[pageId]?.title || '工作台'}仍使用当前演示范围。`, 'info')
  }, 360)
}

const selectRole = (role) => {
  selectedRole.value = role
  roleMenuOpen.value = false
  const activeStillVisible = visibleNavigationGroups.value.some((group) => group.items.some((item) => item.id === activePage.value))
  if (!activeStillVisible) activePage.value = visibleNavigationGroups.value[0]?.items[0]?.id || 'today'
  notify('演示角色已切换', `${role}可以看到${currentRole.value.description}。`, 'success')
}

const togglePrivacy = () => {
  privacyMode.value = !privacyMode.value
  notify(privacyMode.value ? '隐私遮挡已打开' : '隐私遮挡已关闭', privacyMode.value ? '指标中的数量已暂时遮挡，适合投屏或旁人查看。' : '指标数量已恢复显示。', 'info')
}

const refreshWorkspace = () => {
  if (isRefreshing.value) return
  isRefreshing.value = true
  notify('正在刷新工作台', '只更新当前演示页面的摘要信息。', 'info')
  window.clearTimeout(refreshTimer)
  refreshTimer = window.setTimeout(() => {
    isRefreshing.value = false
    lastUpdated.value = '刚刚更新'
    notify('工作台已更新', '当前页面的数据时间已刷新。', 'success')
  }, 720)
}

const openSearch = () => {
  searchOpen.value = true
  searchText.value = ''
  window.setTimeout(() => workspaceSearch.value?.focus(), 0)
}

const chooseSearchResult = (result) => {
  searchOpen.value = false
  selectPage(result.id)
  notify('已打开搜索结果', result.title, 'info')
}

const toggleReduceMotion = () => {
  reduceMotion.value = !reduceMotion.value
  notify(reduceMotion.value ? '已减少动效' : '已恢复动效', reduceMotion.value ? '页面会保留必要的状态反馈，关闭非必要过渡。' : '页面过渡和按压反馈已恢复。', 'info')
}

const handleConfirm = () => {
  confirmOpen.value = false
  notify('已创建预览任务', '正式分派前还会再次核对人数、范围和权限。', 'success')
}

// B04 图表联动逻辑。点击风险段先显示短暂加载，再保留筛选标签，正式系统接入接口后替换这段内存状态。
const selectRiskFilter = (row) => {
  selectedRiskFilter.value = row.key
  riskPanelState.value = 'loading'
  riskDetailOpen.value = false
  window.clearTimeout(riskStateTimer)
  riskStateTimer = window.setTimeout(() => {
    riskPanelState.value = 'ready'
    notify('已锁定风险筛选', `${row.label} · ${privacyMode.value ? '数量已遮挡' : `${row.rawCount} 人`} · ${row.ratio}`, 'info')
  }, 420)
}

const openRiskList = () => {
  if (!selectedRiskFilter.value) return
  activePage.value = 'tasks'
  mobileMenuOpen.value = false
  notify('已打开客户名单', `${selectedRiskRow.value?.label || '当前风险'}筛选已带入列表。`, 'info')
}

const clearRiskFilter = () => {
  selectedRiskFilter.value = ''
  riskPanelState.value = 'ready'
  riskDetailOpen.value = false
}

const setRiskPanelState = (state) => {
  riskPanelState.value = state
  riskDetailOpen.value = false
}

const handleListBack = () => {
  activePage.value = 'today'
  notify('已返回工作台', selectedRiskRow.value ? `仍保留${selectedRiskRow.value.label}筛选条件。` : '已回到当前工作台。', 'info')
}

// B03 列表组件仍然使用根页面统一的 Toast 队列，避免列表页面出现第二套通知位置。
const handleListToast = ({ title, message, type }) => notify(title, message, type)

const closeLayers = () => {
  mobileMenuOpen.value = false
  roleMenuOpen.value = false
  profileMenuOpen.value = false
  notificationOpen.value = false
  searchOpen.value = false
  if (confirmOpen.value) confirmOpen.value = false
}

const handleKeydown = (event) => {
  if (event.key === 'Escape') closeLayers()
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    openSearch()
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  window.clearTimeout(navigationTimer)
  window.clearTimeout(refreshTimer)
  window.clearTimeout(riskStateTimer)
})
// ===== 通用反馈逻辑结束 =====
</script>

<template>
  <!-- 工作台外壳开始：桌面侧栏、顶部栏、主内容和手机底部导航共用这一层。 -->
  <section class="workspace-shell" :class="{ 'is-sidebar-collapsed': sidebarCollapsed, 'is-reduced-motion': reduceMotion }" aria-label="留客台工作台预览">
    <div v-if="navigationLoading" class="workspace-loading-bar" role="progressbar" aria-label="正在切换页面" />

    <!-- 工作台顶部栏开始：团队、全局搜索、任务、通知、隐私和个人菜单集中在这里。 -->
    <header class="workspace-topbar">
      <div class="workspace-topbar__left">
        <button type="button" class="workspace-icon-button workspace-menu-button" :aria-label="mobileMenuOpen ? '关闭导航' : '打开导航'" :aria-expanded="mobileMenuOpen" @click="mobileMenuOpen = !mobileMenuOpen">☰</button>
        <button type="button" class="workspace-brand" aria-label="回到今日工作" @click="selectPage('today')">
          <span class="brand-mark brand-mark--small" aria-hidden="true">
            <svg viewBox="0 0 44 44" focusable="false"><path d="M7 22c0-8.3 6.7-15 15-15 4.8 0 9.1 2.3 11.8 5.8-2.2-1.4-4.7-2.1-7.4-2.1-7.7 0-13.9 5.6-15 13.1-.2-.6-.4-1.2-.4-1.8Z" /><path d="M37 22c0 8.3-6.7 15-15 15-4.8 0-9.1-2.3-11.8-5.8 2.2 1.4 4.7 2.1 7.4 2.1 7.7 0 13.9-5.6 15-13.1.2.6-.4 1.2-.4 1.8Z" /></svg>
          </span>
          <span><strong>留客台</strong><small>retention desk</small></span>
        </button>
        <div class="workspace-team-switcher">
          <button type="button" class="workspace-team-switcher__button" aria-label="切换团队" @click="notify('团队切换预览', '当前演示只开放华东运营组。', 'info')">
            <span class="workspace-team-switcher__dot" />
            <span><b>华东运营组</b><small>当前工作范围</small></span>
            <span aria-hidden="true">⌄</span>
          </button>
        </div>
      </div>

      <div class="workspace-topbar__context" aria-live="polite">
        <span>{{ activePageMeta.eyebrow }}</span>
        <i aria-hidden="true" />
        <span>更新于 {{ lastUpdated }}</span>
      </div>

      <div class="workspace-topbar__actions">
        <button type="button" class="workspace-search-trigger" aria-label="打开全局搜索" @click="openSearch"><span aria-hidden="true">⌕</span><span>搜索</span><kbd>Ctrl K</kbd></button>
        <button type="button" class="workspace-icon-button workspace-task-button" aria-label="查看任务" @click="selectPage('tasks')"><span aria-hidden="true">✓</span><b>2</b></button>
        <button type="button" class="workspace-icon-button workspace-notice-button" aria-label="查看通知" :aria-expanded="notificationOpen" @click="notificationOpen = !notificationOpen; profileMenuOpen = false"><span aria-hidden="true">♢</span><i /></button>
        <button type="button" class="workspace-privacy-button" :class="{ 'is-active': privacyMode }" :aria-pressed="privacyMode" @click="togglePrivacy"><span aria-hidden="true">{{ privacyMode ? '◉' : '◌' }}</span><span>{{ privacyMode ? '已遮挡' : '隐私' }}</span></button>
        <ThemeSwitcher :model-value="props.themePreference" @update:model-value="emit('update:themePreference', $event)" />
        <div class="workspace-profile">
          <button type="button" class="workspace-profile__button" aria-label="打开个人菜单" :aria-expanded="profileMenuOpen" @click="profileMenuOpen = !profileMenuOpen; notificationOpen = false">
            <span class="workspace-avatar">管</span>
            <span><b>运营主管</b><small>{{ selectedRole }}</small></span>
            <span aria-hidden="true">⌄</span>
          </button>
          <div v-if="profileMenuOpen" class="workspace-popover workspace-profile__popover">
            <div class="workspace-popover__heading"><span class="workspace-avatar workspace-avatar--large">管</span><span><b>运营主管</b><small>ops@telco.local</small></span></div>
            <button type="button" @click="roleMenuOpen = !roleMenuOpen">切换演示角色 <span aria-hidden="true">↔</span></button>
            <div v-if="roleMenuOpen" class="workspace-role-list">
              <button v-for="(_, role) in roleDefinitions" :key="role" type="button" :class="{ 'is-active': selectedRole === role }" @click="selectRole(role)"><span>{{ roleDefinitions[role].initials }}</span><span><b>{{ role }}</b><small>{{ roleDefinitions[role].description }}</small></span><strong v-if="selectedRole === role">✓</strong></button>
            </div>
            <button type="button" @click="toggleReduceMotion">{{ reduceMotion ? '恢复页面动效' : '减少页面动效' }} <span aria-hidden="true">◌</span></button>
            <button type="button" @click="notify('个人中心预览', '个人资料和偏好设置将在后续批次接入。', 'info')">个人中心 <span aria-hidden="true">↗</span></button>
            <div class="workspace-popover__divider" />
            <button type="button" class="is-danger" @click="emit('back-to-login')">退出预览 <span aria-hidden="true">↩</span></button>
          </div>
        </div>

        <div v-if="notificationOpen" class="workspace-popover workspace-notice-popover">
          <div class="workspace-popover__title"><b>通知</b><button type="button" @click="notificationOpen = false">全部已读</button></div>
          <div class="workspace-notification-item is-unread"><span class="workspace-notification-item__icon">!</span><span><b>发现 2 条新的待办</b><small>高风险客户需要今天完成回访</small><time>刚刚</time></span></div>
          <div class="workspace-notification-item"><span class="workspace-notification-item__icon is-blue">↗</span><span><b>数据批次已准备好</b><small>12 月第 3 批预测可以查看</small><time>12 分钟前</time></span></div>
          <button type="button" class="workspace-popover__more" @click="notify('通知中心预览', '全部通知将在后续批次接入。', 'info')">查看全部通知 <span aria-hidden="true">→</span></button>
        </div>
      </div>
    </header>
    <!-- 工作台顶部栏结束。 -->

    <div class="workspace-body">
      <!-- 桌面侧栏开始：按角色过滤可见菜单，收起后只保留图标并用 title 补充说明。 -->
      <aside class="workspace-sidebar" :class="{ 'is-open': mobileMenuOpen }" aria-label="主导航">
        <div class="workspace-sidebar__head"><span>工作空间</span><button type="button" class="workspace-icon-button" :aria-label="sidebarCollapsed ? '展开导航' : '收起导航'" :aria-expanded="!sidebarCollapsed" @click="sidebarCollapsed = !sidebarCollapsed">{{ sidebarCollapsed ? '→' : '←' }}</button></div>
        <nav class="workspace-nav">
          <div v-for="group in visibleNavigationGroups" :key="group.label" class="workspace-nav__group">
            <p><span>{{ group.icon }}</span><span>{{ group.label }}</span></p>
            <button v-for="item in group.items" :key="item.id" type="button" class="workspace-nav__item" :class="{ 'is-active': activePage === item.id }" :title="`${item.label} · ${item.hint}`" @click="selectPage(item.id)">
              <span class="workspace-nav__item-icon">{{ item.icon }}</span><span class="workspace-nav__item-copy"><b>{{ item.label }}</b><small>{{ item.hint }}</small></span><span v-if="item.id === 'tasks'" class="workspace-nav__badge">2</span>
            </button>
          </div>
        </nav>
        <div class="workspace-sidebar__bottom">
          <button type="button" class="workspace-help-card" @click="notify('新手引导预览', '我们会带你走完筛选、分派和复盘的主要步骤。', 'info')"><span class="workspace-help-card__icon">?</span><span><b>需要一点帮助？</b><small>重新查看工作台引导</small></span></button>
          <button type="button" class="workspace-sidebar__collapse" :aria-label="sidebarCollapsed ? '展开导航' : '收起导航'" :aria-expanded="!sidebarCollapsed" @click="sidebarCollapsed = !sidebarCollapsed"><span aria-hidden="true">{{ sidebarCollapsed ? '→' : '←' }}</span><span>{{ sidebarCollapsed ? '展开导航' : '收起导航' }}</span></button>
        </div>
      </aside>
      <!-- 桌面侧栏结束。 -->

      <button v-if="mobileMenuOpen" type="button" class="workspace-backdrop" aria-label="关闭导航" @click="mobileMenuOpen = false" />

      <!-- 工作台主内容开始：这里放固定范围栏、指标卡和演示数据区。 -->
      <main id="workspace-content" class="workspace-main">
        <div v-if="announcementVisible" class="workspace-announcement" role="status">
          <span class="workspace-announcement__icon">✦</span><span><b>界面预览模式</b><small>当前显示的是 B02 内存演示数据，点击导航可以查看各页面的布局状态。</small></span><button type="button" aria-label="收起预览提示" @click="announcementVisible = false">×</button>
        </div>

        <div v-if="activePage !== 'tasks'" class="workspace-page-heading">
          <div><p class="workspace-eyebrow">{{ activePageMeta.eyebrow }}</p><h1>{{ activePageMeta.title }}</h1><p>{{ activePageMeta.subtitle }}</p></div>
          <div class="workspace-page-heading__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="refreshWorkspace"><span :class="{ 'is-spinning': isRefreshing }" aria-hidden="true">↻</span>刷新</button><button type="button" class="workspace-button workspace-button--primary" @click="confirmOpen = true"><span aria-hidden="true">＋</span>新建跟进</button></div>
        </div>

        <CustomerListPreview v-if="activePage === 'tasks'" :role="selectedRole" :initial-risk-filter="selectedRiskFilter || 'all'" @toast="handleListToast" @back-to-dashboard="handleListBack" />

        <template v-else-if="activePage === 'today' || activePage === 'team'">
          <!-- 指标卡片模块开始：四张卡片统一高度，隐私遮挡只改变数值显示。 -->
          <section class="workspace-metric-grid" aria-label="工作台关键指标">
            <button v-for="metric in metrics" :key="metric.label" type="button" class="workspace-metric-card" :class="`is-${metric.tone}`" @click="metric.label === '高风险客户' ? selectRiskFilter(riskRows[0]) : notify('指标详情预览', `${metric.label} · ${metric.note}`, 'info')">
              <div class="workspace-metric-card__head"><span>{{ metric.label }}</span><span class="workspace-metric-card__icon" aria-hidden="true">{{ metric.tone === 'danger' ? '↑' : metric.tone === 'signal' ? '✓' : metric.tone === 'accent' ? '◷' : '⌁' }}</span></div>
              <div class="workspace-metric-card__value"><strong>{{ metric.value }}</strong><span>{{ metric.unit }}</span></div>
              <p><b>{{ metric.trend }}</b><span>{{ metric.note }}</span></p>
            </button>
          </section>
          <!-- 指标卡片模块结束。 -->

          <!-- 图表与待办模块开始：保留明确的文字结论，后续再接真实图表和表格。 -->
          <div class="workspace-content-grid">
            <section class="workspace-panel workspace-risk-panel">
              <div class="workspace-panel__heading"><div><p class="workspace-panel__eyebrow">风险分布</p><h2>本批客户风险概览</h2></div><button type="button" class="workspace-more-button" @click="selectPage('predictions')">查看预测 <span aria-hidden="true">↗</span></button></div>
              <div class="workspace-risk-state-tools" aria-label="风险图表状态演示"><span>联动状态</span><button type="button" :class="{ 'is-active': riskPanelState === 'ready' }" @click="setRiskPanelState('ready')">正常</button><button type="button" :class="{ 'is-active': riskPanelState === 'empty' }" @click="setRiskPanelState('empty')">空数据</button><button type="button" :class="{ 'is-active': riskPanelState === 'error' }" @click="setRiskPanelState('error')">加载失败</button></div>
              <div v-if="riskPanelState === 'loading'" class="workspace-risk-state workspace-risk-state--loading" role="status"><span class="workspace-inline-spinner" aria-hidden="true" />正在更新风险分布，并保留当前筛选范围…</div>
              <div v-else-if="riskPanelState === 'empty'" class="workspace-risk-state" role="status"><span aria-hidden="true">◌</span><b>当前范围暂无风险统计</b><small>可以切换团队、批次或恢复正常演示状态后继续查看。</small><button type="button" class="workspace-more-button" @click="setRiskPanelState('ready')">恢复风险概览</button></div>
              <div v-else-if="riskPanelState === 'error'" class="workspace-risk-state workspace-risk-state--error" role="alert"><span aria-hidden="true">!</span><b>风险分布暂时加载失败</b><small>保留上次更新时间，当前没有覆盖新的统计结果。</small><button type="button" class="workspace-more-button" @click="setRiskPanelState('ready')">重新加载</button></div>
              <template v-else>
                <div class="workspace-risk-chart" aria-label="低中高风险人数分布演示">
                  <!-- 环形图每一段都能点击和聚焦，图例同时提供文字替代阅读。 -->
                  <svg class="workspace-donut" viewBox="0 0 120 120" role="img" aria-labelledby="risk-chart-title">
                    <title id="risk-chart-title">本批客户风险分布</title>
                    <circle class="workspace-donut__track" cx="60" cy="60" r="44" pathLength="100" />
                    <circle v-for="row in riskRows" :key="`arc-${row.key}`" class="workspace-donut__arc" :class="[`is-${row.tone}`, { 'is-selected': selectedRiskFilter === row.key }]" cx="60" cy="60" r="44" pathLength="100" :stroke-dasharray="`${row.percent} ${100 - row.percent}`" :transform="`rotate(${row.rotate} 60 60)`" tabindex="0" role="button" :aria-label="`${row.label} ${row.count} 人，占 ${row.ratio}`" @click="selectRiskFilter(row)" @keydown.enter.prevent="selectRiskFilter(row)" @keydown.space.prevent="selectRiskFilter(row)" />
                    <text x="60" y="57" text-anchor="middle">{{ privacyMode ? '•••' : '94' }}</text><text x="60" y="72" text-anchor="middle">预测人数</text>
                  </svg>
                  <div class="workspace-risk-legend"><button v-for="row in riskRows" :key="row.label" type="button" :class="{ 'is-selected': selectedRiskFilter === row.key }" @click="selectRiskFilter(row)"><i :class="`is-${row.tone}`" /><span><b>{{ row.label }}</b><small>{{ row.count }} 人 · {{ row.ratio }}</small></span><span class="workspace-risk-legend__bar"><i :class="`is-${row.tone}`" :style="{ width: row.width }" /></span></button></div>
                </div>
                  <div v-if="selectedRiskRow" class="workspace-risk-selection" aria-live="polite"><span><b>当前筛选</b>{{ selectedRiskRow.label }} · {{ privacyMode ? '数量已遮挡' : `${selectedRiskRow.rawCount} 人` }}</span><div><button type="button" @click="riskDetailOpen = true">查看风险详情</button><button type="button" @click="openRiskList">查看客户名单</button><button type="button" aria-label="清除风险筛选" @click="clearRiskFilter">×</button></div></div>
              </template>
              <div class="workspace-panel__foot"><span><i class="workspace-status-dot is-live" />模型 V3 · 12 月第 3 批</span><span>更新时间 14:32</span></div>
            </section>

            <section class="workspace-panel workspace-todo-panel">
              <div class="workspace-panel__heading"><div><p class="workspace-panel__eyebrow">今天要做</p><h2>优先处理这些动作</h2></div><button type="button" class="workspace-more-button" @click="selectPage('tasks')">查看待办 <span aria-hidden="true">↗</span></button></div>
              <div class="workspace-todo-list"><button type="button" class="workspace-todo-item is-urgent" @click="selectPage('tasks')"><span class="workspace-todo-item__status">6</span><span><b>高风险客户待回访</b><small>有 6 位客户已超过计划时间</small></span><span class="workspace-todo-item__arrow">→</span></button><button type="button" class="workspace-todo-item" @click="selectPage('assignment')"><span class="workspace-todo-item__status is-blue">9</span><span><b>待确认团队分派</b><small>9 位客户还没有负责人</small></span><span class="workspace-todo-item__arrow">→</span></button><button type="button" class="workspace-todo-item" @click="selectPage('imports')"><span class="workspace-todo-item__status is-muted">2</span><span><b>导入记录需要检查</b><small>有 2 行数据格式需要修正</small></span><span class="workspace-todo-item__arrow">→</span></button></div>
              <div class="workspace-todo-progress"><span>今日完成度</span><b>68%</b><div><i style="width: 68%" /></div></div>
            </section>
          </div>
          <!-- 图表与待办模块结束。 -->

          <section class="workspace-panel workspace-activity-panel"><div class="workspace-panel__heading"><div><p class="workspace-panel__eyebrow">最近动态</p><h2>团队正在发生什么</h2></div><button type="button" class="workspace-more-button" @click="notify('活动记录预览', '完整审计记录将在后续批次接入。', 'info')">查看记录 <span aria-hidden="true">↗</span></button></div><div class="workspace-activity-list"><div><span class="workspace-activity-icon is-green">✓</span><span><b>林晓雨完成了 4 次客户回访</b><small>高风险 · 今天 14:28</small></span><em>已完成</em></div><div><span class="workspace-activity-icon is-blue">⇄</span><span><b>主管将 12 位客户分派给团队</b><small>12 月第 3 批 · 今天 14:16</small></span><em>已记录</em></div><div><span class="workspace-activity-icon is-orange">△</span><span><b>模型 V3 已通过审核，等待发布</b><small>分析师 · 今天 13:42</small></span><em>待处理</em></div></div></section>
        </template>

        <section v-else class="workspace-empty-page"><div class="workspace-empty-page__icon">{{ activePageItem?.icon || '◌' }}</div><p class="workspace-eyebrow">{{ activePageMeta.eyebrow }}</p><h2>{{ activePageMeta.title }}的布局预览</h2><p>{{ activePageMeta.subtitle }}</p><div class="workspace-empty-page__steps"><span><b>01</b> 保留当前团队和角色</span><span><b>02</b> 后续批次接入真实数据</span><span><b>03</b> 继续沿用本批导航反馈</span></div><button type="button" class="workspace-button workspace-button--primary" @click="selectPage('today')">回到今日工作 <span aria-hidden="true">↗</span></button></section>

        <!-- 桌面固定操作条开始：提供刷新、隐私和帮助的快捷入口，手机端由底部导航承担同样职责。 -->
        <div class="workspace-action-bar"><span><i class="workspace-status-dot is-live" />系统运行正常 · 演示环境</span><div><button type="button" @click="togglePrivacy">{{ privacyMode ? '显示指标' : '隐私遮挡' }}</button><button type="button" @click="notify('快捷键提示', 'Ctrl + K 搜索，Esc 关闭浮层，? 查看帮助。', 'info')">快捷键 <kbd>?</kbd></button><button type="button" @click="notify('帮助中心预览', '帮助中心将在后续批次接入。', 'info')">帮助</button></div></div>
      </main>
      <!-- 工作台主内容结束。 -->
    </div>

    <!-- 手机底部导航开始：只保留最常用的四个入口，避免小屏出现横向菜单。 -->
    <nav class="workspace-mobile-nav" aria-label="手机主导航">
      <button v-for="item in [{ id: 'today', label: '工作台', icon: '⌂' }, { id: 'predictions', label: '预测', icon: '⌁' }, { id: 'tasks', label: '待办', icon: '✓' }, { id: 'team', label: '团队', icon: '◎' }]" :key="item.id" type="button" :class="{ 'is-active': activePage === item.id }" @click="selectPage(item.id)"><span>{{ item.icon }}</span><b>{{ item.label }}</b><i v-if="item.id === 'tasks'">2</i></button>
    </nav>
    <!-- 手机底部导航结束。 -->

    <!-- 全局搜索浮层开始：桌面使用 Ctrl+K，手机也保留可点按入口。 -->
    <div v-if="searchOpen" class="workspace-overlay workspace-search-overlay" role="dialog" aria-modal="true" aria-labelledby="workspace-search-title" @click.self="searchOpen = false">
      <section class="workspace-search-panel"><div class="workspace-search-panel__head"><div><p class="workspace-eyebrow">全局搜索</p><h2 id="workspace-search-title">查找页面、任务或客户</h2></div><button type="button" class="workspace-icon-button" aria-label="关闭搜索" @click="searchOpen = false">×</button></div><div class="workspace-search-input"><span aria-hidden="true">⌕</span><input ref="workspaceSearch" v-model="searchText" type="search" placeholder="输入页面名称、客户编号或任务…" /><kbd>Esc</kbd></div><div class="workspace-search-results"><p v-if="!searchResults.length" class="workspace-search-empty">没有匹配结果，换一个关键词试试。</p><button v-for="result in searchResults" :key="`${result.type}-${result.title}`" type="button" @click="chooseSearchResult(result)"><span class="workspace-search-result__type">{{ result.type }}</span><span><b>{{ result.title }}</b><small>{{ result.detail }}</small></span><span aria-hidden="true">↗</span></button></div><p class="workspace-search-hint">方向键选择 · Enter 打开 · Esc 关闭</p></section>
    </div>
    <!-- 全局搜索浮层结束。 -->

    <!-- 单个确认弹窗开始：B02 只演示高影响操作的确认层级，不提交真实分派。 -->
    <div v-if="confirmOpen" class="workspace-overlay" role="dialog" aria-modal="true" aria-labelledby="workspace-confirm-title" @click.self="confirmOpen = false">
      <section class="workspace-confirm-panel"><div class="workspace-confirm-panel__icon">!</div><div><p class="workspace-eyebrow">确认操作</p><h2 id="workspace-confirm-title">创建一次跟进任务？</h2><p>当前会按“高风险 + 今天待回访”创建预览任务，预计涉及 <b>6 位客户</b>。正式系统会在提交前重新核对权限和当前人数。</p></div><div class="workspace-confirm-panel__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="confirmOpen = false">先看看</button><button type="button" class="workspace-button workspace-button--primary" @click="handleConfirm">确认创建</button></div></section>
    </div>
    <!-- 单个确认弹窗结束。 -->

    <!-- 风险详情面板开始：点击图例后解释风险范围和下一步动作，避免只给一个数字。 -->
    <div v-if="riskDetailOpen && selectedRiskRow" class="workspace-overlay" role="dialog" aria-modal="true" aria-labelledby="risk-detail-title" @click.self="riskDetailOpen = false">
      <section class="workspace-risk-detail-panel">
        <div class="workspace-risk-detail-panel__heading"><div><p class="workspace-eyebrow">风险详情</p><h2 id="risk-detail-title">{{ selectedRiskRow.label }}客户</h2><small>模型 V3 · 12 月第 3 批 · 当前为演示数据</small></div><button type="button" class="workspace-icon-button" aria-label="关闭风险详情" @click="riskDetailOpen = false">×</button></div>
        <div class="workspace-risk-detail-panel__summary"><strong>{{ privacyMode ? '•••' : selectedRiskRow.rawCount }}</strong><span>人</span><b>{{ selectedRiskRow.ratio }}</b><small>占本批预测客户</small></div>
        <p class="workspace-risk-detail-panel__description">{{ selectedRiskRow.description }}</p>
        <ul class="workspace-risk-detail-panel__steps"><li><b>01</b><span>{{ selectedRiskRow.key === 'high' ? '优先查看已经超过计划时间的客户' : '结合套餐、合约和近期行为继续判断' }}</span></li><li><b>02</b><span>打开客户名单后可以继续筛选、查看详情和记录动作</span></li><li><b>03</b><span>正式版本会保留模型版本、口径和操作审计记录</span></li></ul>
        <div class="workspace-risk-detail-panel__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="riskDetailOpen = false">继续查看图表</button><button type="button" class="workspace-button workspace-button--primary" @click="riskDetailOpen = false; openRiskList()">查看客户名单 <span aria-hidden="true">↗</span></button></div>
      </section>
    </div>
    <!-- 风险详情面板结束。 -->
  </section>
  <!-- 工作台外壳结束。 -->
</template>
