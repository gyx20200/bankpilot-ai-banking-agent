// Shared session guard for the Java-backed panels (cards, investments, life events).
//
// Those panels call the agent directly instead of App.vue's req(), so an expired demo
// token used to surface as a raw "银行请求 HTTP 401" line with no way to recover.
// Dispatching one event keeps the behaviour identical across panels: App.vue clears the
// in-memory session and shows the login screen again.
export function notifySessionExpired() {
  window.dispatchEvent(new CustomEvent('bankpilot:session-expired'))
}
