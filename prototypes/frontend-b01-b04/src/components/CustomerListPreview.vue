<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'

// ===== 列表演示数据开始 =====
// B03 只使用固定的内存样例。每一行都带有稳定编号，方便负责人重复操作和检查分页结果。
const props = defineProps({
  role: {
    type: String,
    default: '主管',
  },
  // 从风险图表进入列表时，把图表当前的筛选条件带进来。
  initialRiskFilter: {
    type: String,
    default: 'all',
  },
})

const emit = defineEmits(['toast', 'back-to-dashboard'])

const riskDefinitions = {
  high: { label: '高风险', tone: 'danger' },
  medium: { label: '中风险', tone: 'warning' },
  low: { label: '低风险', tone: 'safe' },
}

const statusDefinitions = {
  pending: { label: '待回访', tone: 'warning' },
  assigned: { label: '已分派', tone: 'blue' },
  completed: { label: '已完成', tone: 'success' },
  blocked: { label: '暂缓联系', tone: 'muted' },
}

const demoNames = ['林晓雨', '周远航', '陈思敏', '赵子昂', '王婉宁', '刘嘉豪', '黄静怡', '孙晨曦']
const demoOwners = ['待分派', '林晓雨', '周远航', '陈思敏', '赵子昂']

// 生成 94 条固定样例，模拟客户跟进列表的字段组成和数据量。
const demoRows = Array.from({ length: 94 }, (_, index) => {
  const serial = String(index + 1).padStart(4, '0')
  // 固定的风险比例与工作台图表保持一致，方便从图表进入列表后核对数量。
  const riskKey = index < 21 ? 'high' : index < 52 ? 'medium' : 'low'
  const statusKey = index % 13 === 0 ? 'blocked' : index % 5 === 0 ? 'completed' : index % 2 === 0 ? 'pending' : 'assigned'
  const owner = statusKey === 'pending' ? (index % 4 === 0 ? '待分派' : demoOwners[(index + 1) % demoOwners.length]) : demoOwners[index % demoOwners.length]
  return {
    id: `C-202612-${serial}`,
    name: `客户 ${serial}`,
    phone: `138****${String((186 + index) % 10000).padStart(4, '0')}`,
    riskKey,
    riskScore: riskKey === 'high' ? 78 + (index % 19) : riskKey === 'medium' ? 55 + (index % 22) : 28 + (index % 25),
    plan: index % 4 === 0 ? '月付' : index % 4 === 1 ? '年付' : index % 4 === 2 ? '双卡' : '家庭套餐',
    owner,
    statusKey,
    updatedAt: Date.now() - index * 47 * 60 * 1000,
    contact: demoNames[index % demoNames.length],
  }
})
// ===== 列表演示数据结束 =====

// ===== 列表状态开始 =====
const searchQuery = ref('')
const riskFilter = ref('all')
const statusFilter = ref('all')
const sortKey = ref('riskScore')
const sortDirection = ref('desc')
const pageSize = ref(10)
const currentPage = ref(1)
const mobileVisibleCount = ref(6)
const isLoading = ref(false)
const mobileFilterOpen = ref(false)
const draftRiskFilter = ref('all')
const draftStatusFilter = ref('all')
const columnMenuOpen = ref(false)
const batchConfirmOpen = ref(false)
const customerDetailOpen = ref(false)
const selectedCustomer = ref(null)
const selectedIds = ref(new Set())
const visibleColumns = ref(new Set(['id', 'risk', 'plan', 'owner', 'status', 'updated']))
let loadingTimer

const columnDefinitions = [
  { key: 'id', label: '客户编号', required: true },
  { key: 'risk', label: '风险等级', required: false },
  { key: 'plan', label: '套餐类型', required: false },
  { key: 'owner', label: '负责人', required: false },
  { key: 'status', label: '跟进状态', required: false },
  { key: 'updated', label: '最近更新', required: false },
]

const notify = (title, message, type = 'info') => emit('toast', { title, message, type })
const canAssign = computed(() => props.role === '主管')

const filteredRows = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const rows = demoRows.filter((row) => {
    const matchesQuery = !query || `${row.id}${row.name}${row.phone}${row.plan}${row.owner}${row.contact}`.toLowerCase().includes(query)
    const matchesRisk = riskFilter.value === 'all' || row.riskKey === riskFilter.value
    const matchesStatus = statusFilter.value === 'all' || row.statusKey === statusFilter.value
    return matchesQuery && matchesRisk && matchesStatus
  })

  return [...rows].sort((first, second) => {
    const firstValue = sortKey.value === 'updated' ? first.updatedAt : first[sortKey.value]
    const secondValue = sortKey.value === 'updated' ? second.updatedAt : second[sortKey.value]
    const result = typeof firstValue === 'number'
      ? firstValue - secondValue
      : String(firstValue).localeCompare(String(secondValue), 'zh-CN')
    return sortDirection.value === 'asc' ? result : -result
  })
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredRows.value.length / pageSize.value)))
const pageRows = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredRows.value.slice(start, start + pageSize.value)
})
const mobileRows = computed(() => filteredRows.value.slice(0, mobileVisibleCount.value))
const pageStart = computed(() => filteredRows.value.length ? (currentPage.value - 1) * pageSize.value + 1 : 0)
const pageEnd = computed(() => Math.min(currentPage.value * pageSize.value, filteredRows.value.length))
// 页码超过 7 页时保留首尾和当前页附近页码，避免用户看不到后面的页。
const pageNumbers = computed(() => {
  const total = totalPages.value
  const current = currentPage.value
  if (total <= 7) return Array.from({ length: total }, (_, index) => index + 1)
  const pages = new Set([1, total, current, current - 1, current + 1, current - 2, current + 2])
  return [...pages].filter((page) => page >= 1 && page <= total).sort((a, b) => a - b)
})
const pageNumberItems = computed(() => {
  const pages = pageNumbers.value
  const items = []
  pages.forEach((page, index) => {
    if (index > 0 && page - pages[index - 1] > 1) items.push({ key: `ellipsis-${page}`, label: '…', disabled: true })
    items.push({ key: `page-${page}`, label: page, disabled: false })
  })
  return items
})
const selectedRows = computed(() => demoRows.filter((row) => selectedIds.value.has(row.id)))
const isAllPageSelected = computed(() => pageRows.value.length > 0 && pageRows.value.every((row) => selectedIds.value.has(row.id)))
const isPartiallyPageSelected = computed(() => pageRows.value.some((row) => selectedIds.value.has(row.id)) && !isAllPageSelected.value)
const isFilteredSelection = computed(() => selectedRows.value.length > 0 && selectedRows.value.length !== filteredRows.value.length)
const mobileFilterCount = computed(() => [draftRiskFilter.value !== 'all', draftStatusFilter.value !== 'all'].filter(Boolean).length)
const mobileDraftResultCount = computed(() => demoRows.filter((row) => (draftRiskFilter.value === 'all' || row.riskKey === draftRiskFilter.value) && (draftStatusFilter.value === 'all' || row.statusKey === draftStatusFilter.value)).length)

const riskText = (key) => riskDefinitions[key]?.label || key
const riskTone = (key) => riskDefinitions[key]?.tone || 'muted'
const statusText = (key) => statusDefinitions[key]?.label || key
const statusTone = (key) => statusDefinitions[key]?.tone || 'muted'
const isColumnVisible = (key) => visibleColumns.value.has(key)
const formatUpdated = (timestamp) => {
  const minutes = Math.max(0, Math.floor((Date.now() - timestamp) / 60000))
  if (minutes < 60) return `今天 ${String(9 + (minutes % 9)).padStart(2, '0')}:${String((minutes * 7) % 60).padStart(2, '0')}`
  return `昨天 ${String(9 + (minutes % 9)).padStart(2, '0')}:${String((minutes * 7) % 60).padStart(2, '0')}`
}

// 搜索、筛选、排序或每页条数变化时回到第一页，并清理当前页勾选，避免旧范围被误操作。
watch([searchQuery, riskFilter, statusFilter, sortKey, sortDirection, pageSize], () => {
  currentPage.value = 1
  mobileVisibleCount.value = 6
  selectedIds.value = new Set()
})

watch(() => props.initialRiskFilter, (value) => {
  riskFilter.value = value || 'all'
  draftRiskFilter.value = riskFilter.value
}, { immediate: true })

watch(mobileFilterOpen, (opened) => {
  if (opened) {
    draftRiskFilter.value = riskFilter.value
    draftStatusFilter.value = statusFilter.value
  }
})

watch(totalPages, (value) => {
  if (currentPage.value > value) currentPage.value = value
})

const changeSort = (key) => {
  if (sortKey.value === key) sortDirection.value = sortDirection.value === 'asc' ? 'desc' : 'asc'
  else {
    sortKey.value = key
    sortDirection.value = key === 'riskScore' ? 'desc' : 'asc'
  }
}

const setPage = (page) => {
  currentPage.value = Math.min(Math.max(page, 1), totalPages.value)
  notify('已切换分页', `当前显示第 ${currentPage.value} 页，共 ${totalPages.value} 页。`, 'info')
}

const setSelected = (id, checked) => {
  const next = new Set(selectedIds.value)
  if (checked) next.add(id)
  else next.delete(id)
  selectedIds.value = next
}

const togglePageSelection = (checked) => {
  const next = new Set(selectedIds.value)
  pageRows.value.forEach((row) => checked ? next.add(row.id) : next.delete(row.id))
  selectedIds.value = next
}

const clearSelection = () => {
  selectedIds.value = new Set()
  notify('已清除选择', '当前筛选范围仍然保留。', 'info')
}

const openBatchConfirm = () => {
  if (!selectedRows.value.length) {
    notify('请先选择客户', '选择至少一条记录后，才能进行批量操作。', 'info')
    return
  }
  if (!canAssign.value) {
    notify('当前角色不可分派', '分析师和专员可以查看、筛选和处理个人待办，团队分派需要主管权限。', 'error')
    return
  }
  batchConfirmOpen.value = true
}

const confirmBatchAction = () => {
  batchConfirmOpen.value = false
  notify('已创建批量操作预览', `本次预览包含 ${selectedRows.value.length} 位客户，正式提交前还会再次检查权限和状态。`, 'success')
  selectedIds.value = new Set()
}

const loadMore = () => {
  if (mobileVisibleCount.value >= filteredRows.value.length) return
  mobileVisibleCount.value = Math.min(mobileVisibleCount.value + 6, filteredRows.value.length)
  notify('已加载更多', `当前已显示 ${mobileVisibleCount.value} 条移动端卡片。`, 'info')
}

const refreshList = () => {
  if (isLoading.value) return
  isLoading.value = true
  notify('正在刷新列表', '保留当前筛选条件，重新整理演示数据。', 'info')
  window.clearTimeout(loadingTimer)
  loadingTimer = window.setTimeout(() => {
    isLoading.value = false
    notify('列表已更新', `当前筛选到 ${filteredRows.value.length} 条记录。`, 'success')
  }, 620)
}

const resetFilters = () => {
  searchQuery.value = ''
  riskFilter.value = 'all'
  statusFilter.value = 'all'
  sortKey.value = 'riskScore'
  sortDirection.value = 'desc'
  draftRiskFilter.value = 'all'
  draftStatusFilter.value = 'all'
  notify('筛选条件已重置', '已恢复全部 94 条演示记录。', 'info')
}

const applyMobileFilters = () => {
  riskFilter.value = draftRiskFilter.value
  statusFilter.value = draftStatusFilter.value
  mobileFilterOpen.value = false
  notify('筛选已应用', `当前显示 ${filteredRows.value.length} 条记录。`, 'info')
}

const openCustomerDetail = (row) => {
  selectedCustomer.value = row
  customerDetailOpen.value = true
}

const toggleColumn = (key) => {
  const definition = columnDefinitions.find((column) => column.key === key)
  if (definition?.required) return
  const next = new Set(visibleColumns.value)
  next.has(key) ? next.delete(key) : next.add(key)
  visibleColumns.value = next
}

onBeforeUnmount(() => window.clearTimeout(loadingTimer))
// ===== 列表状态结束 =====
</script>

<template>
  <!-- B03 列表页面开始：统一承载搜索、筛选、表格、移动卡片和分页反馈。 -->
  <section class="customer-list-preview" aria-labelledby="customer-list-title">
    <!-- 列表标题区开始：明确当前数据范围、演示状态和主要操作。 -->
    <div class="list-page-heading">
      <div>
        <p class="workspace-eyebrow">客户跟进 / 我的待办</p>
        <h1 id="customer-list-title">客户跟进列表</h1>
        <p>按风险、负责人和跟进状态，快速找到今天需要行动的客户。</p>
      </div>
      <div class="list-page-heading__actions">
        <button type="button" class="workspace-button workspace-button--ghost" @click="emit('back-to-dashboard')"><span aria-hidden="true">←</span>返回工作台</button>
        <button type="button" class="workspace-button workspace-button--ghost" :disabled="isLoading" @click="refreshList"><span :class="{ 'is-spinning': isLoading }" aria-hidden="true">↻</span>刷新列表</button>
        <button type="button" class="workspace-button workspace-button--primary" @click="openBatchConfirm"><span aria-hidden="true">⇄</span>批量分派<span v-if="selectedRows.length">（{{ selectedRows.length }}）</span></button>
      </div>
    </div>
    <!-- 列表标题区结束。 -->

    <!-- 搜索与筛选工具栏开始：桌面直接展开，手机把筛选项收进底部面板。 -->
    <div class="list-toolbar" aria-label="列表筛选工具">
      <label class="list-search-box">
        <span aria-hidden="true">⌕</span>
        <input v-model="searchQuery" type="search" placeholder="搜索客户编号、手机号、套餐或负责人" aria-label="搜索客户列表" />
        <button v-if="searchQuery" type="button" aria-label="清空搜索" @click="searchQuery = ''">×</button>
      </label>
      <div class="list-filter-group">
        <label>风险<select v-model="riskFilter" aria-label="按风险筛选"><option value="all">全部风险</option><option value="high">高风险</option><option value="medium">中风险</option><option value="low">低风险</option></select></label>
        <label>状态<select v-model="statusFilter" aria-label="按状态筛选"><option value="all">全部状态</option><option value="pending">待回访</option><option value="assigned">已分派</option><option value="completed">已完成</option><option value="blocked">暂缓联系</option></select></label>
      </div>
      <button type="button" class="list-filter-trigger" @click="mobileFilterOpen = true"><span aria-hidden="true">☷</span>筛选<span v-if="riskFilter !== 'all' || statusFilter !== 'all'">·</span></button>
      <div class="list-column-control">
        <button type="button" class="list-tool-button" :aria-expanded="columnMenuOpen" @click="columnMenuOpen = !columnMenuOpen"><span aria-hidden="true">▤</span>列设置</button>
        <div v-if="columnMenuOpen" class="list-column-menu">
          <p>显示列</p>
          <label v-for="column in columnDefinitions" :key="column.key"><input type="checkbox" :checked="isColumnVisible(column.key)" :disabled="column.required" @change="toggleColumn(column.key)" /><span>{{ column.label }}</span></label>
        </div>
      </div>
      <button type="button" class="list-tool-button list-reset-button" @click="resetFilters">重置</button>
    </div>
    <!-- 搜索与筛选工具栏结束。 -->

    <!-- 筛选摘要开始：让用户知道结果数量、当前分页和已选范围。 -->
    <div class="list-summary" aria-live="polite">
      <span>共 <b>{{ filteredRows.length }}</b> 条记录</span>
      <span v-if="filteredRows.length">当前显示 {{ pageStart }}–{{ pageEnd }}</span>
      <span v-if="selectedRows.length" class="list-summary__selected">已选 {{ selectedRows.length }} 条 <button type="button" @click="clearSelection">清除选择</button></span>
      <span v-if="isFilteredSelection" class="list-summary__hint">筛选范围变化后会自动清除旧选择</span>
    </div>
    <!-- 筛选摘要结束。 -->

    <!-- 列表主体开始：刷新时显示骨架屏，完成后显示桌面表格和手机卡片两套阅读方式。 -->
    <div v-if="isLoading" class="list-skeleton" aria-label="列表加载中" aria-live="polite"><span v-for="line in 6" :key="line" /></div>
    <template v-else>
      <div v-if="filteredRows.length" class="list-table-wrap">
        <table class="customer-table">
          <caption class="sr-only">客户跟进演示列表</caption>
          <thead>
            <tr>
              <th class="list-check-column"><input type="checkbox" :checked="isAllPageSelected" :indeterminate="isPartiallyPageSelected" :aria-label="isAllPageSelected ? '取消选择当前页' : '选择当前页'" @change="togglePageSelection($event.target.checked)" /></th>
              <th v-if="isColumnVisible('id')"><button type="button" class="list-sort-button" @click="changeSort('id')">客户编号 <span>{{ sortKey === 'id' ? (sortDirection === 'asc' ? '↑' : '↓') : '↕' }}</span></button></th>
              <th v-if="isColumnVisible('risk')"><button type="button" class="list-sort-button" @click="changeSort('riskScore')">风险等级 <span>{{ sortKey === 'riskScore' ? (sortDirection === 'asc' ? '↑' : '↓') : '↕' }}</span></button></th>
              <th v-if="isColumnVisible('plan')">套餐类型</th>
              <th v-if="isColumnVisible('owner')">负责人</th>
              <th v-if="isColumnVisible('status')">跟进状态</th>
              <th v-if="isColumnVisible('updated')"><button type="button" class="list-sort-button" @click="changeSort('updated')">最近更新 <span>{{ sortKey === 'updated' ? (sortDirection === 'asc' ? '↑' : '↓') : '↕' }}</span></button></th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in pageRows" :key="row.id" :class="{ 'is-selected': selectedIds.has(row.id) }">
              <td class="list-check-column"><input type="checkbox" :checked="selectedIds.has(row.id)" :aria-label="`选择 ${row.id}`" @change="setSelected(row.id, $event.target.checked)" /></td>
              <td v-if="isColumnVisible('id')"><b class="customer-id">{{ row.id }}</b><small>{{ row.phone }}</small></td>
              <td v-if="isColumnVisible('risk')"><span class="list-status-pill" :class="`is-${riskTone(row.riskKey)}`"><i />{{ riskText(row.riskKey) }} · {{ row.riskScore }}</span></td>
              <td v-if="isColumnVisible('plan')">{{ row.plan }}</td>
              <td v-if="isColumnVisible('owner')">{{ row.owner }}</td>
              <td v-if="isColumnVisible('status')"><span class="list-status-pill" :class="`is-${statusTone(row.statusKey)}`">{{ statusText(row.statusKey) }}</span></td>
              <td v-if="isColumnVisible('updated')"><span class="list-muted-text">{{ formatUpdated(row.updatedAt) }}</span></td>
              <td><button type="button" class="list-row-action" @click="openCustomerDetail(row)">查看</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="list-empty-state"><span aria-hidden="true">⌕</span><h2>没有匹配的客户</h2><p>可以换一个关键词，或清除筛选条件后再试。</p><button type="button" class="workspace-button workspace-button--ghost" @click="resetFilters">清除筛选</button></div>

      <div v-if="filteredRows.length" class="mobile-card-list">
        <article v-for="row in mobileRows" :key="row.id" class="customer-mobile-card" :class="{ 'is-selected': selectedIds.has(row.id) }">
          <div class="customer-mobile-card__head"><label><input type="checkbox" :checked="selectedIds.has(row.id)" :aria-label="`选择 ${row.id}`" @change="setSelected(row.id, $event.target.checked)" /><b>{{ row.id }}</b></label><span class="list-status-pill" :class="`is-${riskTone(row.riskKey)}`"><i />{{ riskText(row.riskKey) }}</span></div>
          <div class="customer-mobile-card__main"><strong>{{ row.name }}</strong><span>{{ row.phone }} · {{ row.plan }}</span></div>
          <div class="customer-mobile-card__meta"><span>负责人 <b>{{ row.owner }}</b></span><span>状态 <b>{{ statusText(row.statusKey) }}</b></span><span>分数 <b>{{ row.riskScore }}</b></span></div>
          <button type="button" class="customer-mobile-card__detail" @click="openCustomerDetail(row)">查看详情 <span aria-hidden="true">→</span></button>
        </article>
        <button v-if="mobileVisibleCount < filteredRows.length" type="button" class="list-load-more" @click="loadMore">加载更多 <span>已显示 {{ mobileRows.length }}/{{ filteredRows.length }}</span></button>
      </div>
    </template>
    <!-- 列表主体结束。 -->

    <!-- 分页器开始：桌面显示页码，手机使用加载更多，避免两套分页状态互相冲突。 -->
    <div v-if="filteredRows.length" class="list-pagination">
      <label>每页<select v-model.number="pageSize" aria-label="每页显示条数"><option :value="10">10 条</option><option :value="20">20 条</option><option :value="50">50 条</option></select></label>
      <div class="list-pagination__buttons"><button type="button" aria-label="上一页" :disabled="currentPage === 1" @click="setPage(currentPage - 1)">‹</button><template v-for="item in pageNumberItems" :key="item.key"><span v-if="item.disabled" class="list-pagination__ellipsis">{{ item.label }}</span><button v-else type="button" :class="{ 'is-active': currentPage === item.label }" @click="setPage(item.label)">{{ item.label }}</button></template><button type="button" aria-label="下一页" :disabled="currentPage === totalPages" @click="setPage(currentPage + 1)">›</button></div>
      <span class="list-pagination__total">第 {{ currentPage }}/{{ totalPages }} 页</span>
      <span class="list-mobile-count">移动端已显示 {{ mobileRows.length }}/{{ filteredRows.length }} 条</span>
    </div>
    <!-- 分页器结束。 -->

    <!-- 手机筛选底部面板开始：避免小屏被多个下拉框挤占，应用前保留用户选择。 -->
    <div v-if="mobileFilterOpen" class="list-filter-overlay" role="dialog" aria-modal="true" aria-labelledby="list-filter-title" @click.self="mobileFilterOpen = false">
      <section class="list-filter-sheet"><div class="list-filter-sheet__handle" aria-hidden="true" /><div class="list-filter-sheet__heading"><div><p class="workspace-eyebrow">筛选客户</p><h2 id="list-filter-title">缩小当前结果范围</h2><small v-if="mobileFilterCount">已选择 {{ mobileFilterCount }} 个条件，点击查看结果后才会应用</small></div><button type="button" aria-label="关闭筛选" @click="mobileFilterOpen = false">×</button></div><label>风险等级<select v-model="draftRiskFilter"><option value="all">全部风险</option><option value="high">高风险</option><option value="medium">中风险</option><option value="low">低风险</option></select></label><label>跟进状态<select v-model="draftStatusFilter"><option value="all">全部状态</option><option value="pending">待回访</option><option value="assigned">已分派</option><option value="completed">已完成</option><option value="blocked">暂缓联系</option></select></label><div class="list-filter-sheet__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="draftRiskFilter = 'all'; draftStatusFilter = 'all'">清除选择</button><button type="button" class="workspace-button workspace-button--primary" @click="applyMobileFilters">查看 {{ mobileDraftResultCount }} 条结果</button></div></section>
    </div>
    <!-- 手机筛选底部面板结束。 -->

    <!-- 批量确认弹窗开始：先列出条数，再允许进入预览操作，避免误触大范围动作。 -->
    <div v-if="batchConfirmOpen" class="list-filter-overlay" role="dialog" aria-modal="true" aria-labelledby="batch-confirm-title" @click.self="batchConfirmOpen = false">
      <section class="list-batch-confirm"><div class="list-batch-confirm__icon">!</div><div><p class="workspace-eyebrow">批量操作确认</p><h2 id="batch-confirm-title">创建分派预览？</h2><p>当前已选择 <b>{{ selectedRows.length }} 位客户</b>。系统会先检查风险范围、负责人容量和已有活跃任务，正式提交前还会再次确认。</p></div><div class="list-batch-confirm__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="batchConfirmOpen = false">返回列表</button><button type="button" class="workspace-button workspace-button--primary" @click="confirmBatchAction">确认预览</button></div></section>
    </div>
    <!-- 批量确认弹窗结束。 -->

    <!-- 客户详情面板开始：B04 通过列表的查看按钮展示同一条客户记录，后续接接口时替换为真实详情。 -->
    <div v-if="customerDetailOpen && selectedCustomer" class="list-filter-overlay" role="dialog" aria-modal="true" aria-labelledby="customer-detail-title" @click.self="customerDetailOpen = false">
      <section class="customer-detail-panel">
        <div class="customer-detail-panel__heading"><div><p class="workspace-eyebrow">客户详情预览</p><h2 id="customer-detail-title">{{ selectedCustomer.name }}</h2><small>{{ selectedCustomer.id }} · 最近更新 {{ formatUpdated(selectedCustomer.updatedAt) }}</small></div><button type="button" aria-label="关闭客户详情" @click="customerDetailOpen = false">×</button></div>
        <div class="customer-detail-panel__risk"><span class="list-status-pill" :class="`is-${riskTone(selectedCustomer.riskKey)}`"><i />{{ riskText(selectedCustomer.riskKey) }}</span><strong>风险分数 {{ selectedCustomer.riskScore }}</strong><span>当前样例数据</span></div>
        <dl class="customer-detail-grid"><div><dt>手机号</dt><dd>{{ selectedCustomer.phone }}</dd></div><div><dt>套餐类型</dt><dd>{{ selectedCustomer.plan }}</dd></div><div><dt>负责人</dt><dd>{{ selectedCustomer.owner }}</dd></div><div><dt>跟进状态</dt><dd>{{ statusText(selectedCustomer.statusKey) }}</dd></div><div><dt>联系记录</dt><dd>{{ selectedCustomer.contact }}负责最近一次沟通</dd></div><div><dt>建议动作</dt><dd>{{ selectedCustomer.riskKey === 'high' ? '今天优先回访并记录结果' : '结合套餐和近期行为继续观察' }}</dd></div></dl>
        <div class="customer-detail-panel__actions"><button type="button" class="workspace-button workspace-button--ghost" @click="customerDetailOpen = false">返回列表</button><button type="button" class="workspace-button workspace-button--primary" @click="customerDetailOpen = false; notify('跟进动作预览', '正式系统将在后续批次接入联系记录和任务提交。', 'info')">创建跟进</button></div>
      </section>
    </div>
    <!-- 客户详情面板结束。 -->
  </section>
  <!-- B03 列表页面结束。 -->
</template>
