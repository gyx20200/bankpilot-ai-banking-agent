<script setup>
import { computed, ref, watch } from 'vue'
import { notifySessionExpired } from '../session-guard.js'
const props = defineProps({ token: { type: String, default: '' } })
const products = ref([]), portfolio = ref([]), orders = ref([])
const prompt = ref('比较现有模拟理财产品')
const status = ref(''), error = ref(''), report = ref(null), loading = ref(false)
const scores = ref({ lossTolerance: 1, horizon: 1, experience: 1 })
const risk = ref(null)
const editing = ref(false)
const showAllOrders = ref(false)
const visibleOrders = computed(() => showAllOrders.value ? orders.value : orders.value.slice(0, 5))
const pendingRequestId = ref('')
const base = '/api/agent/investments'

async function api(path, method = 'GET', body) {
  if (!props.token) throw new Error('请先登录模拟银行')
  const res = await fetch(base + path, {
    method,
    headers: { Authorization: `Bearer ${props.token}`, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  })
  const value = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401) {
      notifySessionExpired()
      throw new Error('登录状态已失效，请重新登录。')
    }
    throw new Error(`银行请求失败 (${res.status})；请查询原订单，不要重复提交。`)
  }
  return value
}
async function refresh() {
  if (!props.token) return
  loading.value = true; error.value = ''
  try {
    const [p, h, o] = await Promise.all([api('/products'), api('/portfolio'), api('/orders')])
    products.value = p; portfolio.value = h; orders.value = o
    try { risk.value = await api('/profile') } catch { risk.value = null }
  } catch (e) { error.value = e.message } finally { loading.value = false }
}
async function assess() {
  loading.value = true; error.value = ''
  try {
    risk.value = await api('/profile/assess', 'POST', scores.value)
    editing.value = false
  }
  catch (e) { error.value = e.message } finally { loading.value = false }
}
function startReassessment() {
  if (risk.value) scores.value = { lossTolerance: 3, horizon: 3, experience: 3 }
  editing.value = true
  status.value = ''; report.value = null
}
async function start() {
  if (loading.value) return
  loading.value = true; error.value = ''; status.value = ''; report.value = null
  // Keep a stable key in component memory if an HTTP response is lost.
  if (!pendingRequestId.value) pendingRequestId.value = crypto.randomUUID().replaceAll('-', '')
  try {
    report.value = await api('/start', 'POST', { message: prompt.value, requestId: pendingRequestId.value })
    status.value = report.value.status || ''
    if (status.value !== 'WAITING_INVESTMENT_APPROVAL') pendingRequestId.value = ''
  } catch (e) {
    error.value = `${e.message} 原申请编号已保留，请先查询订单。`
  } finally { loading.value = false }
}
async function decision(approved) {
  if (loading.value || status.value !== 'WAITING_INVESTMENT_APPROVAL') return
  loading.value = true; error.value = ''
  try {
    report.value = await api('/resume', 'POST', { threadId: report.value.threadId, approved })
    status.value = report.value.status
    pendingRequestId.value = ''
    await refresh()
  } catch (e) { error.value = e.message } finally { loading.value = false }
}
function newRequest() {
  if (status.value === 'WAITING_INVESTMENT_APPROVAL') return
  pendingRequestId.value = ''; report.value = null; status.value = ''; error.value = ''
}
watch(() => props.token, () => {
  products.value = []; portfolio.value = []; orders.value = []; risk.value = null
  report.value = null; status.value = ''; pendingRequestId.value = ''
  if (props.token) refresh()
}, { immediate: true })

const totalMarketValue = computed(() =>
  portfolio.value.reduce((sum, item) => sum + Number(item.demoMarketValue || 0), 0)
)
const totalUnits = computed(() =>
  portfolio.value.reduce((sum, item) => sum + Number(item.units || 0), 0)
)
function statusLabel(value) {
  const labels = {
    SUCCESS: '已完成', COMPLETED: '已完成', CANCELLED: '已取消',
    CANCELED: '已取消', REJECTED: '已拒绝', FAILED: '失败',
    PENDING_CONFIRM: '待本人确认', PENDING_APPROVAL: '待审批',
    WAITING_INVESTMENT_APPROVAL: '待本人确认'
  }
  return labels[value] || value || '状态未知'
}
function statusTone(value) {
  if (['SUCCESS', 'COMPLETED'].includes(value)) return 'is-success'
  if (['PENDING_CONFIRM', 'PENDING_APPROVAL', 'WAITING_INVESTMENT_APPROVAL'].includes(value)) return 'is-warning'
  if (['FAILED'].includes(value)) return 'is-danger'
  return 'is-neutral'
}
function actionLabel(value) {
  return value === 'BUY' ? '申购' : value === 'REDEEM' ? '赎回' : (value || '—')
}
</script>

<template>
  <section class="service-view investment-view" aria-label="模拟理财中心">
    <div class="service-toolbar">
      <div class="service-toolbar-copy">
        <span class="service-eyebrow">INVESTMENT OVERVIEW</span>
        <p>固定演示净值，不产生真实收益或金融产品交易；申购、赎回均须本人确认。</p>
      </div>
      <div class="service-toolbar-actions">
        <button v-if="risk && !editing" class="service-button" type="button" :disabled="loading" @click="startReassessment">重新测评</button>
        <button class="service-button" type="button" :disabled="loading || !token" @click="refresh">{{ loading ? '正在刷新…' : '刷新理财数据' }}</button>
      </div>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <div class="service-stats">
      <article class="service-stat-card">
        <span class="service-stat-label">模拟风险等级</span>
        <strong class="service-stat-value" :class="risk ? 'is-success' : 'is-warning'">{{ risk ? 'R' + risk.riskLevel : '待测评' }}</strong>
        <span class="service-stat-note">{{ risk ? '已完成模拟适当性测评' : '完成测评后查看适配产品' }}</span>
      </article>
      <article class="service-stat-card">
        <span class="service-stat-label">当前持仓份额</span>
        <strong class="service-stat-value">{{ totalUnits }}</strong>
        <span class="service-stat-note">共 {{ portfolio.length }} 项模拟持仓</span>
      </article>
      <article class="service-stat-card">
        <span class="service-stat-label">模拟持仓市值</span>
        <strong class="service-stat-value">¥{{ totalMarketValue.toFixed(2) }}</strong>
        <span class="service-stat-note">仅用于产品与流程演示</span>
      </article>
    </div>
    <section v-if="!risk || editing" class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>{{ risk ? '重新进行模拟适当性测评' : '模拟适当性测评' }}</h4>
          <p>风险等级由测评结果决定（三项取最低值）；三项都选最高（高 / 长期 / 高级）才会评为 R3。</p></div>
        <span class="service-status is-warning">{{ risk ? '重新测评' : '待完成' }}</span>
      </div>
      <div class="service-field-grid">
        <label class="service-field">亏损承受程度
          <select v-model.number="scores.lossTolerance" class="service-select"><option :value="1">低</option><option :value="2">中</option><option :value="3">高</option></select>
        </label>
        <label class="service-field">投资期限
          <select v-model.number="scores.horizon" class="service-select"><option :value="1">短期</option><option :value="2">中期</option><option :value="3">长期</option></select>
        </label>
        <label class="service-field">风险认知
          <select v-model.number="scores.experience" class="service-select"><option :value="1">初级</option><option :value="2">中级</option><option :value="3">高级</option></select>
        </label>
      </div>
      <div class="service-actions"><button class="service-button service-button-primary" :disabled="loading" type="button" @click="assess">提交模拟测评</button></div>
    </section>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>产品比较</h4><p>对比不同模拟产品的风险等级与单位净值。</p></div>
        <span class="service-section-caption">{{ products.length }} 款产品</span>
      </div>
      <div v-if="!products.length" class="service-empty">暂无产品数据，请刷新后重试。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>产品名称</th><th>风险等级</th><th>模拟单位净值</th></tr></thead>
          <tbody><tr v-for="p in products" :key="p.productId">
            <td><strong>{{ p.name }}</strong></td><td><span class="service-status" :class="p.riskLevel <= 1 ? 'is-success' : 'is-warning'">R{{ p.riskLevel }}</span></td><td>¥{{ p.nav }}</td>
          </tr></tbody>
        </table>
      </div>
    </section>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>当前持仓</h4><p>以下数据由银行服务返回，展示当前模拟账户持有情况。</p></div>
      </div>
      <div v-if="!portfolio.length" class="service-empty">暂无模拟持仓。完成本人确认的模拟申购后，持仓会显示在这里。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>产品名称</th><th>持有份额</th><th>演示市值</th></tr></thead>
          <tbody><tr v-for="x in portfolio" :key="x.productId">
            <td><strong>{{ x.productName }}</strong></td><td>{{ x.units }} 份</td><td>¥{{ x.demoMarketValue }}</td>
          </tr></tbody>
        </table>
      </div>
    </section>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>发起理财申请</h4><p>用自然语言描述申购或赎回需求。系统只创建待本人确认的模拟申请，不会自动执行。</p></div>
        <span class="service-status is-neutral">独立审批流程</span>
      </div>
      <label class="service-field">业务需求
        <textarea v-model="prompt" class="service-textarea" rows="3" placeholder="例如：申购稳健模拟理财10份" :disabled="loading || status === 'WAITING_INVESTMENT_APPROVAL'" />
      </label>
      <div class="service-actions">
        <button class="service-button service-button-primary" type="button" :disabled="loading || !token || status === 'WAITING_INVESTMENT_APPROVAL'" @click="start">{{ loading ? '正在处理…' : '分析并创建待确认申请' }}</button>
        <button class="service-button service-button-quiet" type="button" :disabled="loading || status === 'WAITING_INVESTMENT_APPROVAL'" @click="newRequest">新申请</button>
      </div>
      <div v-if="status && status !== 'WAITING_INVESTMENT_APPROVAL'" class="service-notice" role="status"><strong>{{ statusLabel(status) }}</strong><span v-if="report?.details"> · {{ report.details }}</span></div>
      <div v-if="status === 'WAITING_INVESTMENT_APPROVAL' && report?.order" class="service-approval-card">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>待本人确认的模拟订单</h4><p>银行已创建待确认订单，审批前不会改变持仓。</p></div>
          <span class="service-status is-warning">等待确认</span>
        </div>
        <strong>订单 #{{ report.order.orderId }} · {{ report.order.productName }}</strong>
        <p>{{ report.order.action === 'BUY' ? '申购' : '赎回' }} {{ report.order.units }} 份 · 模拟金额 ¥{{ report.order.amount }} · 风险等级 R{{ report.order.riskLevel }}</p>
        <p>请核对产品、份额和金额。模型不能代替本人批准。</p>
        <div class="service-actions">
          <button class="service-button service-button-primary" type="button" :disabled="loading" @click="decision(true)">本人确认模拟交易</button>
          <button class="service-button service-button-danger" type="button" :disabled="loading" @click="decision(false)">拒绝 / 取消</button>
        </div>
      </div>
      <details v-if="report?.result" class="service-details"><summary>查看银行返回的补充结果</summary><pre>{{ JSON.stringify(report.result, null, 2) }}</pre></details>
    </section>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>最近交易</h4><p>展示银行服务返回的原始订单状态。</p></div>
        <span class="service-section-caption">共 {{ orders.length }} 笔</span>
        <button v-if="orders.length > 5" class="service-button service-button-quiet" type="button" @click="showAllOrders = !showAllOrders">{{ showAllOrders ? "收起记录" : "查看全部" }}</button>
      </div>
      <div v-if="!orders.length" class="service-empty">暂无理财订单记录。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>订单编号</th><th>产品</th><th>类型</th><th>份额</th><th>金额</th><th>状态</th></tr></thead>
          <tbody><tr v-for="o in visibleOrders" :key="o.orderId">
            <td>#{{ o.orderId }}</td><td><strong>{{ o.productName }}</strong></td><td>{{ actionLabel(o.action) }}</td><td>{{ o.units }} 份</td>
            <td>{{ o.amount == null ? '—' : '¥' + o.amount }}</td><td><span class="service-status" :class="statusTone(o.status)">{{ statusLabel(o.status) }}</span></td>
          </tr></tbody>
        </table>
      </div>
    </section>
  </section>
</template>
<style scoped>
.investment-view { min-width:0; }
.investment-view .service-field-grid { margin-top:4px; }
.investment-view .service-approval-card .service-panel-heading { margin-bottom:10px; }
.investment-view .service-approval-card p { margin:7px 0; }
</style>