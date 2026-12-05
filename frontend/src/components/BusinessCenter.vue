<script setup>
import { computed, ref } from "vue";
import InvestmentCenter from "./InvestmentCenter.vue";
import CardCenter from "./CardCenter.vue";
import LifeBudgetCenter from "./LifeBudgetCenter.vue";
import BirthdayProcurementCenter from "./BirthdayProcurementCenter.vue";

defineProps({
  token: { type: String, default: "" },
});

const activeModule = ref("");
const modules = [
  {
    id: "investment",
    code: "D13",
    title: "模拟理财中心",
    description: "查看模拟产品、风险等级与持仓，按原有审批流程办理申购和赎回。",
    details: "风险测评 · 产品比较 · 持仓 · 申购 / 赎回",
    icon: "¥",
    tone: "blue",
  },
  {
    id: "cards",
    code: "D14 / D15",
    title: "银行卡管理",
    description: "管理模拟虚拟卡，查看申请状态，控制锁定、解锁和单笔限额。",
    details: "虚拟卡申请 · 卡片状态 · OTP · 限额控制",
    icon: "▣",
    tone: "violet",
  },
  {
    id: "life",
    code: "D16",
    title: "生日记忆与预算",
    description: "记录重要日期，规划软预留预算，并查看本人确认过的生活事件。",
    details: "生日记忆 · 预算预留 · 跨场景计划 · 释放",
    icon: "♡",
    tone: "teal",
  },
  {
    id: "birthday",
    code: "D17",
    title: "生日礼物模拟采购",
    description: "关联生日事件和有效预留，选择演示商品并准备待本人确认的模拟订单。",
    details: "商品选择 · 采购计划 · 模拟订单 · 到期提醒",
    icon: "✦",
    tone: "amber",
  },
];

const activeItem = computed(() => modules.find((item) => item.id === activeModule.value) || null);
const activeComponent = computed(() => ({
  investment: InvestmentCenter,
  cards: CardCenter,
  life: LifeBudgetCenter,
  birthday: BirthdayProcurementCenter,
}[activeModule.value] || null));

function openModule(id) {
  activeModule.value = id;
}
function backToOverview() {
  activeModule.value = "";
}
</script>

<template>
  <main class="business-page">
    <template v-if="!activeItem">
      <header class="business-page-heading">
        <div>
          <div class="business-kicker"><span></span> BANKPILOT / SERVICES</div>
          <h1>业务中心</h1>
          <p>把日常银行服务、理财管理与生活规划，放在一个清晰的工作空间里。</p>
        </div>
        <div class="business-heading-aside">
          <span class="business-aside-icon">✧</span>
          <span>所有敏感操作仍由原有银行审批流程保护</span>
        </div>
      </header>

      <section class="business-overview">
        <div class="business-overview-top">
          <div>
            <span class="business-overline">YOUR SERVICES</span>
            <h2>选择要办理的业务</h2>
            <p>进入业务页面后，可查看实时银行数据并按原有流程操作。</p>
          </div>
          <span class="business-overview-count">04 <small>个业务模块</small></span>
        </div>

        <div class="business-module-grid">
          <button
            v-for="item in modules"
            :key="item.id"
            type="button"
            class="business-module-card"
            @click="openModule(item.id)"
          >
            <span class="business-card-top">
              <span class="business-module-icon" :class="'tone-' + item.tone">{{ item.icon }}</span>
              <span class="business-module-code">{{ item.code }}</span>
            </span>
            <span class="business-module-title">{{ item.title }}</span>
            <span class="business-module-description">{{ item.description }}</span>
            <span class="business-module-bottom">
              <span>{{ item.details }}</span>
              <span class="business-open-arrow" aria-hidden="true">↗</span>
            </span>
          </button>
        </div>
      </section>

      <aside class="business-safety-note">
        <span class="safety-note-mark">i</span>
        <p><strong>安全提示</strong> 理财、卡片控制、预算预留与模拟采购均沿用独立业务接口；涉及状态变更时，仍须本人确认。此页面不会绕过审批或直接修改银行数据。</p>
      </aside>
    </template>

    <template v-else>
      <div class="business-detail-top">
        <button type="button" class="business-back-button" @click="backToOverview">
          <span aria-hidden="true">←</span> 返回业务中心
        </button>
        <div class="business-detail-heading">
          <span class="business-module-code">{{ activeItem.code }}</span>
          <h1>{{ activeItem.title }}</h1>
          <p>{{ activeItem.description }}</p>
        </div>
      </div>
      <section class="business-module-stage">
        <component :is="activeComponent" :key="activeModule" :token="token" />
      </section>
    </template>
  </main>
</template>

<style scoped>
.business-page { width:min(1120px,100%); margin:0 auto; color:#172b45; }
.business-page-heading { display:flex; align-items:flex-end; justify-content:space-between; gap:28px; margin:4px 0 30px; }
.business-kicker { display:flex; align-items:center; gap:8px; color:#5684b4; font-size:10px; font-weight:800; letter-spacing:1.6px; }
.business-kicker span { width:7px; height:7px; border-radius:50%; background:#438bd7; box-shadow:0 0 0 4px #e7f1fc; }
.business-page-heading h1,.business-detail-heading h1 { margin:12px 0 7px; color:#172d49; font-size:30px; line-height:1.2; letter-spacing:-.8px; font-weight:760; }
.business-page-heading p,.business-detail-heading p { margin:0; color:#77879b; font-size:13px; line-height:1.8; }
.business-heading-aside { display:flex; align-items:center; gap:10px; max-width:310px; padding:12px 15px; border:1px solid #e2eaf3; border-radius:12px; background:rgba(255,255,255,.75); color:#71849b; font-size:11px; line-height:1.6; }
.business-aside-icon { width:28px; height:28px; flex:0 0 28px; display:grid; place-items:center; border-radius:9px; color:#347cc4; background:#eaf3fd; font-size:18px; }
.business-overview { padding:26px; border:1px solid #e4eaf2; border-radius:20px; background:#fff; box-shadow:0 8px 28px rgba(27,54,86,.035); }
.business-overview-top { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:20px; }
.business-overline { color:#9aaabd; font-size:9px; letter-spacing:1.5px; font-weight:800; }
.business-overview-top h2 { margin:7px 0 5px; color:#233b59; font-size:19px; letter-spacing:-.3px; }
.business-overview-top p { margin:0; color:#8a99aa; font-size:12px; }
.business-overview-count { color:#1c5f9f; font-size:23px; font-weight:750; letter-spacing:-.8px; white-space:nowrap; }
.business-overview-count small { display:block; color:#91a0b0; font-size:10px; font-weight:550; letter-spacing:0; text-align:right; }
.business-module-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
.business-module-card { min-width:0; min-height:190px; display:flex; flex-direction:column; align-items:stretch; padding:19px 20px 16px; border:1px solid #e5ebf2; border-radius:15px; background:#fff; text-align:left; transition:transform .18s,border-color .18s,box-shadow .18s; }
.business-module-card:hover { transform:translateY(-2px); border-color:#c7d9ed; box-shadow:0 12px 28px rgba(35,75,120,.08); }
.business-card-top { display:flex; align-items:center; justify-content:space-between; margin-bottom:17px; }
.business-module-icon { width:42px; height:42px; display:grid; place-items:center; border-radius:13px; font-size:20px; font-weight:700; }
.business-module-icon.tone-blue { color:#2875bd; background:#eaf3fd; }
.business-module-icon.tone-violet { color:#6c66b8; background:#f0effd; }
.business-module-icon.tone-teal { color:#278e83; background:#e8f6f3; }
.business-module-icon.tone-amber { color:#b57b35; background:#fbf2e5; }
.business-module-code { padding:5px 8px; border-radius:6px; color:#71869d; background:#f3f6fa; font-size:9px; font-weight:750; letter-spacing:.5px; }
.business-module-title { color:#203752; font-size:15px; font-weight:730; }
.business-module-description { margin-top:8px; color:#7d8da0; font-size:11px; line-height:1.75; }
.business-module-bottom { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-top:auto; padding-top:14px; color:#93a1b1; font-size:10px; }
.business-open-arrow { color:#3d83c8; font-size:15px; }
.business-safety-note { display:flex; align-items:flex-start; gap:11px; margin:17px 2px 0; padding:13px 15px; border:1px solid #e2eaf2; border-radius:12px; background:#f9fbfd; }
.safety-note-mark { width:19px; height:19px; flex:0 0 19px; display:grid; place-items:center; border-radius:50%; color:#477ba9; background:#eaf2fa; font-size:11px; font-weight:800; }
.business-safety-note p { margin:0; color:#7a899a; font-size:10px; line-height:1.7; }
.business-safety-note strong { color:#526a84; margin-right:5px; }
.business-detail-top { margin:0 0 17px; }
.business-back-button { display:inline-flex; align-items:center; gap:7px; padding:7px 0; border:0; color:#4d79a4; background:transparent; font-size:11px; font-weight:650; }
.business-back-button:hover { color:#1f64a5; }
.business-detail-heading { margin-top:14px; }
.business-detail-heading .business-module-code { display:inline-block; }
.business-detail-heading h1 { margin:8px 0 5px; font-size:26px; }
.business-module-stage { padding:22px 24px; border:1px solid #e4eaf2; border-radius:18px; background:#fff; box-shadow:0 8px 26px rgba(27,54,86,.035); }
.business-module-stage :deep(.investment-center),
.business-module-stage :deep(.bp-cards),
.business-module-stage :deep(.life),
.business-module-stage :deep(.birthday) { display:grid; gap:15px; margin:0; padding:0; border:0; border-radius:0; background:transparent; box-shadow:none; }
.business-module-stage :deep(h3) { margin:0 0 2px; color:#203752; font-size:18px; font-weight:740; letter-spacing:-.35px; }
.business-module-stage :deep(h4) { margin:12px 0 3px; color:#304a67; font-size:13px; font-weight:720; }
.business-module-stage :deep(p) { color:#6e8094; font-size:12px; line-height:1.75; }
.business-module-stage :deep(label) { color:#425b75; font-size:12px; font-weight:600; }
.business-module-stage :deep(input:not([type="checkbox"])),
.business-module-stage :deep(select),
.business-module-stage :deep(textarea) { min-height:38px; padding:9px 11px; border:1px solid #dce5ef; border-radius:9px; color:#253e59; background:#fff; outline:none; font:inherit; font-size:12px; }
.business-module-stage :deep(textarea) { width:100%; min-height:82px; resize:vertical; }
.business-module-stage :deep(input:focus),
.business-module-stage :deep(select:focus),
.business-module-stage :deep(textarea:focus) { border-color:#80addb; box-shadow:0 0 0 3px rgba(61,132,200,.1); }
.business-module-stage :deep(button) { min-height:36px; padding:8px 13px; border:1px solid #d9e4ef; border-radius:9px; color:#345b81; background:#f8fafc; font-size:11px; font-weight:650; transition:background .15s,border-color .15s; }
.business-module-stage :deep(button:hover:not(:disabled)) { border-color:#b9d0e8; color:#1e609e; background:#eef5fc; }
.business-module-stage :deep(button:disabled) { opacity:.48; cursor:not-allowed; }
.business-module-stage :deep(.panel),
.business-module-stage :deep(.bp-card),
.business-module-stage :deep(.subpanel) { padding:14px; border:1px solid #e6edf4; border-radius:11px; background:#fbfcfe; }
.business-module-stage :deep(table) { width:100%; border-collapse:collapse; color:#3c536d; font-size:12px; }
.business-module-stage :deep(th) { color:#75889d; background:#f6f8fb; font-weight:650; }
.business-module-stage :deep(th),
.business-module-stage :deep(td) { padding:10px 12px; border-bottom:1px solid #e9eef4; text-align:left; }
@media (max-width: 760px) {
  .business-page-heading { align-items:flex-start; flex-direction:column; gap:15px; }
  .business-overview { padding:18px; }
  .business-module-grid { grid-template-columns:1fr; }
  .business-module-card { min-height:170px; }
  .business-module-stage { padding:17px; }
  .business-overview-count { font-size:20px; }
}
</style>