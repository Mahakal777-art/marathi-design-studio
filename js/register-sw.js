// Keep offline cache updates independent from application initialization.
// Diagnostic classes are non-visual and are used only by browser QA.
if ("serviceWorker" in navigator) {
  document.body?.classList.add("sw-bootstrap-loaded");
  navigator.serviceWorker.register("/sw.js")
    .then(() => document.body?.classList.add("sw-register-complete"))
    .catch(() => document.body?.classList.add("sw-register-failed"));
}
