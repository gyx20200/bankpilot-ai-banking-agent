<script setup>
import { computed } from "vue";

const props = defineProps({
  conversations: { type: Array, default: () => [] },
  activeConversationId: { type: String, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
  activeView: { type: String, default: "chat" },
  connected: { type: Boolean, default: false },
  userName: { type: String, default: "" },
});

const emit = defineEmits(["create", "select", "navigate", "tasks"]);
const hasConversations = computed(() => props.conversations.length > 0);

function formatTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
</script>

<template>
  <aside class="bp-sidebar" aria-label="BankPilot 主导航">
    <div class="sidebar-brand">
      <div class="sidebar-brand-mark" aria-hidden="true">
        <svg viewBox="0 0 40 40" role="img">
          <path d="M7 25.5C14.5 24.5 22 13.5 33 7.5C31.8 18.8 25 27.6 16.8 28.5C14.8 32 11.6 34 7 34C9.8 28.2 14.1 23.8 21.2 19.2C15.7 21.2 10.8 24.1 7 28.1Z" fill="currentColor"/>
          <path d="M10 30.5C16.3 25.5 22.5 21.4 30.5 16.5" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" opacity=".9"/>
        </svg>
      </div>
      <div class="sidebar-brand-copy">
        <strong>BankPilot</strong>
        <span>AI BANKING</span>
      </div>
    </div>

    <button
      type="button"
      class="sidebar-new-chat"
      :disabled="loading"
      @click="emit('create')"
    >
      <span aria-hidden="true">＋</span>
      <span>新建对话</span>
    </button>

    <nav class="sidebar-navigation" aria-label="工作空间">
      <p class="sidebar-section-label">工作空间</p>
      <button
        type="button"
        class="sidebar-nav-item"
        :class="{ active: activeView === 'chat' }"
        :aria-current="activeView === 'chat' ? 'page' : undefined"
        @click="emit('navigate', 'chat')"
      >
        <span class="sidebar-nav-symbol" aria-hidden="true">◉</span>
        <span>AI 助手</span>
      </button>
      <button
        type="button"
        class="sidebar-nav-item"
        :class="{ active: activeView === 'business' }"
        :aria-current="activeView === 'business' ? 'page' : undefined"
        @click="emit('navigate', 'business')"
      >
        <span class="sidebar-nav-symbol" aria-hidden="true">▦</span>
        <span>业务中心</span>
      </button>
      <button type="button" class="sidebar-nav-item" @click="emit('tasks')">
        <span class="sidebar-nav-symbol" aria-hidden="true">▤</span>
        <span>任务中心</span>
        <span class="sidebar-nav-arrow" aria-hidden="true">↗</span>
      </button>

      <p class="sidebar-section-label sidebar-tools-label">工具</p>
      <button
        type="button"
        class="sidebar-nav-item"
        :class="{ active: activeView === 'developer' }"
        :aria-current="activeView === 'developer' ? 'page' : undefined"
        @click="emit('navigate', 'developer')"
      >
        <span class="sidebar-nav-symbol" aria-hidden="true">⌘</span>
        <span>开发者工具</span>
      </button>
    </nav>

    <section v-if="activeView === 'chat'" class="sidebar-history" aria-label="最近对话">
      <div class="sidebar-history-heading">
        <span class="sidebar-section-label">最近对话</span>
        <span class="sidebar-history-count">{{ conversations.length }}</span>
      </div>
      <p v-if="loading" class="sidebar-state">正在加载会话…</p>
      <p v-else-if="error" class="sidebar-error" role="alert">{{ error }}</p>
      <p v-else-if="!hasConversations" class="sidebar-state">还没有对话记录</p>
      <ul v-else class="sidebar-conversation-list">
        <li v-for="item in conversations" :key="item.conversationId">
          <button
            type="button"
            class="sidebar-conversation-item"
            :class="{ active: item.conversationId === activeConversationId }"
            :disabled="loading"
            :aria-current="item.conversationId === activeConversationId ? 'page' : undefined"
            @click="emit('select', item.conversationId)"
          >
            <span class="conversation-item-title">{{ item.title || "未命名会话" }}</span>
            <span class="conversation-item-time">{{ formatTime(item.updatedAt || item.createdAt) }}</span>
          </button>
        </li>
      </ul>
    </section>

    <div class="sidebar-footer">
      <div class="sidebar-connection">
        <span class="sidebar-connection-dot" :class="{ offline: !connected }"></span>
        <span>{{ connected ? "银行服务已连接" : "银行服务未连接" }}</span>
      </div>
      <div class="sidebar-user">
        <span class="sidebar-user-avatar">{{ (userName || "B").slice(0, 1) }}</span>
        <span class="sidebar-user-name">{{ userName || "当前账户" }}</span>
        <span class="sidebar-user-menu" aria-hidden="true">···</span>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.bp-sidebar {
  width: 264px;
  flex: 0 0 264px;
  height: 100vh;
  height: 100dvh;
  min-height: 0;
  padding: 25px 17px 17px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  color: #dbe7f5;
  background: #12243a;
  border-right: 1px solid rgba(255,255,255,.045);
  overflow: hidden;
}
.sidebar-brand { display:flex; align-items:center; gap:11px; padding:0 9px 8px; }
.sidebar-brand-mark { width:39px; height:39px; display:grid; place-items:center; border-radius:12px; color:#fff; background:linear-gradient(145deg,#3d91ec,#1d64bf); box-shadow:0 7px 18px rgba(10,74,148,.28); }
.sidebar-brand-mark svg { width:30px; height:30px; }
.sidebar-brand-copy { display:grid; gap:3px; }
.sidebar-brand-copy strong { color:#fff; font-size:19px; letter-spacing:-.55px; font-weight:760; }
.sidebar-brand-copy span { color:#88a2bf; font-size:9px; letter-spacing:1.7px; font-weight:750; }
.sidebar-new-chat { width:100%; min-height:43px; display:flex; align-items:center; justify-content:center; gap:9px; border:1px solid rgba(154,190,229,.23); border-radius:11px; color:#f4f8fd; background:#1e3856; font-size:13px; font-weight:650; transition:background .18s,border-color .18s,transform .18s; }
.sidebar-new-chat span:first-child { font-size:19px; line-height:1; color:#9bc9ff; }
.sidebar-new-chat:hover:not(:disabled) { background:#274a70; border-color:rgba(154,190,229,.42); transform:translateY(-1px); }
.sidebar-navigation { display:grid; gap:5px; }
.sidebar-section-label { margin:4px 9px 7px; color:#829ab5; font-size:10px; font-weight:750; letter-spacing:1.2px; text-transform:uppercase; }
.sidebar-nav-item { min-height:43px; width:100%; display:flex; align-items:center; gap:12px; padding:0 12px; border:1px solid transparent; border-radius:10px; color:#b8c8da; background:transparent; text-align:left; font-size:12px; font-weight:580; transition:background .16s,color .16s,border-color .16s; }
.sidebar-nav-item:hover { color:#fff; background:rgba(255,255,255,.055); }
.sidebar-nav-item.active { color:#fff; background:#24486c; border-color:rgba(139,190,246,.12); box-shadow:inset 3px 0 #69aaf0; }
.sidebar-nav-symbol { width:19px; text-align:center; color:#91b8df; font-size:17px; line-height:1; }
.sidebar-nav-item.active .sidebar-nav-symbol { color:#c5e1ff; }
.sidebar-nav-arrow { margin-left:auto; color:#7e9ab8; font-size:12px; }
.sidebar-tools-label { margin-top:17px; }
.sidebar-history { min-height:0; flex:1; display:flex; flex-direction:column; overflow:hidden; border-top:1px solid rgba(199,219,241,.12); padding-top:16px; }
.sidebar-history-heading { display:flex; align-items:center; justify-content:space-between; }
.sidebar-history-heading .sidebar-section-label { margin:0 9px 10px; }
.sidebar-history-count { min-width:21px; padding:2px 6px; border-radius:20px; color:#9fb6ce; background:rgba(255,255,255,.07); font-size:10px; text-align:center; }
.sidebar-state,.sidebar-error { margin:8px 9px; color:#829ab5; font-size:11px; line-height:1.6; }
.sidebar-error { color:#f0a6a6; }
.sidebar-conversation-list { list-style:none; display:grid; align-content:start; gap:4px; margin:0; padding:0 2px 8px; overflow-y:auto; scrollbar-width:thin; scrollbar-color:#45617f transparent; }
.sidebar-conversation-item { width:100%; display:grid; gap:5px; padding:10px 11px; border:1px solid transparent; border-radius:9px; color:#bdcddd; background:transparent; text-align:left; transition:background .16s,border-color .16s; }
.sidebar-conversation-item:hover,.sidebar-conversation-item.active { color:#fff; background:rgba(255,255,255,.075); border-color:rgba(190,216,244,.1); }
.conversation-item-title { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:11px; font-weight:600; }
.conversation-item-time { color:#8098b2; font-size:10px; }
.sidebar-footer { display:grid; gap:13px; padding:13px 7px 0; border-top:1px solid rgba(199,219,241,.12); }
.sidebar-connection { display:flex; align-items:center; gap:8px; color:#91a9c3; font-size:10px; }
.sidebar-connection-dot { width:7px; height:7px; border-radius:50%; background:#48c49d; box-shadow:0 0 0 3px rgba(72,196,157,.12); }
.sidebar-connection-dot.offline { background:#e5a85f; box-shadow:0 0 0 3px rgba(229,168,95,.12); }
.sidebar-user { display:flex; align-items:center; gap:9px; min-width:0; }
.sidebar-user-avatar { width:30px; height:30px; flex:0 0 30px; display:grid; place-items:center; border-radius:10px; color:#d8eaff; background:#294969; font-size:12px; font-weight:750; }
.sidebar-user-name { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:#d6e1ed; font-size:11px; }
.sidebar-user-menu { margin-left:auto; color:#829ab5; letter-spacing:2px; }
@media (max-width: 820px) {
  .bp-sidebar {
    display:grid;
    grid-template-columns:minmax(0,1fr) auto;
    grid-template-areas:"brand new" "nav nav" "history history";
    align-items:center;
    width:100%;
    height:auto;
    min-height:0;
    flex:0 0 auto;
    padding:10px 14px 8px;
    gap:8px;
    overflow:visible;
  }
  .sidebar-brand { grid-area:brand; padding:0 2px; }
  .sidebar-brand-mark { width:32px; height:32px; border-radius:10px; }
  .sidebar-brand-mark svg { width:25px; height:25px; }
  .sidebar-brand-copy strong { font-size:16px; }
  .sidebar-brand-copy span { font-size:8px; }
  .sidebar-new-chat { grid-area:new; width:auto; min-height:34px; padding:0 12px; margin:0; font-size:11px; }
  .sidebar-navigation { grid-area:nav; display:flex; align-items:center; gap:5px; overflow-x:auto; }
  .sidebar-section-label,.sidebar-tools-label { display:none; }
  .sidebar-nav-item { width:auto; min-width:max-content; min-height:34px; padding:0 11px; gap:7px; font-size:11px; }
  .sidebar-nav-symbol { font-size:14px; }
  .sidebar-history { grid-area:history; max-height:64px; flex:0 0 auto; padding-top:7px; }
  .sidebar-history-heading { display:none; }
  .sidebar-conversation-list { display:flex; gap:6px; overflow-x:auto; overflow-y:hidden; }
  .sidebar-conversation-list li { flex:0 0 155px; }
  .sidebar-conversation-item { padding:7px 9px; }
  .sidebar-footer { display:none; }
}
</style>