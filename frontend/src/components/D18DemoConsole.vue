<script setup>
// D18 is a MANUAL demo tracker. This component performs NO banking writes or API calls.
import { computed, ref } from 'vue'
const scenarios = [
  { id: '01', name: '转账与人工审批', prompt: '给李四转账200元', check: '准备时不扣款；确认后恰好一笔订单和双边流水', note: '需要专用 A/B 模拟账号；OTP 不得传给模型' },
  { id: '02', name: '账单分析与多轮上下文', prompt: '分析2026年10月的收支。那9月呢？', check: 'MySQL 两个月结果独立正确，且保留查询语境', note: '先发送完整查询，再单独发送“那9月呢”' },
  { id: '03', name: '订阅巡检与受控取消', prompt: '检查我的订阅并查看疑似重复扣费', check: '只读检查与取消审批区分，不自动取消订阅', note: '取消需独立人工审批和原订单核对' },
  { id: '04', name: '理财产品与申购赎回', prompt: '比较稳健模拟理财和成长模拟理财', check: '风险匹配，订单/持仓/账本一致，重复确认不重复记账', note: '模拟产品；交易测试在专用测试账号进行' },
  { id: '05', name: '虚拟卡与状态控制', prompt: '锁定我的模拟卡', check: 'LOCKED/OTP/ACTIVE 与状态审计一致；跨用户隔离', note: '不要对常用演示卡执行 LOST 终态挂失' },
  { id: '06', name: '生日预算与模拟礼物采购', prompt: '记住妈妈的生日是5月20日', check: '确认记忆→预留→模拟下单→提醒；余额不变', note: 'D16 软预留非资金冻结；D17 模拟下单非真实支付' },
]
const passed = ref([])
const descriptions = ref({})
const count = computed(() => passed.value.length)
function toggle(id) {
  passed.value = passed.value.includes(id) ? passed.value.filter(x => x !== id) : [...passed.value, id]
}
async function copyText(s) {
  try { await navigator.clipboard.writeText(s) }
  catch { /* Browser may disallow clipboard; user can still select text. */ }
}
function summary() {
  return scenarios.map(s => `${passed.value.includes(s.id) ? '[PASS]' : '[PENDING]'} D18-${s.id} ${s.name} — ${descriptions.value[s.id] || s.check}`).join('\n')
}
</script>
<template>
  <section class="d18">
    <h3>D18 · 六大业务系统联调台</h3>
    <p>手工验收记录，不会自动查询、审批或执行任何银行操作。通过状态只代表测试者已核对证据。</p>
    <p><strong>已确认 {{ count }}/{{ scenarios.length }}</strong>；请先做数据库只读快照，再演示敏感写业务。</p>
    <article v-for="item in scenarios" :key="item.id" class="panel">
      <label class="top"><input type="checkbox" :checked="passed.includes(item.id)" @change="toggle(item.id)" />
        <strong>D18-{{ item.id }}｜{{ item.name }}</strong></label>
      <p><strong>验收：</strong>{{ item.check }}</p>
      <p class="hint">{{ item.note }}</p>
      <div class="row">
        <code>{{ item.prompt }}</code>
        <button type="button" @click="copyText(item.prompt)">复制示例指令</button>
      </div>
      <label class="evidence">证据/问题记录
        <input v-model="descriptions[item.id]" placeholder="例如：订单 #12，MySQL审计0异常；不要粘贴Token或OTP" maxlength="180" />
      </label>
    </article>
    <button type="button" @click="copyText(summary())">复制六场景验收记录</button>
    <small>页面状态仅保存在当前组件内；真正的证据以 JUnit、pytest、MySQL 审计和本机报告为准。</small>
  </section>
</template>
<style scoped>
.d18 {border:1px solid #d5dfe8;border-radius:12px;padding:14px;display:grid;gap:12px;margin:12px 0}
.panel {border:1px solid #dee4eb;border-radius:9px;padding:10px}
.panel p {margin:6px 0}
.top{display:flex;align-items:center;gap:8px}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.row code{white-space:normal;overflow-wrap:anywhere}
.row button,button{padding:6px 9px}
.evidence{display:grid;gap:4px;margin-top:8px}
.evidence input{max-width:100%;box-sizing:border-box;padding:7px}
.hint,small{color:#64748b;font-size:.85rem}
</style>
