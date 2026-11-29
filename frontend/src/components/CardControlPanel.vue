<script setup>
import { ref, watch } from 'vue'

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
    throw new Error(`D15 银行请求 HTTP ${resp.status}；若结果不明请查询原请求。`)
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
    '模拟挂失为终态：D15 不支持撤销挂失或重新发卡。确定继续建单？',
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
</script>

<template>
  <section class="d15" aria-label="D15 模拟卡控制">
    <h4>D15 卡片控制（仅模拟）</h4>
    <p>锁卡/解锁/挂失仅修改模拟状态；提高单笔限制不得超过每日参考上限。不会发起真实支付。</p>

    <div class="actions">
      <button type="button" :disabled="busy || pendingDecision() || card.status !== 'ACTIVE'" @click="setPhrase('LOCK')">锁定</button>
      <button type="button" :disabled="busy || pendingDecision() || card.status !== 'LOCKED'" @click="setPhrase('UNLOCK')">解锁</button>
      <button type="button" :disabled="busy || pendingDecision() || card.status === 'LOST'" @click="setPhrase('REPORT_LOST')">挂失（终态）</button>
      <label>
        拟提高单笔上限（元）
        <input v-model="newLimit" inputmode="decimal" :disabled="busy || pendingDecision()" />
      </label>
      <button type="button" :disabled="busy || pendingDecision() || card.status !== 'ACTIVE'" @click="setPhrase('LIMIT_INCREASE')">生成提额指令</button>
    </div>

    <textarea v-model="message" rows="2" :disabled="busy || pendingDecision()" />
    <div class="actions">
      <button type="button" :disabled="busy || pendingDecision() || card.status === 'LOST'" @click="start">分析 / 创建待确认控制请求</button>
      <button type="button" :disabled="busy || pendingDecision()" @click="clear">新请求</button>
      <button type="button" :disabled="busy" @click="refresh">查询原请求</button>
    </div>

    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="notice">{{ notice }}</p>

    <div v-if="current">
      <strong>状态：{{ current.status }}</strong>
      <p v-if="current.request">
        原请求 #{{ current.request.controlId }} · {{ current.request.action }} ·
        {{ current.request.status }}；{{ current.request.result }}
      </p>
      <div v-if="pendingDecision()">
        <p>本人核对申请，确认前卡片不变。解锁或提高限额时必须提供 OTP。</p>
        <div v-if="current.request?.otpRequired">
          <label>
            演示 OTP
            <input v-model="otp" type="password" maxlength="6" inputmode="numeric" autocomplete="one-time-code" :disabled="busy" />
          </label>
          <p v-if="current.request?.remainingAttempts !== undefined">
            剩余尝试次数：{{ current.request.remainingAttempts }}
          </p>
          <button type="button" :disabled="busy" @click="debugOtp">本机获取演示 OTP</button>
          <small>仅本机隔离演示环境；部署时禁用该入口并替换为真实独立通道。</small>
        </div>
        <div class="actions">
          <button type="button" :disabled="busy" @click="decide(true)">本人确认执行</button>
          <button type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button>
        </div>
      </div>
    </div>

    <h5>最近控制请求（Java 原单）</h5>
    <div v-for="r in recent" :key="r.controlId">
      #{{ r.controlId }} · {{ r.action }} · {{ r.status }}
      <button v-if="r.status?.startsWith('PENDING_')" type="button" :disabled="busy" @click="cancelOld(r)">
        取消原请求
      </button>
    </div>
  </section>
</template>

<style scoped>
.d15 { border: 1px solid #d5dfe8; border-radius: 8px; padding: 12px; margin-top: 12px; display: grid; gap: 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
textarea { width: 100%; font: inherit; }
input { max-width: 170px; }
button { padding: 5px 8px; }
p { margin: 3px 0; }
small { display: block; }
</style>
