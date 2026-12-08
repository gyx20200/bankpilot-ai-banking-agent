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
    title: "模拟理财中心",
    description: "查看模拟产品、风险等级与持仓，按原有审批流程办理申购和赎回。",
    details: "风险测评 · 产品比较 · 持仓 · 申购 / 赎回",
    icon: "¥",
    tone: "blue",
  },
  {
    id: "cards",
    title: "银行卡管理",
    description: "管理模拟虚拟卡，查看申请状态，控制锁定、解锁和单笔限额。",
    details: "虚拟卡申请 · 卡片状态 · OTP · 限额控制",
    icon: "▣",
    tone: "violet",
  },
  {
    id: "life",
    title: "生日记忆与预算",
    description: "记录重要日期，规划软预留预算，并查看本人确认过的生活事件。",
    details: "生日记忆 · 预算预留 · 跨场景计划 · 释放",
    icon: "♡",
    tone: "teal",
  },
  {
    id: "birthday",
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
  <div class="business-page">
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
          <div class="business-overview-count">04<small>项业务服务</small></div>
        </div>

        <div class="business-module-grid">
          <button
            v-for="item in modules"
            :key="item.id"
            type="button"
            class="business-module-card"
            @click="openModule(item.id)"
          >
            <span class="business-module-head">
              <span class="business-module-icon" :class="'tone-' + item.tone">{{ item.icon }}</span>
              <span class="business-module-copy">
                <span class="business-module-title">{{ item.title }}</span>
                <span class="business-module-entry">进入服务</span>
              </span>
              <span class="business-open-arrow" aria-hidden="true">↗</span>
            </span>
            <span class="business-module-description">{{ item.description }}</span>
            <span class="business-module-bottom">
              <span class="business-module-details">{{ item.details }}</span>
              <span class="business-module-cta">查看业务</span>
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
          <span class="business-back-icon" aria-hidden="true">←</span>
          <span>返回业务中心</span>
        </button>
        <div class="business-detail-heading">
          <div class="business-detail-kicker">BANKPILOT · SERVICE WORKSPACE</div>
          <h1>{{ activeItem.title }}</h1>
          <p>{{ activeItem.description }}</p>
        </div>
      </div>
      <section class="business-module-stage">
        <component :is="activeComponent" :key="activeModule" :token="token" />
      </section>
    </template>
  </div>
</template>
<style scoped>
.business-page { width:min(1280px,100%); margin:0 auto; color:#172b45; }
.business-page-heading { display:flex; align-items:flex-end; justify-content:space-between; gap:28px; margin:4px 0 30px; }
.business-kicker { display:flex; align-items:center; gap:8px; color:#5684b4; font-size:11px; font-weight:800; letter-spacing:1.6px; }
.business-kicker span { width:7px; height:7px; border-radius:50%; background:#438bd7; box-shadow:0 0 0 4px #e7f1fc; }
.business-page-heading h1,.business-detail-heading h1 { margin:12px 0 7px; color:#172d49; font-size:34px; line-height:1.2; letter-spacing:-.9px; font-weight:780; }
.business-page-heading p,.business-detail-heading p { margin:0; color:#71849a; font-size:14px; line-height:1.8; }
.business-heading-aside { display:flex; align-items:center; gap:10px; max-width:330px; padding:13px 16px; border:1px solid #e2eaf3; border-radius:13px; background:rgba(255,255,255,.82); color:#71849b; font-size:12px; line-height:1.65; }
.business-aside-icon { width:30px; height:30px; flex:0 0 30px; display:grid; place-items:center; border-radius:10px; color:#347cc4; background:#eaf3fd; font-size:19px; }
.business-overview { padding:30px; border:1px solid #e1e9f2; border-radius:21px; background:#fff; box-shadow:0 10px 32px rgba(27,54,86,.045); }
.business-overview-top { display:flex; align-items:flex-end; justify-content:space-between; gap:20px; margin-bottom:23px; }
.business-overline { color:#8fa2b7; font-size:10px; letter-spacing:1.6px; font-weight:800; }
.business-overview-top h2 { margin:8px 0 6px; color:#203b59; font-size:21px; letter-spacing:-.4px; }
.business-overview-top p { margin:0; color:#7f91a5; font-size:13px; line-height:1.7; }
.business-overview-count { color:#2169a9; font-size:25px; font-weight:780; letter-spacing:-.8px; white-space:nowrap; text-align:right; }
.business-overview-count small { display:block; color:#91a0b0; font-size:11px; font-weight:550; letter-spacing:0; }
.business-module-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:17px; }
.business-module-card { min-width:0; min-height:204px; display:flex; flex-direction:column; align-items:stretch; padding:22px 23px 18px; border:1px solid #e3eaf2; border-radius:16px; background:#fff; text-align:left; transition:transform .18s,border-color .18s,box-shadow .18s; }
.business-module-card:hover { transform:translateY(-2px); border-color:#bfd4e9; box-shadow:0 13px 30px rgba(35,75,120,.085); }
.business-module-head { display:flex; align-items:center; gap:13px; }
.business-module-icon { width:46px; height:46px; flex:0 0 46px; display:grid; place-items:center; border-radius:14px; font-size:22px; font-weight:700; }
.business-module-icon.tone-blue { color:#2875bd; background:#eaf3fd; }
.business-module-icon.tone-violet { color:#6c66b8; background:#f0effd; }
.business-module-icon.tone-teal { color:#278e83; background:#e8f6f3; }
.business-module-icon.tone-amber { color:#b57b35; background:#fbf2e5; }
.business-module-copy { display:grid; gap:4px; min-width:0; }
.business-module-title { color:#203752; font-size:18px; line-height:1.35; font-weight:750; }
.business-module-entry { color:#91a0b0; font-size:12px; }
.business-open-arrow { margin-left:auto; color:#3982c5; font-size:19px; }
.business-module-description { margin-top:15px; color:#6f8298; font-size:13px; line-height:1.8; }
.business-module-bottom { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-top:auto; padding-top:15px; border-top:1px solid #edf1f5; color:#8294a8; font-size:12px; }
.business-module-details { line-height:1.6; }
.business-module-cta { color:#286fae; font-weight:700; white-space:nowrap; }
.business-safety-note { display:flex; align-items:flex-start; gap:12px; margin:18px 2px 0; padding:14px 17px; border:1px solid #e2eaf2; border-radius:13px; background:#f9fbfd; }
.safety-note-mark { width:21px; height:21px; flex:0 0 21px; display:grid; place-items:center; border-radius:50%; color:#477ba9; background:#eaf2fa; font-size:12px; font-weight:800; }
.business-safety-note p { margin:0; color:#74879b; font-size:12px; line-height:1.75; }
.business-safety-note strong { color:#526a84; margin-right:6px; }
.business-detail-top { display:grid; gap:15px; margin:0 0 20px; }
.business-back-button { display:inline-flex; align-items:center; justify-self:start; gap:9px; min-height:40px; padding:8px 15px 8px 12px; border:1px solid #d7e4f1; border-radius:11px; color:#2c6598; background:#fff; box-shadow:0 2px 8px rgba(32,66,102,.035); font-size:13px; font-weight:700; transition:background .15s,border-color .15s,transform .15s; }
.business-back-button:hover { color:#185d9d; background:#f1f7fd; border-color:#b9d1e8; transform:translateX(-1px); }
.business-back-icon { font-size:18px; line-height:1; }
.business-detail-heading { margin:0; }
.business-detail-kicker { color:#6d91b5; font-size:10px; font-weight:800; letter-spacing:1.5px; }
.business-detail-heading h1 { margin:7px 0 6px; font-size:32px; }
.business-detail-heading p { max-width:850px; }
.business-module-stage { padding:0; border:0; border-radius:0; background:transparent; box-shadow:none; }
.business-module-stage :deep(.service-view) { display:grid; gap:18px; width:100%; margin:0; color:#1c3652; }
.business-module-stage :deep(.service-toolbar) { display:flex; align-items:center; justify-content:space-between; gap:18px; padding:17px 20px; border:1px solid #e1e9f2; border-radius:15px; background:linear-gradient(110deg,#fff 0%,#f9fbfe 100%); }
.business-module-stage :deep(.service-toolbar-copy) { display:grid; gap:5px; min-width:0; }
.business-module-stage :deep(.service-eyebrow) { color:#7798b8; font-size:10px; font-weight:800; letter-spacing:1.4px; }
.business-module-stage :deep(.service-toolbar-copy p) { margin:0; color:#71849a; font-size:13px; line-height:1.7; }
.business-module-stage :deep(.service-toolbar-actions) { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.business-module-stage :deep(.service-stats) { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; }
.business-module-stage :deep(.service-stat-card) { display:grid; align-content:center; gap:7px; min-width:0; min-height:112px; padding:17px 19px; border:1px solid #e3eaf2; border-radius:14px; background:#fff; box-shadow:0 4px 15px rgba(32,61,94,.025); }
.business-module-stage :deep(.service-stat-label) { color:#7b8ea3; font-size:12px; font-weight:600; }
.business-module-stage :deep(.service-stat-value) { color:#1d3b5b; font-size:26px; line-height:1.2; font-weight:780; letter-spacing:-.7px; overflow-wrap:anywhere; }
.business-module-stage :deep(.service-stat-value.is-success) { color:#238365; }
.business-module-stage :deep(.service-stat-value.is-warning) { color:#a8732c; }
.business-module-stage :deep(.service-stat-note) { color:#9aa8b7; font-size:11px; line-height:1.55; }
.business-module-stage :deep(.service-panel) { min-width:0; padding:21px 22px; border:1px solid #e2eaf2; border-radius:15px; background:#fff; box-shadow:0 4px 16px rgba(32,61,94,.025); }
.business-module-stage :deep(.service-panel-soft) { background:#f9fbfe; box-shadow:none; }
.business-module-stage :deep(.service-panel-heading) { display:flex; align-items:flex-start; justify-content:space-between; gap:14px; margin-bottom:16px; }
.business-module-stage :deep(.service-panel-heading-copy) { display:grid; gap:5px; min-width:0; }
.business-module-stage :deep(.service-panel-heading h4) { margin:0; color:#233f5d; font-size:17px; line-height:1.4; font-weight:750; }
.business-module-stage :deep(.service-panel-heading p) { margin:0; color:#8798aa; font-size:12px; line-height:1.65; }
.business-module-stage :deep(.service-section-caption) { color:#8b9caf; font-size:11px; }
.business-module-stage :deep(.service-two-column) { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:17px; align-items:start; }
.business-module-stage :deep(.service-field-grid) { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; }
.business-module-stage :deep(.service-field) { display:grid; gap:7px; min-width:0; color:#425c76; font-size:13px; font-weight:650; }
.business-module-stage :deep(.service-field input:not([type="checkbox"])),
.business-module-stage :deep(.service-field select),
.business-module-stage :deep(.service-field textarea),
.business-module-stage :deep(.service-input),
.business-module-stage :deep(.service-select),
.business-module-stage :deep(.service-textarea) { width:100%; min-width:0; min-height:42px; padding:10px 12px; border:1px solid #d8e3ee; border-radius:9px; color:#29435f; background:#fff; outline:none; font:inherit; font-size:13px; font-weight:500; }
.business-module-stage :deep(.service-textarea) { min-height:100px; resize:vertical; line-height:1.65; }
.business-module-stage :deep(.service-field input:focus),
.business-module-stage :deep(.service-field select:focus),
.business-module-stage :deep(.service-field textarea:focus),
.business-module-stage :deep(.service-input:focus),
.business-module-stage :deep(.service-select:focus),
.business-module-stage :deep(.service-textarea:focus) { border-color:#83b0dc; box-shadow:0 0 0 3px rgba(61,132,200,.1); }
.business-module-stage :deep(.service-inline-field) { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.business-module-stage :deep(.service-inline-field input) { width:min(190px,100%); }
.business-module-stage :deep(.service-check) { display:flex; align-items:center; gap:9px; color:#536b83; font-size:12px; font-weight:600; }
.business-module-stage :deep(.service-check input) { width:16px; height:16px; accent-color:#2d79bd; }
.business-module-stage :deep(.service-actions) { display:flex; align-items:center; flex-wrap:wrap; gap:9px; margin-top:13px; }
.business-module-stage :deep(button.service-button) { display:inline-flex; align-items:center; justify-content:center; gap:7px; min-height:40px; padding:9px 15px; border:1px solid #d7e3ef; border-radius:9px; color:#315d83; background:#fff; font-size:12px; font-weight:700; line-height:1.35; transition:background .15s,border-color .15s,transform .15s; }
.business-module-stage :deep(button.service-button:hover:not(:disabled)) { border-color:#b9d1e8; background:#f2f7fc; transform:translateY(-1px); }
.business-module-stage :deep(button.service-button-primary) { border-color:#2674b8; color:#fff; background:linear-gradient(135deg,#378bd0,#246eae); box-shadow:0 4px 11px rgba(39,112,178,.16); }
.business-module-stage :deep(button.service-button-primary:hover:not(:disabled)) { border-color:#1e659f; color:#fff; background:linear-gradient(135deg,#2d7fc3,#1c609c); }
.business-module-stage :deep(button.service-button-danger) { border-color:#f0d5d5; color:#ad4b4b; background:#fff8f8; }
.business-module-stage :deep(button.service-button-danger:hover:not(:disabled)) { border-color:#e9bcbc; color:#963737; background:#fff0f0; }
.business-module-stage :deep(button.service-button-quiet) { border-color:transparent; color:#63809b; background:#f5f8fb; }
.business-module-stage :deep(button.service-button:disabled) { opacity:.48; cursor:not-allowed; transform:none; box-shadow:none; }
.business-module-stage :deep(.service-table-wrap) { width:100%; overflow-x:auto; border:1px solid #e6edf4; border-radius:11px; }
.business-module-stage :deep(table.service-table) { width:100%; min-width:520px; border-collapse:separate; border-spacing:0; color:#405873; font-size:13px; text-align:left; }
.business-module-stage :deep(.service-table th) { padding:12px 14px; color:#617991; background:#f4f7fb; font-size:12px; font-weight:750; white-space:nowrap; }
.business-module-stage :deep(.service-table td) { padding:13px 14px; border-top:1px solid #edf1f5; color:#405873; font-size:13px; line-height:1.55; vertical-align:middle; }
.business-module-stage :deep(.service-table tbody tr:hover td) { background:#fbfdff; }
.business-module-stage :deep(.service-status) { display:inline-flex; align-items:center; justify-content:center; min-height:25px; padding:4px 9px; border-radius:999px; font-size:11px; line-height:1.2; font-weight:750; white-space:nowrap; }
.business-module-stage :deep(.service-status.is-success) { color:#20795e; background:#eaf7f1; }
.business-module-stage :deep(.service-status.is-warning) { color:#986923; background:#fff5e5; }
.business-module-stage :deep(.service-status.is-danger) { color:#a83f42; background:#fff0f0; }
.business-module-stage :deep(.service-status.is-neutral) { color:#687c91; background:#eef2f6; }
.business-module-stage :deep(.service-alert) { padding:12px 15px; border:1px solid #f0d4d4; border-radius:10px; color:#a04444; background:#fff5f5; font-size:13px; line-height:1.65; }
.business-module-stage :deep(.service-notice) { padding:12px 15px; border:1px solid #d6e9e2; border-radius:10px; color:#28765e; background:#f1faf6; font-size:13px; line-height:1.65; }
.business-module-stage :deep(.service-empty) { display:grid; place-items:center; min-height:90px; padding:18px; border:1px dashed #d9e4ef; border-radius:11px; color:#8a9bad; background:#fafcfe; font-size:13px; text-align:center; }
.business-module-stage :deep(.service-approval-card) { padding:17px 18px; border:1px solid #e9d8b8; border-radius:12px; background:#fffbf3; }
.business-module-stage :deep(.service-approval-card strong) { color:#755521; font-size:14px; }
.business-module-stage :deep(.service-approval-card p) { margin:7px 0; color:#826e4d; font-size:13px; line-height:1.7; }
.business-module-stage :deep(.service-details) { margin-top:10px; color:#71849a; font-size:12px; }
.business-module-stage :deep(.service-details summary) { cursor:pointer; font-weight:650; }
.business-module-stage :deep(.service-details pre) { max-width:100%; overflow:auto; padding:12px; border-radius:9px; background:#f4f7fa; color:#4c6076; font-size:11px; line-height:1.5; }
@media (max-width: 900px) {
  .business-page { width:100%; }
  .business-module-stage :deep(.service-stats) { grid-template-columns:repeat(3,minmax(0,1fr)); }
}
@media (max-width: 760px) {
  .business-page-heading { align-items:flex-start; flex-direction:column; gap:15px; }
  .business-overview { padding:20px; }
  .business-module-grid { grid-template-columns:1fr; }
  .business-module-card { min-height:175px; }
  .business-module-stage :deep(.service-two-column),
  .business-module-stage :deep(.service-field-grid) { grid-template-columns:1fr; }
  .business-module-stage :deep(.service-toolbar) { align-items:flex-start; flex-direction:column; }
  .business-module-stage :deep(.service-stats) { grid-template-columns:1fr; }
  .business-module-stage :deep(.service-panel) { padding:17px; }
  .business-detail-heading h1 { font-size:28px; }
}
</style>