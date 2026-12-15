// Update offline assets independently from app initialization. Reload once
// when the refreshed worker takes control so this tab cannot keep using stale modules.
const bootStatus = document.querySelector("#saveStatus");
bootStatus?.classList.add("sw-bootstrap-loaded");

if ("serviceWorker" in navigator) {
  let hadController = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    // First install: this page was loaded fresh from the network, so claiming it needs no reload.
    // Only a page that was already controlled by an older worker reloads to avoid mixed modules.
    if (!hadController) {
      hadController = true;
      return;
    }
    try {
      const key = "mds-sw-reload-v22";
      if (sessionStorage.getItem(key) === "1") return;
      sessionStorage.setItem(key, "1");
    } catch {
      return;
    }
    bootStatus?.classList.add("sw-controller-updated");
    window.location.reload();
  });

  navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" })
    .then(async (registration) => {
      bootStatus?.classList.add("sw-register-complete");
      const installing = registration.installing;
      if (installing) {
        installing.addEventListener("statechange", () => {
          bootStatus?.classList.add(`sw-state-${installing.state}`);
        });
      }
      try {
        await registration.update();
        bootStatus?.classList.add("sw-update-check-complete");
      } catch {
        bootStatus?.classList.add("sw-update-check-failed");
      }
    })
    .catch(() => bootStatus?.classList.add("sw-register-failed"));
}
