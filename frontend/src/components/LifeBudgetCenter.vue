<script setup>
import { ref, watch } from 'vue'
import { notifySessionExpired } from '../session-guard.js'

const props = defineProps({ token: { type: String, default: '' } })
const base = '/api/agent/life'
const message = ref('记住妈妈的生日是5月20日')
const proposal = ref(null), proposalKey = ref('')
const events = ref([]), reservations = ref([]), summary = ref(null), plan = ref(null)
const busy = ref(false), error = ref(''), notice = ref('')
const submitError = ref('')
const requestId = () => 'd16-' + crypto.randomUUID().replaceAll('-', '')

async function call(path, method = 'GET', body) {
  if (!props.token) throw new Error('请先登录')
  const response = await fetch(base + path, {
    method,
    headers: { Authorization: `Bearer ${props.token}`, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
      if (response.status === 401) {
        notifySessionExpired()
        const expired = new Error('登录状态已失效，请重新登录。')
        expired.status = 401
        throw expired
      }
      const err = new Error(
        `Java 银行接口返回 HTTP ${response.status}。请刷新原事件/预留，避免重复创建。`
      )
      err.status = response.status
      throw err
  }
  return result
}
async function refresh() {
  if (!props.token) return
  busy.value = true; error.value = ''
  try {
    const [e, r, s] = await Promise.all([call('/events'), call('/reservations'), call('/summary')])
    events.value = e; reservations.value = r; summary.value = s
  } catch (ex) { error.value = ex.message }
  finally { busy.value = false }
}
async function parse() {
  if (busy.value) return
  busy.value = true; error.value = ''; notice.value = ''
  // This only extracts a preview. It NEVER saves a birthday or budget.
  try {
    const result = await call('/preview', 'POST', { message: message.value })
    proposal.value = result.status === 'PREVIEW_ONLY' ? result.proposal : null
    proposalKey.value = proposal.value ? requestId() : ''
    notice.value = result.notice || result.details || ''
  } catch (ex) { error.value = ex.message }
  finally { busy.value = false }
}
async function confirm() {
  if (busy.value || !proposal.value || !proposalKey.value) return

  const p = proposal.value

  const detail = p.action === 'REMEMBER_BIRTHDAY'
    ? `明确同意将“${p.personLabel}的生日 ${p.month}月${p.day}日”保存为仅本人可见的长期记忆？`
    : `确认仅为“${p.personLabel}生日”计划性预留 ¥${p.amount}？银行真实余额不会被扣减或冻结。`

  if (!window.confirm(detail)) return

  busy.value = true
  error.value = ''
  submitError.value = ''

  try {
    const result = await call('/confirm', 'POST', {
      ...p,
      confirmed: true,
      requestId: proposalKey.value
    })

    proposal.value = null
    proposalKey.value = ''

    notice.value = p.action === 'REMEMBER_BIRTHDAY'
      ? `已经本人确认保存事件 #${result.eventId}（Java/MySQL）`
      : `已保存计划预留 #${result.reservationId}；未发生银行资金操作`

    await reloadAfterMutation()

  } catch (ex) {

    if (ex.status === 409) {
      let message = 'Java 已拒绝本次提交（HTTP 409），没有返回成功结果。'

      try {
        await reloadAfterMutation()

        const requested = Number(p.amount)
        const available = Number(summary.value?.planningAvailable)

        if (
          p.action === 'RESERVE_BUDGET' &&
          Number.isFinite(requested) &&
          summary.value?.planningAvailable != null &&
          Number.isFinite(available) &&
          requested > available
        ) {
          message =
            `预留失败：申请金额 ¥${requested.toFixed(2)} ` +
            `超过当前规划可用余额 ¥${available.toFixed(2)}。` +
            `Java 已拒绝本次超额预留（HTTP 409）。`
        } else {
          message =
            'Java 已拒绝本次提交（HTTP 409）。' +
            '请检查原事件、预留状态或 requestId 是否冲突。'
        }
      } catch {
        message =
          'Java 已拒绝提交（HTTP 409），但未能刷新最新记录。' +
          '请点击“刷新本人事件与预算”核对状态。'
      }

      submitError.value = message

      // HTTP 409 表示本次提交被确定拒绝，结束当前预览
      proposal.value = null
      proposalKey.value = ''

    } else {
      // 502/503 等不确定状态下保留 requestId，防止重复创建
      submitError.value =
        `${ex.message} 原 requestId 已保留，请先查询 Java 原记录。`
    }

  } finally {
    busy.value = false
  }
}
async function reloadAfterMutation() {
  const [e, r, s] = await Promise.all([call('/events'), call('/reservations'), call('/summary')])
  events.value = e; reservations.value = r; summary.value = s
}
async function releaseBudget(r) {
  if (busy.value || r.status !== 'ACTIVE') return
  if (!window.confirm(`确认释放预算预留 #${r.reservationId} 的 ¥${r.amount}？不涉及转账。`)) return
  busy.value = true; error.value = ''
  try {
    await call(`/reservations/${r.reservationId}/release`, 'POST', { confirmed: true })
    notice.value = '已由 Java 释放计划预留；真实银行余额未发生变化。'
    await reloadAfterMutation()
  } catch (ex) { error.value = ex.message }
  finally { busy.value = false }
}
async function forget(e) {
  if (busy.value) return
  if (!window.confirm(`确定删除“${e.personLabel}的生日”长期记忆？有关的有效预算必须先释放。`)) return
  busy.value = true; error.value = ''
  try {
    await call(`/events/${e.eventId}`, 'DELETE')
    notice.value = 'Java 已删除该长期记忆。'
    plan.value = null
    await reloadAfterMutation()
  } catch (ex) { error.value = ex.message }
  finally { busy.value = false }
}
async function showPlan(e) {
  busy.value = true; error.value = ''
  try { plan.value = await call(`/plan/${e.eventId}`) }
  catch (ex) { error.value = ex.message }
  finally { busy.value = false }
}
function resetPreview() { if (busy.value) return; proposal.value = null; proposalKey.value = ''; notice.value = '' }
watch(() => props.token, () => {
  events.value = []; reservations.value = []; summary.value = null
  proposal.value = null; proposalKey.value = ''; plan.value = null
  error.value = ''; notice.value = ''
  if (props.token) refresh()
}, { immediate: true })

function statusLabel(value) {
  const labels = { ACTIVE: '有效预留', RELEASED: '已释放', CANCELLED: '已取消', COMPLETED: '已完成' }
  return labels[value] || value || '状态未知'
}
function statusTone(value) {
  if (value === 'ACTIVE') return 'is-success'
  if (value === 'RELEASED' || value === 'CANCELLED') return 'is-neutral'
  return 'is-warning'
}
</script>

<template>
  <section class="service-view life-view" aria-label="生日记忆与预算计划">
    <div class="service-toolbar">
      <div class="service-toolbar-copy"><span class="service-eyebrow">LIFE EVENTS & BUDGET</span><p>记录重要日期并规划软预留。生日只保存月、日；不会自动下单、转账或冻结银行资金。</p></div>
      <div class="service-toolbar-actions"><button class="service-button" type="button" :disabled="busy || !token" @click="refresh">{{ busy ? '正在刷新…' : '刷新本人事件与预算' }}</button></div>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>
    <div v-if="summary" class="service-stats life-balance-stats">
      <article class="service-stat-card"><span class="service-stat-label">银行真实余额</span><strong class="service-stat-value">¥{{ summary.ledgerBalance }}</strong><span class="service-stat-note">仅展示，不会被本功能扣减或冻结</span></article>
      <article class="service-stat-card"><span class="service-stat-label">已计划预留</span><strong class="service-stat-value is-warning">¥{{ summary.activeReserves }}</strong><span class="service-stat-note">计划性软预留金额</span></article>
      <article class="service-stat-card"><span class="service-stat-label">规划可用余额</span><strong class="service-stat-value is-success">¥{{ summary.planningAvailable }}</strong><span class="service-stat-note">银行真实余额减去有效软预留</span></article>
    </div>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>新增生日记忆或预算计划</h4><p>先解析并预览，只有经过本人明确确认后才会提交保存。</p></div>
        <span class="service-status is-neutral">先预览 · 后确认</span>
      </div>
      <label class="service-field">用自然语言描述你的需求
        <textarea v-model="message" class="service-textarea" rows="3" maxlength="160" :disabled="busy || !!proposal" placeholder="例如：记住妈妈的生日是5月20日；给妈妈生日预留500元" />
      </label>
      <div class="service-actions">
        <button class="service-button service-button-primary" type="button" :disabled="busy || !token || !!proposal" @click="parse">{{ busy ? '正在解析…' : '解析并预览' }}</button>
        <button class="service-button service-button-quiet" type="button" :disabled="busy" @click="resetPreview">新请求</button>
      </div>
      <p v-if="submitError" class="service-alert" role="alert">{{ submitError }}</p>
      <div v-if="proposal" class="service-approval-card life-preview-card">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>待本人确认的预览</h4><p>当前内容尚未提交到 Java，也尚未写入长期记忆或预算记录。</p></div>
          <span class="service-status is-warning">尚未保存</span>
        </div>
        <p v-if="proposal.action === 'REMEMBER_BIRTHDAY'">拟保存：<strong>{{ proposal.personLabel }}</strong>，每年 {{ proposal.month }} 月 {{ proposal.day }} 日</p>
        <p v-else>拟预留：<strong>{{ proposal.personLabel }}生日</strong>，¥{{ proposal.amount }}，关联事件 #{{ proposal.eventId }}</p>
        <div class="service-actions">
          <button class="service-button service-button-primary" type="button" :disabled="busy" @click="confirm">本人明确同意并提交</button>
          <button class="service-button service-button-danger" type="button" :disabled="busy" @click="resetPreview">取消，不保存</button>
        </div>
      </div>
    </section>
    <div class="service-two-column life-content-grid">
      <section class="service-panel">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>本人已保存的生日记忆</h4><p>仅本人可见的生活事件记录。</p></div>
          <span class="service-section-caption">{{ events.length }} 条记忆</span>
        </div>
        <div v-if="!events.length" class="service-empty">暂无长期记忆。可以在上方输入生日信息并确认保存。</div>
        <article v-for="e in events" :key="e.eventId" class="life-event-card">
          <div class="life-event-heading"><div><strong>{{ e.personLabel }}的生日</strong><span class="life-event-date">每年 {{ e.month }} 月 {{ e.day }} 日</span></div><span class="service-status is-success">已保存</span></div>
          <div class="service-actions">
            <button class="service-button" type="button" :disabled="busy" @click="showPlan(e)">查看跨场景计划</button>
            <button class="service-button service-button-danger" type="button" :disabled="busy" @click="forget(e)">删除这条记忆</button>
          </div>
        </article>
      </section>
      <section class="service-panel">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>跨场景生活计划</h4><p>根据已保存事件查看下一次生日与准备建议。</p></div>
        </div>
        <div v-if="!plan" class="service-empty">选择左侧一条生日记忆，查看对应的跨场景计划。</div>
        <div v-else class="life-plan-card">
          <div class="life-plan-title">{{ plan.personLabel }}的生日计划</div>
          <div class="life-plan-date">下一次生日：<strong>{{ plan.nextDate }}</strong><span>还有 {{ plan.daysRemaining }} 天</span></div>
          <div class="life-plan-budget"><div><span>该事件已预留</span><strong>¥{{ plan.eventReserved }}</strong></div><div><span>规划可用余额</span><strong>¥{{ plan.planningAvailable }}</strong></div></div>
          <ul class="life-plan-items"><li v-for="item in plan.items" :key="item">{{ item }}</li></ul>
          <p class="service-section-caption">{{ plan.notice }}</p>
        </div>
      </section>
    </div>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>预算预留与释放</h4><p>软预留仅用于生活规划，不等同于银行冻结资金；释放操作仍需本人确认。</p></div>
        <span class="service-section-caption">{{ reservations.length }} 条记录</span>
      </div>
      <div v-if="!reservations.length" class="service-empty">暂无预算预留。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>预留编号</th><th>关联事件</th><th>预留金额</th><th>状态</th><th>操作</th></tr></thead>
          <tbody><tr v-for="r in reservations" :key="r.reservationId">
            <td>#{{ r.reservationId }}</td><td>{{ r.eventId == null ? '关联事件已删除' : '事件 #' + r.eventId }}</td><td><strong>¥{{ r.amount }}</strong></td>
            <td><span class="service-status" :class="statusTone(r.status)">{{ statusLabel(r.status) }}</span></td>
            <td><button v-if="r.status === 'ACTIVE'" class="service-button" type="button" :disabled="busy" @click="releaseBudget(r)">本人确认释放</button><span v-else class="service-section-caption">—</span></td>
          </tr></tbody>
        </table>
      </div>
    </section>
  </section>
</template>
<style scoped>
.life-view { min-width:0; }
.life-preview-card p { color:#765e38; font-size:13px; line-height:1.7; }
.life-event-card { display:grid; gap:13px; padding:15px; border:1px solid #e7edf4; border-radius:11px; background:#fbfcfe; }
.life-event-card + .life-event-card { margin-top:11px; }
.life-event-heading { display:flex; align-items:flex-start; justify-content:space-between; gap:10px; }
.life-event-heading>div { display:grid; gap:6px; }
.life-event-heading strong { color:#294560; font-size:15px; }
.life-event-date { color:#758aa0; font-size:13px; }
.life-plan-card { display:grid; gap:15px; padding:16px; border:1px solid #dce8f2; border-radius:12px; background:linear-gradient(145deg,#f8fbff,#fff); }
.life-plan-title { color:#294865; font-size:16px; font-weight:750; }
.life-plan-date { display:flex; align-items:center; flex-wrap:wrap; gap:8px; color:#6e8399; font-size:13px; }
.life-plan-date strong { color:#244b70; }
.life-plan-date span { padding:4px 8px; border-radius:999px; color:#2b729f; background:#eaf4fc; font-size:11px; font-weight:700; }
.life-plan-budget { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
.life-plan-budget>div { display:grid; gap:6px; padding:12px; border:1px solid #e4ebf3; border-radius:9px; background:#fff; }
.life-plan-budget span { color:#8a9bad; font-size:11px; }
.life-plan-budget strong { color:#234563; font-size:18px; }
.life-plan-items { margin:0; padding-left:19px; color:#5e748b; font-size:13px; line-height:1.8; }
@media (max-width:760px) { .life-view .service-two-column { grid-template-columns:1fr; } .life-plan-budget { grid-template-columns:1fr; } }
</style>