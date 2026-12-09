<script setup>
import { ref, watch } from 'vue'
import { notifySessionExpired } from '../session-guard.js'

const props = defineProps({
  token: { type: String, default: '' },
  card: { type: Object, required: true },
})
const emit = defineEmits(['updated'])
const base = '/api/agent/card-controls'

const message = ref('锁定我的模拟卡')
const newLimit = ref('500')
const current = ref(null)
const recent = ref([])
const otp = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const stableKey = ref('')

function key() {
  return crypto.randomUUID().replaceAll('-', '')
}

// 错误 OTP 返回 OTP_RETRY 后，仍必须允许在同一控制请求中重新输入 OTP。
function pendingDecision() {
  return ['WAITING_CARD_CONTROL_APPROVAL', 'OTP_RETRY'].includes(current.value?.status)
}

async function call(path, method = 'GET', payload) {
  if (!props.token) throw new Error('请先登录')
  const resp = await fetch(base + path, {
    method,
    headers: {
      Authorization: `Bearer ${props.token}`,
      'Content-Type': 'application/json',
    },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  })
  const body = await resp.json().catch(() => ({}))
  if (!resp.ok) {
    if (resp.status === 401) {
      notifySessionExpired()
      throw new Error('登录状态已失效，请重新登录。')
    }
    throw new Error(`银行请求 HTTP ${resp.status}；若结果不明请查询原请求。`)
  }
  return body
}

function setPhrase(action) {
  if (pendingDecision()) return
  if (action === 'LOCK') message.value = '锁定我的模拟卡'
  if (action === 'UNLOCK') message.value = '解锁我的模拟卡'
  if (action === 'REPORT_LOST') message.value = '挂失我的模拟卡'
  if (action === 'LIMIT_INCREASE') {
    message.value = `将我的模拟卡单笔限制提高到${newLimit.value}元`
  }
}

async function refresh() {
  if (!props.token || !props.card?.cardId) return
  try {
    recent.value = await call(`/${props.card.cardId}/requests`)
  } catch (e) {
    error.value = e.message
  }
}

async function start() {
  // 待确认或 OTP_RETRY 期间禁止再创建新请求。
  if (busy.value || pendingDecision()) return
  const msg = message.value.trim()
  if (!msg) {
    error.value = '请输入卡片操作指令。'
    return
  }
  if (msg.includes('挂失') && !window.confirm(
    '模拟挂失为终态：不支持撤销挂失或重新发卡。确定继续建单？',
  )) return

  if (!stableKey.value) stableKey.value = key()
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    current.value = await call('/start', 'POST', {
      message: msg,
      requestId: stableKey.value,
    })
    // 只有确定没有待处理审批的结果，才释放此 requestId。
    if (['NEEDS_CLARIFICATION', 'COMPLETED', 'CANCELLED', 'REJECTED'].includes(current.value?.status)) {
      stableKey.value = ''
    }
    await refresh()
  } catch (e) {
    error.value = e.message + '；原请求编号已保留，请先刷新 Java 请求列表。'
  } finally {
    busy.value = false
  }
}

async function decide(approved) {
  // 既允许首次审批，也允许 OTP_RETRY 后重新提交同一个请求。
  if (busy.value || !pendingDecision()) return
  if (approved && !window.confirm(
    '请核对卡片状态、申请动作及金额后确认。Java 才能修改卡片配置。',
  )) return

  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result = await call('/resume', 'POST', {
      threadId: current.value.threadId,
      approved,
      otpCode: otp.value || null,
    })
    current.value = { ...current.value, ...result }
    notice.value = result.details || result.request?.result || ''

    if (result.status === 'OTP_RETRY') {
      // 留住原 threadId、requestId，避免重复建单；只更新剩余次数。
      otp.value = ''
    } else {
      otp.value = ''
      stableKey.value = ''
      emit('updated')
    }
    await refresh()
  } catch (e) {
    // 网络/Java 结果不明确时，不清空原申请；先查询原请求。
    error.value = e.message + ' 如结果不确定，请先查询 Java 原请求。'
    await refresh()
  } finally {
    busy.value = false
  }
}

async function debugOtp() {
  const request = current.value?.request
  if (!request?.otpRequired || !pendingDecision() || busy.value) return
  busy.value = true
  error.value = ''
  try {
    const data = await call(`/${props.card.cardId}/requests/${request.controlId}/demo-otp`)
    otp.value = String(data.otp ?? '')
    notice.value = '已取得本地演示 OTP；同一页面获取的验证码不是真正双因素认证。'
  } catch (e) {
    error.value = e.message + '，请检查 Java 本地演示 OTP 配置。'
  } finally {
    busy.value = false
  }
}

async function cancelOld(request) {
  if (busy.value || !request.status?.startsWith('PENDING_')) return
  if (!window.confirm(`取消 Java 原请求 #${request.controlId}？`)) return
  busy.value = true
  error.value = ''
  try {
    await call(`/${props.card.cardId}/requests/${request.controlId}/cancel`, 'POST')
    if (current.value?.request?.controlId === request.controlId) {
      current.value = null
      stableKey.value = ''
      otp.value = ''
    }
    await refresh()
    emit('updated')
    notice.value = `原控制请求 #${request.controlId} 已取消。`
  } catch (e) {
    error.value = e.message + ' 请核对原请求状态。'
  } finally {
    busy.value = false
  }
}

function clear() {
  if (pendingDecision()) return
  current.value = null
  otp.value = ''
  stableKey.value = ''
  error.value = ''
  notice.value = ''
}

watch(() => [props.token, props.card?.cardId], () => {
  recent.value = []
  current.value = null
  otp.value = ''
  stableKey.value = ''
  error.value = ''
  notice.value = ''
  if (props.token) refresh()
}, { immediate: true })

function statusLabel(value) {
  const labels = {
    ACTIVE: '正常', LOCKED: '已锁定', LOST: '已挂失',
    COMPLETED: '已完成', CANCELLED: '已取消', REJECTED: '已拒绝',
    WAITING_CARD_CONTROL_APPROVAL: '待本人确认', OTP_RETRY: '等待重新验证',
    PENDING_APPROVAL: '待审批', FAILED: '失败'
  }
  return labels[value] || value || '状态未知'
}
function statusTone(value) {
  if (['ACTIVE', 'COMPLETED'].includes(value)) return 'is-success'
  if (['WAITING_CARD_CONTROL_APPROVAL', 'OTP_RETRY', 'PENDING_APPROVAL'].includes(value)) return 'is-warning'
  if (['LOST', 'FAILED'].includes(value)) return 'is-danger'
  return 'is-neutral'
}
function actionLabel(value) {
  const labels = { LOCK: '锁定', UNLOCK: '解锁', REPORT_LOST: '挂失', LIMIT_INCREASE: '提高限额' }
  return labels[value] || value || '—'
}
</script>

<template>
  <div class="card-control-stack">
    <section class="service-panel service-panel-soft card-control-panel" aria-label="模拟卡片安全控制">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>卡片安全控制</h4><p>锁定、解锁和挂失仅修改模拟状态；提额须通过本人确认和 OTP。</p></div>
        <span class="service-status is-neutral">本人确认保护</span>
      </div>
      <div class="card-control-actions">
        <button class="service-button" type="button" :disabled="busy || pendingDecision() || card.status !== 'ACTIVE'" @click="setPhrase('LOCK')">锁定</button>
        <button class="service-button" type="button" :disabled="busy || pendingDecision() || card.status !== 'LOCKED'" @click="setPhrase('UNLOCK')">解锁</button>
        <button class="service-button service-button-danger" type="button" :disabled="busy || pendingDecision() || card.status === 'LOST'" @click="setPhrase('REPORT_LOST')">挂失（终态）</button>
        <label class="service-field card-limit-request">拟提高单笔上限（元）
          <input v-model="newLimit" class="service-input" inputmode="decimal" :disabled="busy || pendingDecision()" />
        </label>
        <button class="service-button" type="button" :disabled="busy || pendingDecision() || card.status !== 'ACTIVE'" @click="setPhrase('LIMIT_INCREASE')">生成提额指令</button>
      </div>
      <label class="service-field">操作指令
        <textarea v-model="message" class="service-textarea" rows="2" :disabled="busy || pendingDecision()" />
      </label>
      <div class="service-actions">
        <button class="service-button service-button-primary" type="button" :disabled="busy || pendingDecision() || card.status === 'LOST'" @click="start">{{ busy ? '正在处理…' : '分析并创建待确认请求' }}</button>
        <button class="service-button service-button-quiet" type="button" :disabled="busy || pendingDecision()" @click="clear">新请求</button>
        <button class="service-button" type="button" :disabled="busy" @click="refresh">查询原请求</button>
      </div>
      <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
      <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>
      <div v-if="current" class="card-control-result">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy">
            <h4>当前控制请求</h4>
            <p v-if="current.request">原请求 #{{ current.request.controlId }} · {{ actionLabel(current.request.action) }}</p>
          </div>
          <span class="service-status" :class="statusTone(current.status)">{{ statusLabel(current.status) }}</span>
        </div>
        <p v-if="current.request" class="card-control-description">{{ current.request.result || current.request.status }}</p>
        <div v-if="pendingDecision()" class="service-approval-card">
          <strong>请本人核对后确认</strong>
          <p>确认前卡片状态不会改变。解锁或提高限额时必须提供 OTP。</p>
          <div v-if="current.request?.otpRequired" class="otp-entry">
            <label class="service-field">演示 OTP
              <input v-model="otp" class="service-input" type="password" maxlength="6" inputmode="numeric" autocomplete="one-time-code" :disabled="busy" />
            </label>
            <p v-if="current.request?.remainingAttempts !== undefined" class="service-section-caption">剩余尝试次数：{{ current.request.remainingAttempts }}</p>
            <button class="service-button service-button-quiet" type="button" :disabled="busy" @click="debugOtp">本机获取演示 OTP</button>
            <small>仅本机隔离演示环境；本入口不构成独立双因素认证。</small>
          </div>
          <div class="service-actions">
            <button class="service-button service-button-primary" type="button" :disabled="busy" @click="decide(true)">本人确认执行</button>
            <button class="service-button service-button-danger" type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button>
          </div>
        </div>
      </div>
    </section>

    <section class="service-panel service-panel-soft card-control-history" aria-label="银行卡控制历史记录">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>最近控制记录</h4><p>展示 Java 返回的原始控制请求；待处理请求可在这里取消。</p></div>
        <span class="service-section-caption">{{ recent.length }} 条记录</span>
      </div>
      <div v-if="!recent.length" class="service-empty">暂无卡片控制记录。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>请求编号</th><th>操作</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="request in recent" :key="request.controlId">
              <td>#{{ request.controlId }}</td><td>{{ actionLabel(request.action) }}</td>
              <td><span class="service-status" :class="statusTone(request.status)">{{ statusLabel(request.status) }}</span></td>
              <td>
                <button v-if="request.status?.startsWith('PENDING_')" class="service-button service-button-danger" type="button" :disabled="busy" @click="cancelOld(request)">取消原请求</button>
                <span v-else class="service-section-caption">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.card-control-stack { display: grid; gap: 14px; min-width: 0; }
.card-control-panel,.card-control-history { min-width: 0; margin: 0; padding: 18px; }
.card-control-actions { display: flex; align-items: flex-end; flex-wrap: wrap; gap: 10px; }
.card-limit-request { width: min(220px,100%); }
.card-control-panel > .service-field { margin-top: 14px; }
.card-control-result { display: grid; gap: 12px; margin-top: 14px; padding: 16px; border: 1px solid #e1e9f1; border-radius: 12px; background: #fff; }
.card-control-result .service-panel-heading { margin-bottom: 0; }
.card-control-description { margin: 0; color: #526b83; font-size: 14px; line-height: 1.7; }
.otp-entry { display: grid; gap: 9px; margin-top: 12px; }
.otp-entry .service-field { max-width: 260px; }
.otp-entry small { color: #725d3d; font-size: 13px; line-height: 1.6; }
.card-control-history .service-panel-heading { margin-bottom: 12px; }
@media (max-width:760px) {
  .card-control-actions { align-items: stretch; }
  .card-control-actions .service-button { flex: 1 1 auto; }
  .card-control-actions .card-limit-request { flex: 1 1 190px; }
}
</style>