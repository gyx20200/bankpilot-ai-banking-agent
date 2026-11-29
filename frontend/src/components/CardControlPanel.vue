<script setup>
import {ref,watch} from 'vue'
const props=defineProps({token:{type:String,default:''},card:{type:Object,required:true}})
const emit=defineEmits(['updated'])
const base='/api/agent/card-controls'
const message=ref('锁定我的模拟卡')
const newLimit=ref('500')
const current=ref(null),recent=ref([]),otp=ref('')
const busy=ref(false),error=ref(''),notice=ref(''),stableKey=ref('')
function key(){return crypto.randomUUID().replaceAll('-','')}
async function call(path,method='GET',payload){
  if(!props.token)throw new Error('请先登录')
  const resp=await fetch(base+path,{method,
    headers:{'Authorization':`Bearer ${props.token}`,'Content-Type':'application/json'},
    body:payload===undefined?undefined:JSON.stringify(payload)})
  const body=await resp.json().catch(()=>({}))
  if(!resp.ok)throw new Error(`D15 银行请求 HTTP ${resp.status}；若结果不明请查询原请求。`)
  return body
}
function setPhrase(action){
  if(current.value?.status==='WAITING_CARD_CONTROL_APPROVAL')return
  if(action==='LOCK')message.value='锁定我的模拟卡'
  if(action==='UNLOCK')message.value='解锁我的模拟卡'
  if(action==='REPORT_LOST')message.value='挂失我的模拟卡'
  if(action==='LIMIT_INCREASE')message.value=`将我的模拟卡单笔限制提高到${newLimit.value}元`
}
async function refresh(){
  if(!props.token||!props.card?.cardId)return
  try{recent.value=await call(`/${props.card.cardId}/requests`)}
  catch(e){error.value=e.message}
}
async function start(){
  if(busy.value||current.value?.status==='WAITING_CARD_CONTROL_APPROVAL')return
  const msg=message.value.trim()
  if(msg.includes('挂失')&&!window.confirm('模拟挂失为终态：D15 不支持撤销挂失或重新发卡。确定继续建单？'))return
  if(!stableKey.value)stableKey.value=key()
  busy.value=true;error.value='';notice.value=''
  try{
    current.value=await call('/start','POST',{message:msg,requestId:stableKey.value})
    if(current.value.status!=='WAITING_CARD_CONTROL_APPROVAL')stableKey.value=''
    await refresh()
  }catch(e){error.value=e.message+'；原请求编号未重置，请先刷新 Java 请求列表。'}
  finally{busy.value=false}
}
async function decide(approved){
  if(busy.value||current.value?.status!=='WAITING_CARD_CONTROL_APPROVAL')return
  if(approved&&!window.confirm('请核对卡片状态、申请动作及金额后确认。Java 才能修改卡片配置。'))return
  busy.value=true;error.value='';notice.value=''
  try{
    const result=await call('/resume','POST',{threadId:current.value.threadId,
                 approved,otpCode:otp.value||null})
    current.value={...current.value,...result}
    if(result.status!=='OTP_RETRY'){
      otp.value='';stableKey.value='';emit('updated')
    }
    notice.value=result.details||result.request?.result||''
    await refresh()
  }catch(e){error.value=e.message+' 如结果不确定，请先查询 Java 原请求。'}
  finally{busy.value=false}
}
async function debugOtp(){
  const r=current.value?.request
  if(!r||!r.otpRequired)return
  busy.value=true;error.value=''
  try{
    const data=await call(`/${props.card.cardId}/requests/${r.controlId}/demo-otp`)
    otp.value=data.otp
    notice.value='已取得本地演示 OTP；同一页面获取的验证码不是真正双因素认证。'
  }catch(e){error.value=e.message+'，检查 Java 本地演示 OTP 配置。'}
  finally{busy.value=false}
}
async function cancelOld(r){
  if(busy.value||!r.status.startsWith('PENDING_'))return
  if(!window.confirm(`取消 Java 原请求 #${r.controlId}？`))return
  busy.value=true;error.value=''
  try{await call(`/${props.card.cardId}/requests/${r.controlId}/cancel`,'POST');
    current.value=null;stableKey.value='';otp.value='';await refresh();emit('updated')}
  catch(e){error.value=e.message}finally{busy.value=false}
}
function clear(){
  if(current.value?.status==='WAITING_CARD_CONTROL_APPROVAL')return
  current.value=null;otp.value='';stableKey.value='';error.value='';notice.value=''
}
watch(()=>[props.token,props.card?.cardId],()=>{
  recent.value=[];current.value=null;otp.value='';stableKey.value='';error.value='';notice.value=''
  if(props.token)refresh()
},{immediate:true})
</script>
<template>
  <section class="d15" aria-label="D15 模拟卡控制">
    <h4>D15 卡片控制（仅模拟）</h4>
    <p>锁卡/解锁/挂失仅修改模拟状态；提高单笔限制不得超过每日参考上限。不会发起真实支付。</p>
    <div class="actions">
      <button type="button" :disabled="busy||card.status!=='ACTIVE'" @click="setPhrase('LOCK')">锁定</button>
      <button type="button" :disabled="busy||card.status!=='LOCKED'" @click="setPhrase('UNLOCK')">解锁</button>
      <button type="button" :disabled="busy||card.status==='LOST'" @click="setPhrase('REPORT_LOST')">挂失（终态）</button>
      <label>拟提高单笔上限（元）<input v-model="newLimit" inputmode="decimal" :disabled="busy" /></label>
      <button type="button" :disabled="busy||card.status!=='ACTIVE'" @click="setPhrase('LIMIT_INCREASE')">生成提额指令</button>
    </div>
    <textarea v-model="message" rows="2" :disabled="busy||current?.status==='WAITING_CARD_CONTROL_APPROVAL'" />
    <div class="actions">
      <button type="button" :disabled="busy||card.status==='LOST'" @click="start">分析 / 创建待确认控制请求</button>
      <button type="button" :disabled="busy||current?.status==='WAITING_CARD_CONTROL_APPROVAL'" @click="clear">新请求</button>
      <button type="button" :disabled="busy" @click="refresh">查询原请求</button>
    </div>
    <p v-if="error" role="alert">{{error}}</p>
    <p v-if="notice">{{notice}}</p>
    <div v-if="current"><strong>状态：{{current.status}}</strong>
      <p v-if="current.request">原请求 #{{current.request.controlId}} · {{current.request.action}} · {{current.request.status}}；{{current.request.result}}</p>
      <div v-if="current.status==='WAITING_CARD_CONTROL_APPROVAL'||current.status==='OTP_RETRY'">
        <p>本人核对申请，确认前卡片不变。解锁或提高限额时必须提供 OTP。</p>
        <div v-if="current.request?.otpRequired">
          <label>演示 OTP <input v-model="otp" type="password" maxlength="6" inputmode="numeric" autocomplete="one-time-code" /></label>
          <button type="button" :disabled="busy" @click="debugOtp">本机获取演示 OTP</button>
          <small>仅本机独立演示环境；部署时禁用该入口并替换为真实独立通道</small>
        </div>
        <button type="button" :disabled="busy" @click="decide(true)">本人确认执行</button>
        <button type="button" :disabled="busy" @click="decide(false)">拒绝 / 取消</button>
      </div>
    </div>
    <h5>最近控制请求（Java 原单）</h5>
    <div v-for="r in recent" :key="r.controlId">
      #{{r.controlId}} · {{r.action}} · {{r.status}}
      <button type="button" v-if="r.status?.startsWith('PENDING_')" :disabled="busy" @click="cancelOld(r)">取消原请求</button>
    </div>
  </section>
</template>
<style scoped>
.d15{border:1px solid #d5dfe8;border-radius:8px;padding:12px;margin-top:12px;display:grid;gap:8px}
.actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
textarea{width:100%;font:inherit}
input{max-width:170px}
button{padding:5px 8px}
p{margin:3px 0}
</style>
