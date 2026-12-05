<script setup>
import { ref, computed, watch } from 'vue'
const props=defineProps({token:{type:String,default:''}})
const base='/api/agent/birthday'
const life='/api/agent/life'
const events=ref([]),reserves=ref([]),products=ref([]),orders=ref([]),tasks=ref([])
const eventId=ref(''),reserveId=ref(''),productId=ref(''),quantity=ref(1)
const plan=ref(null),current=ref(null),requestKey=ref('')
const busy=ref(false),error=ref(''),notice=ref('')
const activeReserves=computed(()=>reserves.value.filter(r=>r.status==='ACTIVE' && String(r.eventId)===String(eventId.value)))
const selectedProduct=computed(()=>products.value.find(p=>String(p.productId)===String(productId.value)))
const amount=computed(()=>selectedProduct.value ? Number(selectedProduct.value.unitPrice)*Number(quantity.value||0):0)
const awaiting=computed(()=>current.value?.status==='WAITING_BIRTHDAY_CONFIRMATION')
const newKey=()=>`d17-${crypto.randomUUID().replaceAll('-','')}`
async function call(url,method='GET',body){
  if(!props.token)throw new Error('请先登录')
  const resp=await fetch(url,{method,headers:{Authorization:`Bearer ${props.token}`,'Content-Type':'application/json'},
    body:body===undefined?undefined:JSON.stringify(body)})
  const data=await resp.json().catch(()=>({}))
  if(!resp.ok)throw new Error(`请求 HTTP ${resp.status}。如结果不明，先查询 Java 原订单。`)
  return data
}
async function refresh(){
  if(!props.token)return
  busy.value=true;error.value=''
  try {
    const [e,r,p,o,t]=await Promise.all([
      call(life+'/events'),call(life+'/reservations'),call(base+'/products'),call(base+'/orders'),call(base+'/tasks')])
    events.value=e;reserves.value=r;products.value=p;orders.value=o;tasks.value=t
    if(!e.some(x=>String(x.eventId)===String(eventId.value)))eventId.value=e[0]?.eventId||''
    if(!products.value.some(x=>String(x.productId)===String(productId.value)))productId.value=products.value[0]?.productId||''
    if(!activeReserves.value.some(x=>String(x.reservationId)===String(reserveId.value)))reserveId.value=activeReserves.value[0]?.reservationId||''
  }catch(e){error.value=e.message}
  finally{busy.value=false}
}
watch(eventId,()=>{reserveId.value=activeReserves.value[0]?.reservationId||'';plan.value=null})
async function showPlan(){
  if(!eventId.value)return
  busy.value=true;error.value=''
  try{plan.value=await call(`${base}/plan/${eventId.value}`)}
  catch(e){error.value=e.message}
  finally{busy.value=false}
}
async function start(){
  if(busy.value||awaiting.value)return
  if(!eventId.value||!reserveId.value||!productId.value) {error.value='请先保存生日并设置有效预算预留';return}
  const count=Number(quantity.value)
  if(!Number.isInteger(count)||count<1||count>10){error.value='数量必须为1–10的整数';return}
  if(!window.confirm(`仅创建模拟采购待确认单：${selectedProduct.value?.productName} ×${count}，金额 ¥${amount.value.toFixed(2)}。不会支付。`))return
  if(!requestKey.value)requestKey.value=newKey()
  busy.value=true;error.value='';notice.value=''
  try{
    current.value=await call(base+'/start','POST',{eventId:Number(eventId.value),reservationId:Number(reserveId.value),
      productId:Number(productId.value),quantity:count,requestId:requestKey.value})
    if(!awaiting.value)requestKey.value=''
    notice.value='Java 已生成模拟订单，请核对原单后本人确认。'
    orders.value=await call(base+'/orders')
  }catch(e){error.value=e.message+' requestId 已保留，勿盲目重试。'}
  finally{busy.value=false}
}
async function decide(approved){
  if(busy.value||!awaiting.value)return
  if(approved&&!window.confirm('本人确认：仅模拟下单、无真实扣款配送；金额及商品已经核对？'))return
  busy.value=true;error.value=''
  try{
    const data=await call(base+'/resume','POST',{threadId:current.value.threadId,approved})
    current.value=data;requestKey.value=''
    notice.value=data.notice||''
    orders.value=await call(base+'/orders')
  }catch(e){error.value=e.message+' 请刷新订单历史核验原单，不要重复建单。'}
  finally{busy.value=false}
}
async function cancelOld(o){
  if(busy.value||o.status!=='PENDING_CONFIRM')return
  if(!window.confirm(`取消 Java 待确认订单 #${o.orderId}？`))return
  busy.value=true;error.value=''
  try{await call(`${base}/orders/${o.orderId}/cancel`,'POST',{});notice.value='原模拟订单已取消';orders.value=await call(base+'/orders');current.value=null;requestKey.value=''}
  catch(e){error.value=e.message}finally{busy.value=false}
}
async function reconcile(){
  busy.value=true;error.value=''
  try{const r=await call(base+'/tasks/reconcile','POST',{});notice.value=`生成 ${r.created} 条到期提醒，未进行采购`;tasks.value=await call(base+'/tasks')}
  catch(e){error.value=e.message}finally{busy.value=false}
}
async function done(t){
  if(!window.confirm('将此模拟提醒标记为已处理？不会下单。'))return
  busy.value=true;error.value=''
  try{await call(`${base}/tasks/${t.taskId}/done`,'POST',{});tasks.value=await call(base+'/tasks')}
  catch(e){error.value=e.message}finally{busy.value=false}
}
function clear(){if(busy.value||awaiting.value)return;current.value=null;requestKey.value='';error.value='';notice.value=''}
watch(()=>props.token,()=>{
  events.value=[];reserves.value=[];products.value=[];orders.value=[];tasks.value=[];
  plan.value=null;current.value=null;requestKey.value='';error.value='';notice.value=''
  if(props.token)refresh()
},{immediate:true})

function statusLabel(value) {
  const labels = {
    DONE: '已处理', PENDING: '待处理',
    SIMULATED_PLACED: '模拟订单已创建', PENDING_CONFIRM: '待本人确认',
    CANCELLED: '已取消', COMPLETED: '已完成',
    WAITING_BIRTHDAY_CONFIRMATION: '等待本人确认',
    REJECTED: '已拒绝', FAILED: '失败'
  }
  return labels[value] || value || '状态未知'
}
function statusTone(value) {
  if (['DONE', 'SIMULATED_PLACED', 'COMPLETED'].includes(value)) return 'is-success'
  if (['PENDING', 'PENDING_CONFIRM', 'WAITING_BIRTHDAY_CONFIRMATION'].includes(value)) return 'is-warning'
  if (['FAILED'].includes(value)) return 'is-danger'
  return 'is-neutral'
}
</script>
<template>
  <section class="service-view birthday-view" aria-label="生日礼物与模拟采购">
    <div class="service-toolbar">
      <div class="service-toolbar-copy"><span class="service-eyebrow">BIRTHDAY PROCUREMENT</span><p>关联已保存的生日和有效预算预留，准备模拟采购订单；不会发起真实支付、配送或扣款。</p></div>
      <div class="service-toolbar-actions"><button class="service-button" type="button" :disabled="busy" @click="refresh">{{ busy ? '正在刷新…' : '刷新业务数据' }}</button></div>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>
    <div class="birthday-step-grid">
      <section class="service-panel birthday-step-card">
        <div class="birthday-step-heading"><span class="birthday-step-number">01</span><div class="service-panel-heading-copy"><h4>选择生日与预算</h4><p>选择已保存事件，并关联该事件下有效的软预留。</p></div></div>
        <div class="birthday-fields">
          <label class="service-field">生日事件
            <select v-model="eventId" class="service-select" :disabled="busy || awaiting">
              <option value="">请选择生日事件</option><option v-for="e in events" :key="e.eventId" :value="e.eventId">{{ e.personLabel }}（{{ e.month }}月{{ e.day }}日）</option>
            </select>
          </label>
          <label class="service-field">有效预算预留
            <select v-model="reserveId" class="service-select" :disabled="busy || awaiting">
              <option value="">请选择有效预留</option><option v-for="r in activeReserves" :key="r.reservationId" :value="r.reservationId">#{{ r.reservationId }} · ¥{{ r.amount }}</option>
            </select>
          </label>
        </div>
        <div class="service-actions"><button class="service-button" type="button" :disabled="busy || !eventId" @click="showPlan">查看跨场景采购计划</button></div>
        <div v-if="plan" class="birthday-plan-summary">
          <div><span>下一次生日</span><strong>{{ plan.birthdayDate }}</strong></div><div><span>生日前提醒</span><strong>{{ plan.reminderDate }}</strong></div><div><span>预算预留</span><strong>¥{{ plan.reservedAmount }}</strong></div>
          <p>{{ plan.notice }}</p>
        </div>
        <div v-else-if="!events.length" class="service-empty">请先在生日记忆与预算中保存生日事件。</div>
      </section>
      <section class="service-panel birthday-step-card">
        <div class="birthday-step-heading"><span class="birthday-step-number">02</span><div class="service-panel-heading-copy"><h4>选择商品与数量</h4><p>选择演示商品，系统按商品单价和数量计算模拟订单金额。</p></div></div>
        <div class="birthday-fields">
          <label class="service-field">模拟商品
            <select v-model="productId" class="service-select" :disabled="busy || awaiting">
              <option value="">请选择商品</option><option v-for="p in products" :key="p.productId" :value="p.productId" :disabled="!p.available">{{ p.merchantName }} · {{ p.productName }} · ¥{{ p.unitPrice }}</option>
            </select>
          </label>
          <label class="service-field birthday-quantity-field">数量
            <input v-model.number="quantity" class="service-input" type="number" min="1" max="10" step="1" :disabled="busy || awaiting" />
          </label>
        </div>
        <div v-if="selectedProduct" class="birthday-product-summary">
          <div><span>{{ selectedProduct.merchantName }}</span><strong>{{ selectedProduct.productName }}</strong></div><div><span>商品单价</span><strong>¥{{ selectedProduct.unitPrice }}</strong></div>
        </div>
        <div class="birthday-order-total"><span>模拟订单金额</span><strong>¥{{ amount.toFixed(2) }}</strong></div>
        <div class="service-actions">
          <button class="service-button service-button-primary" type="button" :disabled="busy || awaiting || !reserveId || !productId" @click="start">{{ busy ? '正在准备…' : '准备模拟采购待确认单' }}</button>
          <button class="service-button service-button-quiet" type="button" :disabled="busy || awaiting" @click="clear">新请求</button>
        </div>
      </section>
    </div>
    <section v-if="current" class="service-panel birthday-current-order">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy"><h4>模拟采购订单确认</h4><p>订单由 Java 创建，只有本人确认后才会进入对应的模拟订单状态。</p></div>
        <span class="service-status" :class="statusTone(current.status)">{{ statusLabel(current.status) }}</span>
      </div>
      <div v-if="current.order" class="birthday-order-detail">
        <div><span>原订单编号</span><strong>#{{ current.order.orderId }}</strong></div><div><span>订单金额</span><strong>¥{{ current.order.amount }}</strong></div><div><span>订单状态</span><strong>{{ statusLabel(current.order.status) }}</strong></div>
      </div>
      <p v-if="current.notice || current.details" class="service-section-caption">{{ current.notice || current.details }}</p>
      <div v-if="awaiting" class="service-approval-card">
        <strong>请核对商品、数量、金额和预算关联后再确认。</strong><p>本人确认只会推进模拟采购流程，不会支付、扣款或安排真实配送。</p>
        <div class="service-actions"><button class="service-button service-button-primary" type="button" :disabled="busy" @click="decide(true)">本人确认模拟采购</button><button class="service-button service-button-danger" type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button></div>
      </div>
    </section>
    <div class="service-two-column birthday-history-grid">
      <section class="service-panel">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>到期提醒</h4><p>只创建待办任务，不会自动采购或扣款。</p></div>
          <span class="service-section-caption">{{ tasks.length }} 条提醒</span>
        </div>
        <div class="service-actions birthday-reconcile-action"><button class="service-button" type="button" :disabled="busy" @click="reconcile">按今天日期同步到期任务</button></div>
        <div v-if="!tasks.length" class="service-empty">暂无到期提醒。系统按生日日期生成待办，不会自动采购。</div>
        <div v-else class="birthday-record-list">
          <div v-for="t in tasks" :key="t.taskId" class="birthday-record">
            <div class="birthday-record-copy"><strong>{{ t.personLabel }}的生日提醒</strong><span>#{{ t.taskId }} · {{ t.dueDate }}</span></div>
            <div class="birthday-record-actions"><span class="service-status" :class="statusTone(t.status)">{{ statusLabel(t.status) }}</span><button v-if="t.status === 'PENDING'" class="service-button" type="button" :disabled="busy" @click="done(t)">标记已处理</button></div>
          </div>
        </div>
      </section>
      <section class="service-panel">
        <div class="service-panel-heading">
          <div class="service-panel-heading-copy"><h4>模拟订单历史</h4><p>展示 Java 返回的采购订单状态，不代表真实购买。</p></div>
          <span class="service-section-caption">{{ orders.length }} 笔订单</span>
        </div>
        <div v-if="!orders.length" class="service-empty">暂无模拟采购订单。</div>
        <div v-else class="birthday-record-list">
          <div v-for="o in orders" :key="o.orderId" class="birthday-record">
            <div class="birthday-record-copy"><strong>商品 #{{ o.productId }} · ¥{{ o.amount }}</strong><span>订单 #{{ o.orderId }}</span></div>
            <div class="birthday-record-actions"><span class="service-status" :class="statusTone(o.status)">{{ statusLabel(o.status) }}</span><button v-if="o.status === 'PENDING_CONFIRM'" class="service-button service-button-danger" type="button" :disabled="busy" @click="cancelOld(o)">取消原单</button></div>
          </div>
        </div>
      </section>
    </div>
  </section>
</template>
<style scoped>
.birthday-view { min-width:0; }
.birthday-step-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:17px; align-items:stretch; }
.birthday-step-card { display:flex; flex-direction:column; gap:17px; }
.birthday-step-heading { display:flex; align-items:flex-start; gap:13px; }
.birthday-step-number { width:39px; height:39px; flex:0 0 39px; display:grid; place-items:center; border-radius:12px; color:#286fae; background:#eaf3fc; font-size:13px; font-weight:850; letter-spacing:.4px; }
.birthday-step-heading .service-panel-heading-copy { padding-top:1px; }
.birthday-fields { display:grid; gap:13px; }
.birthday-quantity-field { max-width:150px; }
.birthday-product-summary { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 14px; border:1px solid #e5edf4; border-radius:10px; background:#f9fbfd; }
.birthday-product-summary>div { display:grid; gap:5px; }
.birthday-product-summary span,.birthday-plan-summary span,.birthday-order-detail span { color:#8a9bac; font-size:11px; }
.birthday-product-summary strong { color:#294865; font-size:14px; }
.birthday-order-total { display:flex; align-items:center; justify-content:space-between; gap:10px; padding:14px 15px; border-radius:10px; background:#f0f6fc; }
.birthday-order-total span { color:#627d97; font-size:13px; font-weight:650; }
.birthday-order-total strong { color:#1d5f98; font-size:23px; font-weight:800; }
.birthday-plan-summary { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:11px; padding:13px; border:1px solid #dce9f3; border-radius:10px; background:#f8fbfe; }
.birthday-plan-summary>div { display:grid; gap:5px; }
.birthday-plan-summary strong { color:#2b4c6b; font-size:13px; }
.birthday-plan-summary p { grid-column:1/-1; margin:0; color:#788da2; font-size:12px; line-height:1.65; }
.birthday-current-order { border-color:#eadbbf; background:linear-gradient(135deg,#fff 0%,#fffcf6 100%); }
.birthday-order-detail { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:11px; }
.birthday-order-detail>div { display:grid; gap:6px; padding:12px; border:1px solid #eee5d7; border-radius:9px; background:rgba(255,255,255,.8); }
.birthday-order-detail strong { color:#594c37; font-size:15px; }
.birthday-history-grid { align-items:stretch; }
.birthday-record-list { display:grid; gap:9px; margin-top:12px; }
.birthday-record { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 13px; border:1px solid #e7edf3; border-radius:10px; background:#fbfcfe; }
.birthday-record-copy { display:grid; gap:5px; min-width:0; }
.birthday-record-copy strong { color:#2b4662; font-size:13px; }
.birthday-record-copy span { color:#8a9bad; font-size:11px; }
.birthday-record-actions { display:flex; align-items:center; justify-content:flex-end; flex-wrap:wrap; gap:8px; }
.birthday-reconcile-action { margin-top:-3px; }
@media (max-width:900px) { .birthday-step-grid,.birthday-history-grid { grid-template-columns:1fr; } }
@media (max-width:600px) { .birthday-order-detail { grid-template-columns:1fr; } .birthday-record { align-items:flex-start; flex-direction:column; } .birthday-record-actions { justify-content:flex-start; } .birthday-plan-summary { grid-template-columns:1fr; } }
</style>