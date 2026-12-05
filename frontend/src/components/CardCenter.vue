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
async function refresh(){
  if(!props.token)return
  busy.value=true;error.value=''
  try{
    const [cards,apps]=await Promise.all([call(''),call('/applications')])
    items.value=cards; applications.value=apps
    const next={};const nextOnline={}
    for(const c of cards){
      next[c.cardId]=String(c.singleTransactionLimit)
      nextOnline[c.cardId]=false
    }
    restrictions.value=next;intendedOffline.value=nextOnline
  }catch(e){error.value=e.message}finally{busy.value=false}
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
async function loadAfterAction(){
  const [cards,apps]=await Promise.all([call(''),call('/applications')])
  items.value=cards;applications.value=apps
  for(const c of cards){restrictions.value[c.cardId]=String(c.singleTransactionLimit)}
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
watch(()=>props.token,()=>{
  items.value=[];applications.value=[];flow.value=null;stableRequestId.value='';error.value='';notice.value=''
  if(props.token)refresh()
},{immediate:true})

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
      <div class="service-toolbar-copy"><span class="service-eyebrow">CARD MANAGEMENT</span><p>仅管理模拟虚拟卡及其限制配置；不生成真实卡号或 CVV，不支持支付、授信或转账。</p></div>
      <div class="service-toolbar-actions"><button class="service-button" type="button" :disabled="busy || !token" @click="refresh">{{ busy ? '正在刷新…' : '刷新卡片及申请' }}</button></div>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>本人模拟卡片</h4><p>卡片状态和限制数据均由银行服务返回，以下控制仅作用于模拟环境。</p></div>
        <span class="service-section-caption">{{ items.length }} 张卡片</span>
      </div>
      <div v-if="!items.length" class="service-empty">当前没有模拟银行卡。可以在下方提交模拟申请。</div>
      <div v-else class="card-account-grid">
        <article v-for="c in items" :key="c.cardId" class="card-account-card">
          <div class="bank-card-visual">
            <div class="bank-card-top"><span class="bank-card-brand">BankPilot</span><span class="bank-card-kind">VIRTUAL DEBIT</span></div>
            <div class="bank-card-symbol" aria-hidden="true">BP</div>
            <div class="bank-card-id">{{ c.cardAlias }}</div>
            <div class="bank-card-bottom"><span>模拟虚拟借记卡</span><span class="service-status" :class="statusTone(c.status)">{{ statusLabel(c.status) }}</span></div>
          </div>
          <div class="card-account-meta">
            <div class="card-limit-grid">
              <div class="card-limit-item"><span>每日参考上限</span><strong>¥{{ c.dailyCeiling }}</strong></div>
              <div class="card-limit-item"><span>当前单笔配置</span><strong>¥{{ c.singleTransactionLimit }}</strong></div>
            </div>
            <div class="card-online-state"><span class="card-online-dot" :class="{ enabled: c.onlineEnabled }"></span>线上使用标志：{{ c.onlineEnabled ? '开启' : '已关闭' }}<span class="service-section-caption">仅存储配置，无支付通道</span></div>
            <div class="card-limit-editor">
              <label class="service-field">收紧单笔限额
                <input v-model="restrictions[c.cardId]" class="service-input" inputmode="decimal" :disabled="busy" />
              </label>
              <label class="service-check"><input type="checkbox" v-model="intendedOffline[c.cardId]" :disabled="busy || !c.onlineEnabled" />关闭线上使用标志</label>
              <div class="service-actions"><button class="service-button service-button-primary" type="button" :disabled="busy || c.status !== 'ACTIVE'" @click="narrow(c)">确认保存限制</button></div>
            </div>
          </div>
          <CardControlPanel :token="token" :card="c" @updated="refresh" />
        </article>
      </div>
    </section>
    <section class="service-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>申请模拟银行卡</h4><p>使用自然语言描述申请需求。系统只创建待本人确认的模拟申请，不会开通真实支付能力。</p></div>
        <span class="service-status is-neutral">独立审批流程</span>
      </div>
      <label class="service-field">申请需求
        <textarea v-model="prompt" class="service-textarea" rows="3" :disabled="busy || flow?.status === 'WAITING_CARD_APPROVAL'" placeholder="例如：申请一张模拟虚拟银行卡" />
      </label>
      <div class="service-actions">
        <button class="service-button service-button-primary" type="button" :disabled="busy || !token || flow?.status === 'WAITING_CARD_APPROVAL'" @click="start">{{ busy ? '正在处理…' : '分析并创建待确认申请' }}</button>
        <button class="service-button service-button-quiet" type="button" :disabled="busy || flow?.status === 'WAITING_CARD_APPROVAL'" @click="clear">新申请</button>
      </div>
      <div v-if="flow" class="service-approval-card">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>申请处理结果</h4><p v-if="flow.details">{{ flow.details }}</p></div>
          <span class="service-status" :class="statusTone(flow.status)">{{ statusLabel(flow.status) }}</span>
        </div>
        <template v-if="flow.status === 'WAITING_CARD_APPROVAL'">
          <strong>待确认申请 #{{ flow.application?.applicationId }}</strong><p>仅创建一张模拟虚拟卡，不扣款、不产生真实卡片。请核对后本人审批。</p>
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
        <div class="service-panel-heading-copy"><h4>最近银行卡申请</h4><p>申请状态以 Java 银行服务返回为准。</p></div>
        <span class="service-section-caption">共 {{ applications.length }} 条</span>
      </div>
      <div v-if="!applications.length" class="service-empty">暂无银行卡申请记录。</div>
      <div v-else class="service-table-wrap">
        <table class="service-table">
          <thead><tr><th>申请编号</th><th>卡片类型</th><th>申请状态</th><th>操作</th></tr></thead>
          <tbody><tr v-for="a in applications" :key="a.applicationId">
            <td>#{{ a.applicationId }}</td><td>{{ a.cardType }}</td><td><span class="service-status" :class="statusTone(a.status)">{{ statusLabel(a.status) }}</span></td>
            <td><button v-if="a.status === 'PENDING_APPROVAL'" class="service-button service-button-danger" type="button" :disabled="busy" @click="cancelPending(a)">取消原申请</button><span v-else class="service-section-caption">—</span></td>
          </tr></tbody>
        </table>
      </div>
    </section>
  </section>
</template>
<style scoped>
.card-view { min-width:0; }
.card-account-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:17px; align-items:start; }
.card-account-card { min-width:0; padding:15px; border:1px solid #e4ebf3; border-radius:14px; background:#fbfcfe; }
.bank-card-visual { position:relative; display:grid; gap:17px; min-height:184px; overflow:hidden; padding:19px 20px 17px; border-radius:14px; color:#fff; background:radial-gradient(circle at 88% 12%,rgba(115,174,225,.28),transparent 32%),linear-gradient(135deg,#183c61 0%,#214e77 58%,#286b9d 100%); box-shadow:0 10px 22px rgba(26,65,101,.16); }
.bank-card-visual::after { content:""; position:absolute; width:180px; height:180px; right:-55px; bottom:-95px; border:1px solid rgba(255,255,255,.13); border-radius:50%; box-shadow:0 0 0 22px rgba(255,255,255,.035),0 0 0 44px rgba(255,255,255,.025); }
.bank-card-top,.bank-card-bottom { position:relative; z-index:1; display:flex; align-items:center; justify-content:space-between; gap:10px; }
.bank-card-brand { font-size:16px; font-weight:800; letter-spacing:.2px; }
.bank-card-kind { color:#c1d9ee; font-size:9px; font-weight:750; letter-spacing:1.4px; }
.bank-card-symbol { position:relative; z-index:1; color:rgba(255,255,255,.16); font-size:42px; line-height:1; font-weight:850; letter-spacing:-3px; }
.bank-card-id { position:relative; z-index:1; color:#e6f2fd; font-size:13px; font-weight:700; letter-spacing:.5px; overflow-wrap:anywhere; }
.bank-card-bottom { color:#c5d9eb; font-size:11px; }
.bank-card-bottom .service-status { color:#173d5e; background:#e8f6f0; }
.card-account-meta { display:grid; gap:14px; padding:16px 2px 3px; }
.card-limit-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
.card-limit-item { display:grid; gap:6px; padding:13px; border:1px solid #e6edf4; border-radius:10px; background:#fff; }
.card-limit-item span { color:#8496a9; font-size:11px; }
.card-limit-item strong { color:#244360; font-size:19px; font-weight:780; }
.card-online-state { display:flex; align-items:center; flex-wrap:wrap; gap:7px; color:#526b84; font-size:12px; }
.card-online-dot { width:8px; height:8px; border-radius:50%; background:#b7c3cf; }
.card-online-dot.enabled { background:#35a47f; box-shadow:0 0 0 3px #e6f5ef; }
.card-limit-editor { display:grid; gap:10px; padding:14px; border:1px solid #e4ebf3; border-radius:11px; background:#fff; }
.card-limit-editor .service-field { max-width:250px; }
@media (max-width:1050px) { .card-account-grid { grid-template-columns:1fr; } }
@media (max-width:760px) { .card-limit-grid { grid-template-columns:1fr 1fr; } }

/* One card should use the available workspace width; split its content internally. */
.card-account-grid { grid-template-columns: minmax(0, 1fr); }
.card-account-card {
  display: grid;
  grid-template-columns: minmax(260px, .9fr) minmax(320px, 1.1fr);
  align-items: start;
  gap: 18px;
  padding: 18px;
}
.bank-card-visual { min-height: 198px; }
.card-account-meta { align-content: start; padding: 0; }
.card-limit-editor .service-field { max-width: none; }
:deep(.card-control-panel) { grid-column: 1 / -1; }
@media (max-width: 900px) {
  .card-account-card { grid-template-columns: minmax(0, 1fr); }
  :deep(.card-control-panel) { grid-column: auto; }
}

</style>