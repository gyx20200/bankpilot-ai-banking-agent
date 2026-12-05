<script setup>
import { computed, ref } from 'vue'

// 手工验收清单：只记录测试人员核验结果，不调用银行 API，也不执行银行写操作。
const scenarios = [
  { id: '01', name: '转账与人工审批', prompt: '给李四转账200元', check: '准备阶段不扣款；本人确认后恰好生成一笔订单和对应双边流水', note: '使用专用 A/B 模拟账号；OTP 不得发送给模型' },
  { id: '02', name: '账单分析与多轮上下文', prompt: '分析2026年10月的收支。那9月呢？', check: '两个自然月的查询结果分别正确，并且第二轮能够沿用上一轮查询语境', note: '先发送完整查询，再单独发送“那9月呢”' },
  { id: '03', name: '订阅巡检与受控取消', prompt: '检查我的订阅并查看疑似重复扣费', check: '只读巡检与取消审批严格区分；未经本人审批不自动取消订阅', note: '取消操作需要独立人工审批，并核对原始订阅记录' },
  { id: '04', name: '理财产品与申购赎回', prompt: '比较稳健模拟理财和成长模拟理财', check: '风险匹配正确，订单、持仓与账本一致；重复确认不会重复记账', note: '仅使用模拟产品和专用测试账号' },
  { id: '05', name: '虚拟卡与状态控制', prompt: '锁定我的模拟卡', check: 'LOCKED、OTP、ACTIVE 状态与审计记录一致，并验证跨用户隔离', note: '不要对常用演示卡执行 LOST 终态挂失' },
  { id: '06', name: '生日预算与模拟礼物采购', prompt: '记住妈妈的生日是5月20日', check: '本人确认记忆后才能预留预算、准备模拟订单和生成提醒；银行余额不变', note: '软预留不等于资金冻结；模拟下单不等于真实支付' },
]

const statuses = ref(Object.fromEntries(scenarios.map(item => [item.id, 'PENDING'])))
const descriptions = ref({})
const passedCount = computed(() => scenarios.filter(item => statuses.value[item.id] === 'PASS').length)
const failedCount = computed(() => scenarios.filter(item => statuses.value[item.id] === 'FAIL').length)

function statusLabel(value) {
  return value === 'PASS' ? '已通过' : value === 'FAIL' ? '未通过' : '待验收'
}

async function copyText(value) {
  try {
    await navigator.clipboard.writeText(value)
  } catch {
    // Clipboard may be unavailable in a restricted browser context.
  }
}

function summary() {
  return scenarios.map(item => {
    const status = statuses.value[item.id]
    const evidence = (descriptions.value[item.id] || '').trim()
    return `[${status}] D18-${item.id} ${item.name} — ${evidence || item.check}`
  }).join('\n')
}
</script>

<template>
  <section class="d18" aria-label="业务联调与验收场景">
    <header class="d18-heading">
      <div class="d18-heading-copy">
        <span class="d18-kicker">INTEGRATION & QUALITY CHECK</span>
        <h3>业务联调与验收场景</h3>
        <p>覆盖六个核心业务链路。请按实际操作和数据库证据更新状态，不要仅凭页面展示判定通过。</p>
      </div>
      <div class="d18-progress" aria-label="验收进度">
        <strong>{{ passedCount }}/{{ scenarios.length }}</strong>
        <span>已通过</span>
        <small v-if="failedCount">未通过 {{ failedCount }} 项</small>
      </div>
    </header>

    <div class="d18-safety-note">
      <strong>验收说明</strong>
      <span>本区域仅记录手工核验结果，不会自动查询、审批或执行银行操作。敏感写业务演示前，请先完成数据库只读快照。</span>
    </div>

    <div class="d18-grid">
      <article v-for="item in scenarios" :key="item.id" class="d18-card">
        <header class="d18-card-heading">
          <div class="d18-card-title">
            <span class="d18-id">场景 {{ item.id }} · D18-{{ item.id }}</span>
            <h4>{{ item.name }}</h4>
          </div>
          <label class="d18-status-control">
            <span class="sr-only">验收状态：{{ item.name }}</span>
            <select v-model="statuses[item.id]" :class="'status-' + statuses[item.id].toLowerCase()">
              <option value="PENDING">待验收</option>
              <option value="PASS">已通过</option>
              <option value="FAIL">未通过</option>
            </select>
          </label>
        </header>

        <div class="d18-detail">
          <strong>验收标准</strong>
          <p>{{ item.check }}</p>
        </div>
        <div class="d18-hint">
          <strong>操作提醒</strong>
          <p>{{ item.note }}</p>
        </div>

        <div class="d18-prompt-row">
          <code>{{ item.prompt }}</code>
          <button type="button" @click="copyText(item.prompt)">复制指令</button>
        </div>

        <label class="d18-evidence">
          <span>证据 / 问题记录</span>
          <textarea
            v-model="descriptions[item.id]"
            rows="2"
            maxlength="500"
            placeholder="记录订单编号、测试结果或失败原因；不要粘贴 Token、密码或 OTP。"
          />
        </label>
      </article>
    </div>

    <div class="d18-footer">
      <button type="button" class="d18-copy-all" @click="copyText(summary())">复制完整验收记录</button>
      <p>当前勾选状态和证据文本仅保存在本次页面会话中；正式验收仍以 JUnit、pytest、MySQL 审计和测试报告为准。</p>
    </div>
  </section>
</template>

<style scoped>
.d18 {
  display: grid;
  gap: 18px;
  margin: 12px 0;
}
.d18-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
}
.d18-heading-copy { min-width: 0; }
.d18-kicker {
  color: #4f79a0;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 1.1px;
}
.d18-heading h3 {
  margin: 8px 0 6px;
  color: #193752;
  font-size: 25px;
  line-height: 1.35;
}
.d18-heading p {
  max-width: 780px;
  margin: 0;
  color: #5d7288;
  font-size: 14px;
  line-height: 1.7;
}
.d18-progress {
  display: grid;
  justify-items: center;
  min-width: 105px;
  padding: 12px 16px;
  border: 1px solid #dce7f1;
  border-radius: 12px;
  background: #f7faff;
}
.d18-progress strong { color: #1f5e91; font-size: 25px; line-height: 1.2; }
.d18-progress span { color: #536e88; font-size: 12px; margin-top: 3px; }
.d18-progress small { color: #a34f4f; font-size: 11px; margin-top: 4px; }
.d18-safety-note {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 13px 15px;
  border: 1px solid #eadfbe;
  border-radius: 11px;
  background: #fffaf0;
  color: #725e35;
  font-size: 13px;
  line-height: 1.65;
}
.d18-safety-note strong { flex: 0 0 auto; color: #755a25; }
.d18-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 15px;
}
.d18-card {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 13px;
  padding: 18px;
  border: 1px solid #dfe7f0;
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 3px 12px rgba(29, 59, 90, .025);
}
.d18-card-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.d18-card-title { min-width: 0; }
.d18-id {
  color: #6b8197;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: .3px;
}
.d18-card-title h4 {
  margin: 5px 0 0;
  color: #203b57;
  font-size: 17px;
  line-height: 1.45;
}
.d18-status-control { flex: 0 0 auto; }
.d18-status-control select {
  min-height: 36px;
  max-width: 104px;
  padding: 6px 8px;
  border: 1px solid #d8e2ec;
  border-radius: 9px;
  background: #fff;
  color: #465f77;
  font-size: 12px;
  font-weight: 700;
}
.d18-status-control .status-pass { color: #19744f; border-color: #b9e0cd; background: #eff9f3; }
.d18-status-control .status-fail { color: #a13e3e; border-color: #efcaca; background: #fff4f3; }
.d18-status-control .status-pending { color: #795f2f; border-color: #e9ddb9; background: #fffaf0; }
.d18-detail,
.d18-hint { display: grid; gap: 4px; }
.d18-detail strong,
.d18-hint strong { color: #3c5873; font-size: 13px; }
.d18-detail p,
.d18-hint p {
  margin: 0;
  color: #536a81;
  font-size: 13px;
  line-height: 1.65;
}
.d18-hint {
  padding: 10px 12px;
  border-radius: 9px;
  background: #f5f8fc;
}
.d18-prompt-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.d18-prompt-row code {
  flex: 1 1 180px;
  min-width: 0;
  padding: 9px 11px;
  border: 1px solid #e1e9f1;
  border-radius: 8px;
  background: #fbfcfe;
  color: #34536f;
  font-size: 13px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.d18-prompt-row button,
.d18-copy-all {
  min-height: 38px;
  padding: 8px 13px;
  border: 1px solid #d1dfed;
  border-radius: 9px;
  background: #f6faff;
  color: #2c608e;
  font-size: 13px;
  font-weight: 700;
}
.d18-prompt-row button:hover,
.d18-copy-all:hover { background: #edf6ff; border-color: #abc8e3; }
.d18-evidence { display: grid; gap: 6px; color: #405a73; font-size: 13px; font-weight: 700; }
.d18-evidence textarea {
  width: 100%;
  min-height: 64px;
  resize: vertical;
  padding: 10px 11px;
  border: 1px solid #dce5ef;
  border-radius: 9px;
  background: #fff;
  color: #2f4963;
  font: inherit;
  font-weight: 400;
  line-height: 1.55;
}
.d18-evidence textarea::placeholder { color: #74879a; opacity: 1; }
.d18-footer { display: grid; justify-items: start; gap: 8px; }
.d18-footer p { margin: 0; color: #61768b; font-size: 12px; line-height: 1.6; }
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
@media (max-width: 900px) {
  .d18-grid { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .d18-heading { flex-direction: column; }
  .d18-progress { grid-template-columns: auto auto; align-items: center; justify-items: start; gap: 6px; }
  .d18-progress strong { grid-row: span 2; }
  .d18-card { padding: 15px; }
  .d18-card-heading { flex-direction: column; }
  .d18-status-control select { max-width: none; }
}
</style>
