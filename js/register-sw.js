// Update offline assets independently from app initialization. When an older
// worker controls this page, force an update and reload once after takeover so
// the current tab cannot keep executing stale cached modules.
const bootStatus = document.querySelector("#saveStatus");
bootStatus?.classList.add("sw-bootstrap-loaded");

if ("serviceWorker" in navigator) {
  const hadController = Boolean(navigator.serviceWorker.controller);
  if (hadController) {
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      try {
        const key = "mds-sw-reload-v16";
        if (sessionStorage.getItem(key) === "1") return;
        sessionStorage.setItem(key, "1");
      } catch {
        return;
      }
      bootStatus?.classList.add("sw-controller-updated");
      window.location.reload();
    }, { once: true });
  }

  navigator.serviceWorker.register("/sw.js")
    .then(async (registration) => {
      bootStatus?.classList.add("sw-register-complete");
      try {
        await registration.update();
        bootStatus?.classList.add("sw-update-check-complete");
      } catch {
        bootStatus?.classList.add("sw-update-check-failed");
      }
      if (hadController && registration.waiting) {
        registration.waiting.postMessage({ type: "SKIP_WAITING" });
      }
    })
    .catch(() => bootStatus?.classList.add("sw-register-failed"));
}
