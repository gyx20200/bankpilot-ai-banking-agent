<script setup>
import { ref, watch } from 'vue'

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
</script>

<template>
  <section class="life" aria-label="D16 生日记忆与预算计划">
    <h3>D16 · 生日记忆与预算预留（仅模拟）</h3>
    <p>只有你确认后才会保存生日或预留预算。生日只记月、日，不保存出生年份。不会自动下单、转账或冻结银行资金。</p>
    <button type="button" :disabled="busy || !token" @click="refresh">刷新本人事件与预算</button>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="notice">{{ notice }}</p>
    <section v-if="summary" class="panel">
      <h4>计划性可用余额</h4>
      <p>银行真实余额 ¥{{ summary.ledgerBalance }}　|　已计划预留 ¥{{ summary.activeReserves }}</p>
      <strong>规划可用余额 ¥{{ summary.planningAvailable }}</strong>
      <p class="disclaimer">不属于银行冻结或担保可用余额；原转账、理财和卡片交易规则不因此改变。</p>
    </section>
    <h4>自然语言事件抽取（先预览，后本人确认）</h4>
    <textarea v-model="message" rows="2" maxlength="160" :disabled="busy || !!proposal" />
    <p class="hint">示例：记住妈妈的生日是5月20日；给妈妈生日预留500元</p>
    <div class="buttons">
      <button type="button" :disabled="busy || !token || !!proposal" @click="parse">解析并预览</button>
      <button type="button" :disabled="busy" @click="resetPreview">新请求</button>
    </div>
    <p v-if="submitError" role="alert" class="submit-error">
        {{ submitError }}
    </p>
    <div v-if="proposal" class="panel">
      <strong>尚未提交 Java 的预览</strong>
      <p v-if="proposal.action === 'REMEMBER_BIRTHDAY'">拟保存：{{ proposal.personLabel }}，每年 {{ proposal.month }} 月 {{ proposal.day }} 日</p>
      <p v-else>拟预留：{{ proposal.personLabel }}生日，¥{{ proposal.amount }}，事件 #{{ proposal.eventId }}</p>
      <button type="button" :disabled="busy" @click="confirm">本人明确同意并提交</button>
      <button type="button" :disabled="busy" @click="resetPreview">取消，不保存</button>
    </div>
    <h4>本人已同意保存的生日记忆（Java）</h4>
    <p v-if="!events.length">暂无长期记忆</p>
    <article v-for="e in events" :key="e.eventId" class="panel">
      <strong>#{{ e.eventId }} · {{ e.personLabel }}的生日</strong>
      <p>每年 {{ e.month }} 月 {{ e.day }} 日</p>
      <div class="buttons">
        <button type="button" :disabled="busy" @click="showPlan(e)">查看跨场景计划</button>
        <button type="button" :disabled="busy" @click="forget(e)">删除这条记忆</button>
      </div>
    </article>
    <section v-if="plan" class="panel">
      <h4>计划：{{ plan.personLabel }}的生日</h4>
      <p>下一次：{{ plan.nextDate }}（还有 {{ plan.daysRemaining }} 天）</p>
      <p>该事件已预留 ¥{{ plan.eventReserved }}，剩余规划可用 ¥{{ plan.planningAvailable }}</p>
      <ul><li v-for="item in plan.items" :key="item">{{ item }}</li></ul>
      <p>{{ plan.notice }}</p>
    </section>
    <h4>预算预留与释放（Java）</h4>
    <p v-if="!reservations.length">暂无预算预留</p>
    <article v-for="r in reservations" :key="r.reservationId" class="panel">
      #{{ r.reservationId }} · 事件 #{{ r.eventId ?? '已删除' }} · ¥{{ r.amount }} · {{ r.status }}
      <button v-if="r.status === 'ACTIVE'" type="button" :disabled="busy" @click="releaseBudget(r)">本人确认释放</button>
    </article>
  </section>
</template>
<style scoped>
.life {border:1px solid #d5dfe8;border-radius:12px;padding:16px;display:grid;gap:10px;margin:12px 0}
.life textarea {width:100%;font:inherit;box-sizing:border-box}
.life button {padding:6px 10px;margin-right:6px}
.panel {border:1px solid #e0e5eb;padding:12px;border-radius:8px}
.panel p {margin:5px 0}
.disclaimer,.hint {font-size:.88rem;opacity:.75}
.buttons {display:flex;gap:8px;flex-wrap:wrap}
.submit-error {
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  padding: 10px;
  border-radius: 6px;
  font-weight: 600;
}
</style>
