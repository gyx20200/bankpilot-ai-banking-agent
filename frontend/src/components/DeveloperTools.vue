<script setup>
import D18DemoConsole from "./D18DemoConsole.vue";
</script>

<template>
  <main class="developer-page">
    <header class="developer-heading">
      <div class="developer-kicker"><span></span> BANKPILOT / DEVELOPER SPACE</div>
      <h1>开发者工具</h1>
      <p>用于项目演示、联调与验收记录。此区域与日常银行业务工作台分离，不会自动执行银行操作。</p>
    </header>
    <section class="developer-notice">
      <span class="developer-notice-icon">⌘</span>
      <div>
        <strong>开发与验收专用区域</strong>
        <p>D18 联调台仅记录测试人员手工核验的结果。真实验收证据仍以 Java、Python 测试结果及 MySQL 审计为准。</p>
      </div>
    </section>
    <section class="developer-console">
      <D18DemoConsole />
    </section>
  </main>
</template>

<style scoped>
.developer-page { width:min(1120px,100%); margin:0 auto; color:#172b45; }
.developer-heading { margin:4px 0 24px; }
.developer-kicker { display:flex; align-items:center; gap:8px; color:#5684b4; font-size:10px; font-weight:800; letter-spacing:1.6px; }
.developer-kicker span { width:7px; height:7px; border-radius:50%; background:#438bd7; box-shadow:0 0 0 4px #e7f1fc; }
.developer-heading h1 { margin:12px 0 7px; color:#172d49; font-size:30px; letter-spacing:-.8px; }
.developer-heading p { max-width:760px; margin:0; color:#77879b; font-size:13px; line-height:1.8; }
.developer-notice { display:flex; gap:12px; align-items:flex-start; padding:16px 18px; border:1px solid #e2eaf3; border-radius:13px; background:#fff; }
.developer-notice-icon { width:32px; height:32px; flex:0 0 32px; display:grid; place-items:center; border-radius:10px; color:#3d78b4; background:#edf4fb; font-size:17px; }
.developer-notice strong { color:#38536e; font-size:12px; }
.developer-notice p { margin:5px 0 0; color:#8291a2; font-size:11px; line-height:1.7; }
.developer-console { margin-top:17px; padding:20px 22px; border:1px solid #e4eaf2; border-radius:17px; background:#fff; box-shadow:0 8px 26px rgba(27,54,86,.035); }
.developer-console :deep(.d18) { margin:0; padding:0; border:0; border-radius:0; background:transparent; }
.developer-console :deep(.panel) { padding:14px; border:1px solid #e6edf4; border-radius:11px; background:#fbfcfe; }
.developer-console :deep(h3) { margin:0 0 6px; color:#203752; font-size:18px; }
.developer-console :deep(p) { color:#718398; font-size:12px; line-height:1.7; }
.developer-console :deep(button) { min-height:34px; padding:7px 11px; border:1px solid #d9e4ef; border-radius:8px; color:#345b81; background:#f8fafc; font-size:11px; }
.developer-console :deep(input) { min-height:34px; padding:7px 9px; border:1px solid #dce5ef; border-radius:8px; }
@media (max-width:760px) { .developer-console { padding:16px; } }
</style>