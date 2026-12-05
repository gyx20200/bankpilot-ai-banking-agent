<script setup>
import D18DemoConsole from "./D18DemoConsole.vue";
</script>

<template>
  <div class="developer-page">
    <header class="developer-heading">
      <div class="developer-kicker"><span></span> BANKPILOT / QUALITY ASSURANCE</div>
      <h1>开发与验收工作台</h1>
      <p>面向项目维护人员，用于业务联调、人工验收和测试证据整理。此区域不会自动执行银行操作。</p>
    </header>
    <section class="developer-notice">
      <span class="developer-notice-icon">⌘</span>
      <div>
        <strong>联调与验收专用区域</strong>
        <p>六个业务场景用于组织人工验收。D18 编号仅作为开发阶段的追踪标识，不代表银行业务名称；真实验收证据仍以 Java、Python 测试结果及 MySQL 审计为准。</p>
      </div>
    </section>
    <section class="developer-console">
      <D18DemoConsole />
    </section>
  </div>
</template>

<style scoped>
.developer-page { width:min(1240px,100%); margin:0 auto; color:#172b45; }
.developer-heading { margin:4px 0 24px; }
.developer-kicker { display:flex; align-items:center; gap:8px; color:#4f789f; font-size:12px; font-weight:800; letter-spacing:1.6px; }
.developer-kicker span { width:7px; height:7px; border-radius:50%; background:#438bd7; box-shadow:0 0 0 4px #e7f1fc; }
.developer-heading h1 { margin:12px 0 7px; color:#172d49; font-size:34px; letter-spacing:-.8px; }
.developer-heading p { max-width:820px; margin:0; color:#5d7288; font-size:14px; line-height:1.8; }
.developer-notice { display:flex; gap:12px; align-items:flex-start; padding:16px 18px; border:1px solid #e2eaf3; border-radius:13px; background:#fff; }
.developer-notice-icon { width:32px; height:32px; flex:0 0 32px; display:grid; place-items:center; border-radius:10px; color:#3d78b4; background:#edf4fb; font-size:17px; }
.developer-notice strong { color:#294866; font-size:14px; }
.developer-notice p { margin:5px 0 0; color:#5d7288; font-size:14px; line-height:1.7; }
.developer-console { margin-top:17px; padding:20px 22px; border:1px solid #e4eaf2; border-radius:17px; background:#fff; box-shadow:0 8px 26px rgba(27,54,86,.035); }
.developer-console :deep(.d18) { margin:0; padding:0; border:0; border-radius:0; background:transparent; }
.developer-console :deep(.panel) { padding:14px; border:1px solid #e6edf4; border-radius:11px; background:#fbfcfe; }
.developer-console :deep(h3) { margin:0 0 6px; color:#203752; font-size:18px; }
.developer-console :deep(p) { color:#718398; font-size:12px; line-height:1.7; }
.developer-console :deep(button) { min-height:34px; padding:7px 11px; border:1px solid #d9e4ef; border-radius:8px; color:#345b81; background:#f8fafc; font-size:11px; }
.developer-console :deep(input) { min-height:34px; padding:7px 9px; border:1px solid #dce5ef; border-radius:8px; }
@media (max-width:760px) { .developer-console { padding:16px; } }
</style>