// Keep offline cache updates independent from application initialization.
// A failed IndexedDB/project restore must never block a new service worker version.
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {
    // Offline support is optional; the main app remains usable without it.
  });
}
