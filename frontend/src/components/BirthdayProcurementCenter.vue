<script setup>
import { ref, computed, watch } from 'vue'
const props=defineProps({token:{type:String,default:''}})
const base='/api/agent/birthday'
const life='/api/agent/life'
const events=ref([]),reserves=ref([]),products=ref([]),orders=ref([]),tasks=ref([])
const eventId=ref(''),reserveId=ref(''),productId=ref(''),quantity=ref(1)
const plan=ref(null),current=ref(null),requestKey=ref('')
const busy=ref(false),error=ref(''),notice=ref('')
const activeReserves = computed(() =>
  reserves.value.filter(reserve => reserve.status === 'ACTIVE' && String(reserve.eventId) === String(eventId.value)),
)
const selectedReservation = computed(() =>
  activeReserves.value.find(reserve => String(reserve.reservationId) === String(reserveId.value)) || null,
)
const selectedProduct = computed(() =>
  products.value.find(product => String(product.productId) === String(productId.value)) || null,
)
const quantityValid = computed(() =>
  Number.isInteger(Number(quantity.value)) && Number(quantity.value) >= 1 && Number(quantity.value) <= 10,
)
const amount = computed(() => {
  const price = Number(selectedProduct.value?.unitPrice)
  const count = Number(quantity.value)
  if (!Number.isFinite(price) || !Number.isFinite(count) || count < 0) return 0
  return Math.round((price * count + Number.EPSILON) * 100) / 100
})
const budgetSufficient = computed(() =>
  Boolean(selectedReservation.value) && amount.value <= Number(selectedReservation.value.amount),
)
const estimatedRemaining = computed(() =>
  selectedReservation.value ? Number(selectedReservation.value.amount) - amount.value : 0,
)
const awaiting = computed(() => current.value?.status === 'WAITING_BIRTHDAY_CONFIRMATION')
const canStart = computed(() =>
  !busy.value && !awaiting.value && Boolean(eventId.value) &&
  Boolean(selectedReservation.value) && Boolean(selectedProduct.value?.available) &&
  quantityValid.value && budgetSufficient.value,
)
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
async function start() {
  if (!eventId.value || !selectedReservation.value || !selectedProduct.value) {
    error.value = '请先选择生日事件、该事件下的有效预算预留和演示商品。'
    return
  }
  if (!selectedProduct.value.available) {
    error.value = '当前演示商品不可用，请选择其他商品。'
    return
  }
  if (!quantityValid.value) {
    error.value = '数量必须为 1–10 的整数。'
    return
  }
  if (!budgetSufficient.value) {
    error.value = '模拟订单金额超过当前有效预算预留，请调整数量或选择其他预留。'
    return
  }
  if (busy.value || awaiting.value) return

  const count = Number(quantity.value)
  if (!window.confirm('仅创建模拟采购待确认单：' + selectedProduct.value.productName +
    ' ×' + count + '，金额 ¥' + amount.value.toFixed(2) + '。不会支付。')) return

  if (!requestKey.value) requestKey.value = newKey()
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    current.value = await call(base + '/start', 'POST', {
      eventId: Number(eventId.value),
      reservationId: Number(reserveId.value),
      productId: Number(productId.value),
      quantity: count,
      requestId: requestKey.value,
    })
    if (!awaiting.value) requestKey.value = ''
    notice.value = 'Java 已生成模拟订单，请核对原单后本人确认。'
    orders.value = await call(base + '/orders')
  } catch (e) {
    error.value = e.message + ' requestId 已保留，勿盲目重试。'
  } finally {
    busy.value = false
  }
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
      <div class="service-toolbar-copy">
        <span class="service-eyebrow">BIRTHDAY PROCUREMENT</span>
        <p>关联已保存的生日和有效预算预留，准备模拟采购订单；不会发起真实支付、配送或扣款。</p>
      </div>
      <button class="service-button" type="button" :disabled="busy" @click="refresh">{{ busy ? '正在刷新…' : '刷新业务数据' }}</button>
    </div>
    <p v-if="error" class="service-alert" role="alert">{{ error }}</p>
    <p v-if="notice" class="service-notice" role="status">{{ notice }}</p>

    <section class="service-panel birthday-plan-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>01 · 选择生日与预算</h4>
          <p>先确定生日事件，再选择该事件下仍然有效的软预算预留。</p>
        </div>
        <span class="service-section-caption">采购计划</span>
      </div>
      <div class="birthday-plan-fields">
        <label class="service-field">生日事件
          <select v-model="eventId" class="service-select" :disabled="busy || awaiting">
            <option value="">请选择生日事件</option>
            <option v-for="event in events" :key="event.eventId" :value="event.eventId">{{ event.personLabel }}（{{ event.month }}月{{ event.day }}日）</option>
          </select>
        </label>
        <label class="service-field">有效预算预留
          <select v-model="reserveId" class="service-select" :disabled="busy || awaiting || !eventId">
            <option value="">请选择有效预留</option>
            <option v-for="reserve in activeReserves" :key="reserve.reservationId" :value="reserve.reservationId">#{{ reserve.reservationId }} · ¥{{ reserve.amount }}</option>
          </select>
        </label>
        <button class="service-button birthday-plan-action" type="button" :disabled="busy || !eventId" @click="showPlan">查看跨场景采购计划</button>
      </div>
      <div v-if="plan" class="birthday-plan-summary">
        <div><span>下一次生日</span><strong>{{ plan.birthdayDate }}</strong></div>
        <div><span>生日前提醒</span><strong>{{ plan.reminderDate }}</strong></div>
        <div><span>计划预留金额</span><strong>¥{{ plan.reservedAmount }}</strong></div>
        <p>{{ plan.notice }}</p>
      </div>
      <div v-else-if="!events.length" class="service-empty">请先在“生日记忆与预算”中保存生日事件。</div>
      <p v-if="eventId && !activeReserves.length" class="birthday-inline-hint">该生日事件目前没有有效预算预留，请先到“生日记忆与预算”创建预留。</p>
    </section>

    <section class="service-panel birthday-purchase-panel">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>02 · 选择礼物与模拟订单</h4>
          <p>商品价格和数量用于计算模拟订单金额；提交前会检查预算覆盖情况。</p>
        </div>
        <span class="service-status is-neutral">模拟商品</span>
      </div>
      <div class="birthday-purchase-grid">
        <div class="birthday-product-config">
          <label class="service-field">选择演示商品
            <select v-model="productId" class="service-select" :disabled="busy || awaiting">
              <option value="">请选择商品</option>
              <option v-for="product in products" :key="product.productId" :value="product.productId" :disabled="!product.available">{{ product.productName }}</option>
            </select>
          </label>
          <div v-if="selectedProduct" class="birthday-product-card">
            <div class="birthday-product-mark" aria-hidden="true">✦</div>
            <div class="birthday-product-copy">
              <span>{{ selectedProduct.merchantName }}</span>
              <strong>{{ selectedProduct.productName }}</strong>
              <small>商品编号 #{{ selectedProduct.productId }}</small>
            </div>
            <span class="service-status" :class="selectedProduct.available ? 'is-success' : 'is-neutral'">{{ selectedProduct.available ? '可选' : '暂不可用' }}</span>
          </div>
          <div v-else class="birthday-product-placeholder">选择商品后，这里会显示商品和商家信息。</div>
          <label class="service-field birthday-quantity-field">购买数量（1–10）
            <input v-model.number="quantity" class="service-input" type="number" min="1" max="10" step="1" :disabled="busy || awaiting" />
          </label>
          <p v-if="!quantityValid" class="birthday-inline-warning">数量必须为 1–10 的整数。</p>
        </div>

        <aside class="birthday-order-summary" aria-label="模拟订单金额摘要">
          <div class="birthday-order-total"><span>模拟订单金额</span><strong>¥{{ amount.toFixed(2) }}</strong></div>
          <div class="birthday-summary-lines">
            <div><span>商品单价</span><strong>{{ selectedProduct ? '¥' + Number(selectedProduct.unitPrice).toFixed(2) : '—' }}</strong></div>
            <div><span>购买数量</span><strong>{{ quantityValid ? quantity : '—' }}</strong></div>
            <div><span>有效预算预留</span><strong>{{ selectedReservation ? '¥' + Number(selectedReservation.amount).toFixed(2) : '—' }}</strong></div>
            <div v-if="selectedReservation">
              <span>{{ budgetSufficient ? '预估剩余预留' : '超出预算预留' }}</span>
              <strong :class="budgetSufficient ? 'is-positive' : 'is-negative'">
                {{ budgetSufficient ? '¥' + estimatedRemaining.toFixed(2) : '¥' + Math.abs(estimatedRemaining).toFixed(2) }}
              </strong>
            </div>
          </div>
          <p v-if="selectedReservation" class="birthday-budget-note">剩余金额仅为本次页面估算，不会自动扣减或改变软预留；实际状态以 Java 返回为准。</p>
          <p v-else class="birthday-budget-note">请先选择该生日事件下的有效预算预留。</p>
          <p v-if="selectedReservation && !budgetSufficient" class="birthday-inline-warning">当前模拟订单金额超过有效预留，请减少数量或调整预算。</p>
        </aside>
      </div>
      <div class="service-actions birthday-purchase-actions">
        <button class="service-button service-button-primary" type="button" :disabled="!canStart" @click="start">{{ busy ? '正在准备…' : '准备模拟采购待确认单' }}</button>
        <button class="service-button service-button-quiet" type="button" :disabled="busy || awaiting" @click="clear">新请求</button>
      </div>
      <p class="birthday-safety-note">仅创建模拟订单，不会发起真实支付、扣款或配送；本人确认仍然是独立步骤。</p>
    </section>

    <section v-if="current" class="service-panel birthday-current-order">
      <div class="service-panel-heading">
        <div class="service-panel-heading-copy">
          <h4>模拟采购订单确认</h4>
          <p>订单由 Java 创建，只有本人确认后才会进入对应的模拟订单状态。</p>
        </div>
        <span class="service-status" :class="statusTone(current.status)">{{ statusLabel(current.status) }}</span>
      </div>
      <div v-if="current.order" class="birthday-order-detail">
        <div><span>原订单编号</span><strong>#{{ current.order.orderId }}</strong></div>
        <div><span>订单金额</span><strong>¥{{ current.order.amount }}</strong></div>
        <div><span>订单状态</span><strong>{{ statusLabel(current.order.status) }}</strong></div>
      </div>
      <p v-if="current.notice || current.details" class="service-section-caption">{{ current.notice || current.details }}</p>
      <div v-if="awaiting" class="service-approval-card">
        <strong>请核对商品、数量、金额和预算关联后再确认。</strong>
        <p>本人确认只会推进模拟采购流程，不会支付、扣款或安排真实配送。</p>
        <div class="service-actions">
          <button class="service-button service-button-primary" type="button" :disabled="busy" @click="decide(true)">本人确认模拟采购</button>
          <button class="service-button service-button-danger" type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button>
        </div>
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
          <div v-for="task in tasks" :key="task.taskId" class="birthday-record">
            <div class="birthday-record-copy"><strong>{{ task.personLabel }}的生日提醒</strong><span>#{{ task.taskId }} · {{ task.dueDate }}</span></div>
            <div class="birthday-record-actions">
              <span class="service-status" :class="statusTone(task.status)">{{ statusLabel(task.status) }}</span>
              <button v-if="task.status === 'PENDING'" class="service-button" type="button" :disabled="busy" @click="done(task)">标记已处理</button>
            </div>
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
          <div v-for="order in orders" :key="order.orderId" class="birthday-record">
            <div class="birthday-record-copy"><strong>商品 #{{ order.productId }} · ¥{{ order.amount }}</strong><span>订单 #{{ order.orderId }}</span></div>
            <div class="birthday-record-actions">
              <span class="service-status" :class="statusTone(order.status)">{{ statusLabel(order.status) }}</span>
              <button v-if="order.status === 'PENDING_CONFIRM'" class="service-button service-button-danger" type="button" :disabled="busy" @click="cancelOld(order)">取消原单</button>
            </div>
          </div>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.birthday-view,.birthday-plan-panel,.birthday-purchase-panel { min-width: 0; }
.birthday-plan-fields { display:grid; grid-template-columns:minmax(220px,1fr) minmax(220px,1fr) auto; align-items:end; gap:15px; }
.birthday-plan-action { white-space:nowrap; }
.birthday-plan-summary { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:16px; padding:15px; border:1px solid #dce8f2; border-radius:11px; background:#f7faff; }
.birthday-plan-summary>div { display:grid; gap:6px; }
.birthday-plan-summary span,.birthday-order-detail span { color:#526b83; font-size:13px; }
.birthday-plan-summary strong { color:#244967; font-size:17px; font-weight:750; }
.birthday-plan-summary p { grid-column:1/-1; margin:0; color:#526b83; font-size:14px; line-height:1.65; }
.birthday-inline-hint { margin:12px 0 0; color:#526b83; font-size:14px; line-height:1.65; }
.birthday-purchase-grid { display:grid; grid-template-columns:minmax(0,1.15fr) minmax(300px,.85fr); align-items:start; gap:18px; }
.birthday-product-config { display:grid; align-content:start; gap:15px; min-width:0; }
.birthday-product-card { display:flex; align-items:center; gap:13px; min-width:0; padding:16px; border:1px solid #e1e9f1; border-radius:12px; background:#fbfcfe; }
.birthday-product-mark { display:grid; width:44px; height:44px; flex:0 0 44px; place-items:center; border-radius:12px; color:#3475a9; background:#eaf3fb; font-size:22px; }
.birthday-product-copy { display:grid; flex:1; gap:4px; min-width:0; }
.birthday-product-copy span { color:#526b83; font-size:13px; }
.birthday-product-copy strong { color:#203e5b; font-size:17px; }
.birthday-product-copy small { color:#60778d; font-size:13px; }
.birthday-product-placeholder { display:grid; min-height:78px; place-items:center; padding:15px; border:1px dashed #cbd8e5; border-radius:11px; color:#60778d; background:#fafcfe; font-size:14px; text-align:center; }
.birthday-quantity-field { max-width:180px; }
.birthday-order-summary { display:grid; gap:14px; padding:18px; border:1px solid #dce7f1; border-radius:13px; background:#f7faff; }
.birthday-order-total { display:grid; gap:6px; padding-bottom:13px; border-bottom:1px solid #dce7f1; }
.birthday-order-total span { color:#526b83; font-size:14px; font-weight:650; }
.birthday-order-total strong { color:#1c5d93; font-size:30px; font-weight:820; line-height:1.2; font-variant-numeric:tabular-nums; }
.birthday-summary-lines { display:grid; gap:11px; }
.birthday-summary-lines>div { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.birthday-summary-lines span { color:#526b83; font-size:14px; }
.birthday-summary-lines strong { color:#294763; font-size:15px; font-weight:700; font-variant-numeric:tabular-nums; }
.birthday-summary-lines strong.is-positive { color:#187653; }
.birthday-summary-lines strong.is-negative { color:#ad4545; }
.birthday-budget-note { margin:0; color:#526b83; font-size:13px; line-height:1.65; }
.birthday-inline-warning { margin:0; color:#a13f3f; font-size:14px; line-height:1.6; }
.birthday-purchase-actions { margin-top:18px; }
.birthday-safety-note { margin:10px 0 0; color:#526b83; font-size:13px; line-height:1.6; }
.birthday-current-order { border-color:#eadbbf; background:linear-gradient(135deg,#fff 0%,#fffcf6 100%); }
.birthday-order-detail { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:11px; }
.birthday-order-detail>div { display:grid; gap:6px; padding:13px; border:1px solid #eee5d7; border-radius:9px; background:rgba(255,255,255,.8); }
.birthday-order-detail strong { color:#594c37; font-size:16px; }
.birthday-history-grid { align-items:start; }
.birthday-record-list { display:grid; gap:9px; margin-top:12px; }
.birthday-record { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:13px 14px; border:1px solid #e2eaf2; border-radius:10px; background:#fbfcfe; }
.birthday-record-copy { display:grid; gap:5px; min-width:0; }
.birthday-record-copy strong { color:#294763; font-size:14px; }
.birthday-record-copy span { color:#526b83; font-size:13px; }
.birthday-record-actions { display:flex; align-items:center; justify-content:flex-end; flex-wrap:wrap; gap:9px; }
.birthday-reconcile-action { margin-top:-3px; }
@media(max-width:900px) {
  .birthday-plan-fields { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .birthday-plan-action { grid-column:1/-1; justify-self:start; }
  .birthday-purchase-grid { grid-template-columns:minmax(0,1fr); }
}
@media(max-width:600px) {
  .birthday-plan-fields,.birthday-plan-summary,.birthday-order-detail { grid-template-columns:minmax(0,1fr); }
  .birthday-plan-summary p { grid-column:auto; }
  .birthday-record { align-items:flex-start; flex-direction:column; }
  .birthday-record-actions { justify-content:flex-start; }
  .birthday-quantity-field { max-width:none; }
}
</style>