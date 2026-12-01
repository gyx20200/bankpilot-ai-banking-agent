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
  if(!eventId.value||!reserveId.value||!productId.value) {error.value='先在D16保存生日并预留预算';return}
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
</script>
<template>
<section class="birthday" aria-label="D17模拟生日采购">
  <h3>D17 · 生日礼物计划与模拟采购</h3>
  <p>模拟鲜花/蛋糕订单不会发起真实支付、配送或扣款；D16预算仍是软预留，不会被本功能自动扣减。</p>
  <button type="button" :disabled="busy" @click="refresh">刷新生日、预留、商品及原订单</button>
  <p v-if="error" role="alert" class="error">{{error}}</p><p v-if="notice">{{notice}}</p>
  <div class="panel">
    <h4>① 选择已保存的生日与预算</h4>
    <label>生日事件
      <select v-model="eventId" :disabled="busy||awaiting"><option value="">请选择</option>
        <option v-for="e in events" :key="e.eventId" :value="e.eventId">#{{e.eventId}} {{e.personLabel}}（{{e.month}}月{{e.day}}日）</option>
      </select>
    </label>
    <label>有效软预留
      <select v-model="reserveId" :disabled="busy||awaiting"><option value="">请选择</option>
        <option v-for="r in activeReserves" :key="r.reservationId" :value="r.reservationId">#{{r.reservationId}} ¥{{r.amount}}</option>
      </select>
    </label>
    <button type="button" :disabled="busy||!eventId" @click="showPlan">查看跨场景采购计划</button>
    <div v-if="plan" class="subpanel">
      <p>下一次生日：{{plan.birthdayDate}}；生日前两天：{{plan.reminderDate}}</p>
      <p>软预留 ¥{{plan.reservedAmount}}，已由待确认/成功模拟订单占用 ¥{{plan.allocatedToSimulatedOrders}}</p>
      <p>{{plan.notice}}</p>
    </div>
  </div>
  <div class="panel">
    <h4>② 选择模拟鲜花/蛋糕并准备订单</h4>
    <label>商品
      <select v-model="productId" :disabled="busy||awaiting"><option value="">请选择</option>
        <option v-for="p in products" :key="p.productId" :value="p.productId" :disabled="!p.available">
          {{p.merchantName}} · {{p.productName}} ¥{{p.unitPrice}}
        </option>
      </select>
    </label>
    <label>数量 <input v-model.number="quantity" type="number" min="1" max="10" step="1" :disabled="busy||awaiting"/></label>
    <p>演示订单金额：<strong>¥{{amount.toFixed(2)}}</strong></p>
    <button type="button" :disabled="busy||awaiting||!reserveId" @click="start">准备模拟采购待确认单</button>
    <button type="button" :disabled="busy||awaiting" @click="clear">新请求</button>
    <div v-if="current" class="subpanel">
      <strong>工作流：{{current.status}}</strong>
      <p v-if="current.order">Java 原订单 #{{current.order.orderId}}，¥{{current.order.amount}}，状态 {{current.order.status}}</p>
      <div v-if="awaiting" class="buttons">
        <button type="button" :disabled="busy" @click="decide(true)">本人确认模拟采购</button>
        <button type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button>
      </div>
    </div>
  </div>
  <div class="panel">
    <h4>③ 到期提醒（仅创建待办，不自动采购）</h4>
    <button type="button" :disabled="busy" @click="reconcile">按今天日期同步到期任务</button>
    <p v-if="!tasks.length">尚无到期提醒；生日前两天才触发。可用单元测试模拟指定日期。</p>
    <div v-for="t in tasks" :key="t.taskId" class="line">
      #{{t.taskId}} · {{t.personLabel}} · {{t.dueDate}} 提醒 · {{t.status}}
      <button v-if="t.status==='PENDING'" :disabled="busy" @click="done(t)">标记已处理</button>
    </div>
  </div>
  <div class="panel">
    <h4>④ Java 模拟订单历史</h4>
    <p v-if="!orders.length">暂无采购订单</p>
    <div v-for="o in orders" :key="o.orderId" class="line">
      #{{o.orderId}} · 商品 #{{o.productId}} · ¥{{o.amount}} · {{o.status}}
      <button v-if="o.status==='PENDING_CONFIRM'" :disabled="busy" @click="cancelOld(o)">取消原单</button>
    </div>
  </div>
</section>
</template>
<style scoped>
.birthday{border:1px solid #d6dfe9;border-radius:12px;padding:16px;margin:12px 0;display:grid;gap:12px}
.panel{border:1px solid #e2e8f0;border-radius:8px;padding:12px;display:grid;gap:10px}
.subpanel{border:1px solid #d2dfed;border-radius:8px;padding:10px;background:#f7fbff;color:#1e293b}
label{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
select,input{font:inherit;max-width:100%;padding:5px}
input{width:80px}button{padding:6px 10px;justify-self:start;cursor:pointer}
.line{border-top:1px solid #e2e8f0;padding-top:8px}.buttons{display:flex;gap:8px}.error{color:#b42318}
</style>
