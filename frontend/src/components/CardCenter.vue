<script setup>
import { ref, watch } from 'vue'
import CardControlPanel from './CardControlPanel.vue'
const props=defineProps({token:{type:String,default:''}})
const base='/api/agent/cards'
const items=ref([]), applications=ref([]), prompt=ref('申请一张虚拟模拟银行卡')
const flow=ref(null), busy=ref(false), error=ref(''), notice=ref(''), stableRequestId=ref('')
const restrictions=ref({})
const intendedOffline=ref({})
function key(){return crypto.randomUUID().replaceAll('-','')}
async function call(path,method='GET',payload) {
  if(!props.token) throw new Error('请先登录')
  const res=await fetch(base+path,{method,headers:{Authorization:`Bearer ${props.token}`,
    'Content-Type':'application/json'},body:payload===undefined?undefined:JSON.stringify(payload)})
  const value=await res.json().catch(()=>({}))
  if(!res.ok) throw new Error(`银行返回 HTTP ${res.status}。如已建单，请查询原申请，不得盲目重新申请。`)
  return value
}
async function loadData(resetOfflineDrafts = false) {
  const [cards, apps] = await Promise.all([call(''), call('/applications')])
  items.value = Array.isArray(cards) ? cards : []
  applications.value = Array.isArray(apps) ? apps : []
  const nextRestrictions = { ...restrictions.value }
  const nextOffline = { ...intendedOffline.value }
  for (const card of items.value) {
    nextRestrictions[card.cardId] = String(card.singleTransactionLimit)
    if (resetOfflineDrafts || nextOffline[card.cardId] === undefined) nextOffline[card.cardId] = false
  }
  restrictions.value = nextRestrictions
  intendedOffline.value = nextOffline
}

async function refresh() {
  if (!props.token) return
  busy.value = true
  error.value = ''
  try { await loadData(true) }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
async function start(){
  if(busy.value||flow.value?.status==='WAITING_CARD_APPROVAL')return
  busy.value=true;error.value='';notice.value=''
  if(!stableRequestId.value)stableRequestId.value=key()
  try{
    flow.value=await call('/start','POST',{message:prompt.value,requestId:stableRequestId.value})
    if(flow.value.status!=='WAITING_CARD_APPROVAL')stableRequestId.value=''
  }catch(e){error.value=e.message+' 原请求编号已保留；先刷新并核对原申请。'}
  finally{busy.value=false}
}
async function decide(approved){
  if(busy.value||flow.value?.status!=='WAITING_CARD_APPROVAL')return
  busy.value=true;error.value=''
  try{
    flow.value=await call('/resume','POST',{threadId:flow.value.threadId,approved})
    stableRequestId.value='';await loadAfterAction()
  }catch(e){error.value=e.message}
  finally{busy.value=false}
}
async function cancelPending(application){
  if(busy.value || application.status!=='PENDING_APPROVAL')return
  if(!window.confirm(`确认取消原申请 #${application.applicationId}？`))return
  busy.value=true;error.value=''
  try{
    await call(`/applications/${application.applicationId}/cancel`,'POST')
    notice.value='Java 已确认取消原待审批申请。'
    flow.value=null;stableRequestId.value=''
    await loadAfterAction()
  }catch(e){error.value=e.message+' 请核对原申请状态。'}finally{busy.value=false}
}
async function loadAfterAction() {
  await loadData(false)
}
async function narrow(card){
  if(busy.value)return
  const next=String(restrictions.value[card.cardId]).trim()
  if(!/^\d{1,6}(\.\d{1,2})?$/.test(next)||Number(next)<=0||Number(next)>Number(card.singleTransactionLimit)){
    error.value='仅允许收紧单笔模拟限制，不允许增加额度。';return
  }
  const disableOnline=intendedOffline.value[card.cardId]===true
  if(!disableOnline && Number(next)===Number(card.singleTransactionLimit))return
  if(!window.confirm(`确认收紧 ${card.cardAlias} 限制为 ¥${next}${disableOnline?'，并关闭线上使用标志':''}？此操作不会影响真实支付或转账。`))return
  busy.value=true;error.value=''
  try{
    await call(`/${card.cardId}/restrictions`,'POST',{
      singleTransactionLimit:next,disableOnline,requestId:key()})
    notice.value='已由 Java 保存限制配置；它不代表真实支付能力。'
    await loadAfterAction()
    intendedOffline.value[card.cardId]=false
  }catch(e){error.value=e.message+' 如网络异常请先刷新配置再决定。'}
  finally{busy.value=false}
}
function clear(){
  if(flow.value?.status==='WAITING_CARD_APPROVAL')return
  flow.value=null;stableRequestId.value='';error.value='';notice.value=''
}
watch(() => props.token, () => {
  items.value = []
  applications.value = []
  flow.value = null
  stableRequestId.value = ''
  restrictions.value = {}
  intendedOffline.value = {}
  error.value = ''
  notice.value = ''
  if (props.token) refresh()
}, { immediate: true })

function statusLabel(value) {
  const labels = {
    ACTIVE: '正常', LOCKED: '已锁定', LOST: '已挂失',
    ISSUED: '已签发', PENDING_APPROVAL: '待审批', WAITING_CARD_APPROVAL: '待本人确认',
    COMPLETED: '已完成', CANCELLED: '已取消', REJECTED: '已拒绝',
    FAILED: '失败'
  }
  return labels[value] || value || '状态未知'
}
function statusTone(value) {
  if (['ACTIVE', 'ISSUED', 'COMPLETED'].includes(value)) return 'is-success'
  if (['PENDING_APPROVAL', 'WAITING_CARD_APPROVAL'].includes(value)) return 'is-warning'
  if (['LOST', 'FAILED'].includes(value)) return 'is-danger'
  return 'is-neutral'
}
</script>

<template>
  <section class="service-view card-view" aria-label="银行卡与卡片管理">
    <div class="service-toolbar">
      <div class="service-toolbar-copy">
        <span class="service-eyebrow">CARD MANAGEMENT</span>
        <p>仅管理模拟虚拟卡及其限制配置；不生成真实卡号或 CVV，不支持支付、授信或转账。</p>
      </div>
      <button class="service-button" type="button" :disabled="busy || !token" @click="refresh">{{ busy ? '正在刷新…' : '刷新卡片及申请' }}</button>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>

    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>本人模拟卡片</h4>
          <p>卡片状态和额度数据均由银行服务返回，以下配置只作用于模拟环境。</p>
        </div>
        <span class="service-section-caption">{{ items.length }} 张卡片</span>
      </div>
      <div v-if="!items.length" class="service-empty">当前没有模拟银行卡。可以在下方提交模拟申请。</div>
      <div v-else class="card-account-list">
        <article v-for="card in items" :key="card.cardId" class="card-account-card">
          <div class="card-account-overview">
            <div class="bank-card-visual">
              <div class="bank-card-top"><span class="bank-card-brand">BankPilot</span><span class="bank-card-kind">VIRTUAL DEBIT</span></div>
              <div class="bank-card-symbol" aria-hidden="true">BP</div>
              <div class="bank-card-id">{{ card.cardAlias }}</div>
              <div class="bank-card-bottom">
                <span>模拟虚拟借记卡</span>
                <span class="service-status" :class="statusTone(card.status)">{{ statusLabel(card.status) }}</span>
              </div>
            </div>
            <div class="card-account-summary">
              <div class="card-limit-item"><span>每日参考上限</span><strong>¥{{ card.dailyCeiling }}</strong></div>
              <div class="card-limit-item"><span>当前单笔配置</span><strong>¥{{ card.singleTransactionLimit }}</strong></div>
              <div class="card-online-state">
                <span class="card-online-dot" :class="{ enabled: card.onlineEnabled }"></span>
                <span>线上使用标志：{{ card.onlineEnabled ? '开启' : '已关闭' }}</span>
                <small>仅保存配置，不存在真实支付通道</small>
              </div>
            </div>
          </div>

          <section class="service-panel service-panel-soft card-limit-panel">
            <div class="service-panel-heading">
              <div class="service-panel-heading-copy">
                <h4>额度配置</h4>
                <p>只能收紧当前单笔限制；不会提高额度或改变真实银行资金。</p>
              </div>
              <span class="service-section-caption">当前上限 ¥{{ card.singleTransactionLimit }}</span>
            </div>
            <div class="card-limit-editor-grid">
              <label class="service-field">新的单笔限额（元）
                <input v-model="restrictions[card.cardId]" class="service-input" inputmode="decimal" :disabled="busy" />
              </label>
              <label class="service-check">
                <input v-model="intendedOffline[card.cardId]" type="checkbox" :disabled="busy || !card.onlineEnabled" />
                关闭线上使用标志
              </label>
              <button class="service-button service-button-primary" type="button" :disabled="busy || card.status !== 'ACTIVE'" @click="narrow(card)">确认保存限制</button>
            </div>
          </section>
          <CardControlPanel :token="token" :card="card" @updated="refresh" />
        </article>
      </div>
    </section>

    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>申请模拟银行卡</h4>
          <p>使用自然语言描述申请需求。系统只创建待本人确认的模拟申请，不会开通真实支付能力。</p>
        </div>
        <span class="service-status is-neutral">独立审批流程</span>
      </div>
      <label class="service-field">申请需求
        <textarea v-model="prompt" class="service-textarea" rows="3" :disabled="busy || flow?.status === 'WAITING_CARD_APPROVAL'" placeholder="例如：申请一张模拟虚拟银行卡" />
      </label>
      <div class="service-actions">
        <button class="service-button service-button-primary" type="button" :disabled="busy || !token || flow?.status === 'WAITING_CARD_APPROVAL'" @click="start">
          {{ busy ? '正在处理…' : '分析并创建待确认申请' }}
        </button>
        <button class="service-button service-button-quiet" type="button" :disabled="busy || flow?.status === 'WAITING_CARD_APPROVAL'" @click="clear">新申请</button>
      </div>
      <div v-if="flow" class="service-approval-card">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>申请处理结果</h4><p v-if="flow.details">{{ flow.details }}</p></div>
          <span class="service-status" :class="statusTone(flow.status)">{{ statusLabel(flow.status) }}</span>
        </div>
        <template v-if="flow.status === 'WAITING_CARD_APPROVAL'">
          <strong>待确认申请 #{{ flow.application?.applicationId }}</strong>
          <p>仅创建一张模拟虚拟卡，不扣款、不产生真实卡片。请核对后本人审批。</p>
          <div class="service-actions">
            <button class="service-button service-button-primary" type="button" :disabled="busy" @click="decide(true)">本人确认申请</button>
            <button class="service-button service-button-danger" type="button" :disabled="busy" @click="decide(false)">拒绝申请</button>
          </div>
        </template>
      </div>
      <details v-if="flow?.result" class="service-details"><summary>查看银行返回的补充结果</summary><pre>{{ JSON.stringify(flow.result, null, 2) }}</pre></details>
    </section>

    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>最近银行卡申请</h4>
          <p>申请状态以 Java 银行服务返回为准。</p>
        </div>
        <span class="service-section-caption">共 {{ applications.length }} 条</span>
      </div>
      <div v-if="!applications.length" class="service-empty">暂无银行卡申请记录。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>申请编号</th><th>卡片类型</th><th>申请状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="application in applications" :key="application.applicationId">
              <td>#{{ application.applicationId }}</td><td>{{ application.cardType }}</td>
              <td><span class="service-status" :class="statusTone(application.status)">{{ statusLabel(application.status) }}</span></td>
              <td>
                <button v-if="application.status === 'PENDING_APPROVAL'" class="service-button service-button-danger" type="button" :disabled="busy" @click="cancelPending(application)">取消原申请</button>
                <span v-else class="service-section-caption">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </section>
</template>

<style scoped>
.card-view { min-width: 0; }
.card-account-list { display: grid; gap: 20px; }
.card-account-card { display: grid; gap: 16px; min-width: 0; }
.card-account-overview {
  display: grid;
  grid-template-columns: minmax(260px, .95fr) minmax(320px, 1.05fr);
  align-items: stretch;
  gap: 18px;
  padding: 18px;
  border: 1px solid #e2eaf2;
  border-radius: 15px;
  background: #fff;
}
.bank-card-visual {
  position: relative;
  display: grid;
  align-content: space-between;
  gap: 17px;
  min-height: 210px;
  overflow: hidden;
  padding: 21px 22px 18px;
  border-radius: 14px;
  color: #fff;
  background: radial-gradient(circle at 88% 12%, rgba(115,174,225,.28), transparent 32%), linear-gradient(135deg, #183c61 0%, #214e77 58%, #286b9d 100%);
  box-shadow: 0 10px 22px rgba(26,65,101,.16);
}
.bank-card-visual::after {
  position: absolute;
  right: -55px;
  bottom: -95px;
  width: 180px;
  height: 180px;
  border: 1px solid rgba(255,255,255,.13);
  border-radius: 50%;
  box-shadow: 0 0 0 22px rgba(255,255,255,.035), 0 0 0 44px rgba(255,255,255,.025);
  content: "";
}
.bank-card-top,.bank-card-bottom {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.bank-card-brand { font-size: 18px; font-weight: 800; letter-spacing: .2px; }
.bank-card-kind { color: #d0e2f1; font-size: 11px; font-weight: 750; letter-spacing: 1.4px; }
.bank-card-symbol { position: relative; z-index: 1; color: rgba(255,255,255,.16); font-size: 48px; line-height: 1; font-weight: 850; letter-spacing: -3px; }
.bank-card-id { position: relative; z-index: 1; color: #f0f6fc; font-size: 14px; font-weight: 700; letter-spacing: .5px; overflow-wrap: anywhere; }
.bank-card-bottom { color: #d4e3ef; font-size: 13px; }
.bank-card-bottom .service-status { color: #173d5e; background: #e8f6f0; }
.card-account-summary { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); align-content: start; gap: 12px; }
.card-limit-item { display: grid; gap: 8px; min-width: 0; padding: 16px; border: 1px solid #e4ebf3; border-radius: 11px; background: #f9fbfd; }
.card-limit-item span { color: #526b83; font-size: 14px; }
.card-limit-item strong { color: #244360; font-size: 23px; font-weight: 780; font-variant-numeric: tabular-nums; }
.card-online-state {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  padding: 12px 14px;
  border: 1px solid #e4ebf3;
  border-radius: 10px;
  color: #425e78;
  background: #fff;
  font-size: 14px;
}
.card-online-state small { color: #60778d; font-size: 13px; }
.card-online-dot { width: 9px; height: 9px; flex: 0 0 9px; border-radius: 50%; background: #aab8c6; }
.card-online-dot.enabled { background: #35a47f; box-shadow: 0 0 0 3px #e6f5ef; }
.card-limit-panel { padding: 18px; background: #f9fbfe; }
.card-limit-panel .service-panel-heading { margin-bottom: 14px; }
.card-limit-editor-grid { display: grid; grid-template-columns: minmax(190px,1fr) minmax(190px,1fr) auto; align-items: end; gap: 15px; }
.card-limit-editor-grid .service-field { min-width: 0; }
.card-limit-editor-grid .service-check { align-self: center; margin: 0; color: #405b75; font-size: 14px; }
.card-limit-editor-grid .service-button { white-space: nowrap; }
@media (max-width: 900px) {
  .card-account-overview { grid-template-columns: minmax(0,1fr); }
  .card-limit-editor-grid { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .card-limit-editor-grid .service-button { grid-column: 1 / -1; justify-self: start; }
}
@media (max-width: 600px) {
  .card-account-overview { padding: 13px; }
  .card-account-summary,.card-limit-editor-grid { grid-template-columns: minmax(0,1fr); }
  .card-limit-editor-grid .service-button { grid-column: auto; width: 100%; }
  .bank-card-visual { min-height: 190px; }
}
</style>