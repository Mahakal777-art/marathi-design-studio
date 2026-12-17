const byId = (id) => document.getElementById(id);

const panel = byId("offerPublishPanel");

if (panel) {
  let activeOffer = null;
  let pendingCreate = null;
  let templatePacks = new Map();
  let busy = false;
  let qrPanel = null;

  const statusNode = byId("offerStatus");
  const actionIds = ["btnCreateOffer", "btnUpdateOffer", "btnDisableOffer", "btnDeleteOffer"];

  function setStatus(message, state = "info") {
    if (!statusNode) return;
    statusNode.textContent = String(message || "");
    statusNode.dataset.state = state;
  }

  function setBusy(value) {
    busy = Boolean(value);
    panel.setAttribute("aria-busy", String(busy));
    for (const id of actionIds) {
      const button = byId(id);
      if (button && !button.hidden) button.disabled = busy;
    }
  }

  function randomHex(byteLength) {
    if (!globalThis.crypto?.getRandomValues) {
      throw new Error("या ब्राउझरमध्ये सुरक्षित random token तयार करता येत नाही.");
    }
    const bytes = new Uint8Array(byteLength);
    globalThis.crypto.getRandomValues(bytes);
    return Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
  }

  function buildPayload() {
    const expiryValue = byId("offerExpiryDate")?.value || "";
    let expiresAt;
    if (expiryValue) {
      const expiry = new Date(expiryValue + "T23:59:59+05:30");
      if (Number.isNaN(expiry.getTime())) throw new Error("ऑफरची शेवटची तारीख योग्य निवडा.");
      expiresAt = expiry.toISOString();
    }

    const payload = {
      business: {
        name: byId("bizName")?.value.trim() || "",
        owner: byId("bizOwner")?.value.trim() || "",
        phone: byId("bizPhone")?.value.trim() || "",
        address: byId("bizAddress")?.value.trim() || "",
        hours: byId("bizHours")?.value.trim() || "",
      },
      offer: {
        headline: byId("bizHead")?.value.trim() || "",
        description: byId("bizDesc")?.value.trim() || "",
        price: byId("bizPrice")?.value.trim() || "",
        discount: byId("bizBadge")?.value.trim() || "",
        validity: byId("bizValid")?.value.trim() || "",
        template_id: byId("bizTemplatePack")?.value || "retail-new-stock",
      },
    };
    if (expiresAt) payload.offer.expires_at = expiresAt;
    return payload;
  }

  async function readJson(response) {
    let data = {};
    try {
      data = await response.json();
    } catch {
      data = {};
    }
    if (!response.ok) {
      throw Object.assign(new Error(data.error || data.message || "ऑफर विनंती पूर्ण झाली नाही."), {
        status: response.status,
      });
    }
    return data;
  }

  function checkedOfferUrl(raw, slug, suffix = "") {
    if (!/^[a-f0-9]{32}$/.test(String(slug || ""))) {
      throw new Error("सर्व्हरकडून आलेला ऑफर क्रमांक योग्य नाही.");
    }
    const url = new URL(raw, location.origin);
    const expectedPath = "/o/" + slug + suffix;
    if (url.origin !== location.origin || url.pathname !== expectedPath) {
      throw new Error("सर्व्हरकडून आलेली ऑफर लिंक सुरक्षित origin शी जुळत नाही.");
    }
    return url.href;
  }

  function renderOffer() {
    if (!activeOffer) return;
    const result = byId("offerLinkResult");
    const publicLink = byId("offerPublicLink");
    const posterLink = byId("btnDownloadOfferPoster");
    const tokenPanel = byId("offerOwnerTokenPanel");
    const tokenValue = byId("offerOwnerTokenValue");

    publicLink.href = activeOffer.url;
    publicLink.textContent = activeOffer.url;
    posterLink.href = activeOffer.posterUrl;
    posterLink.download = "marathi-offer-" + activeOffer.slug + ".svg";
    tokenValue.textContent = activeOffer.ownerToken;
    result.hidden = false;
    tokenPanel.hidden = false;
    byId("btnCreateOffer").hidden = true;
    byId("btnUpdateOffer").hidden = false;
    byId("btnDisableOffer").hidden = false;
    byId("btnDeleteOffer").hidden = false;
    byId("btnDisableOffer").disabled = busy || activeOffer.state === "disabled";
    byId("btnUpdateOffer").textContent = activeOffer.state === "disabled" ? "ऑफर पुन्हा प्रकाशित करा" : "ऑफर अपडेट";

    if (!qrPanel) {
      qrPanel = document.createElement("div");
      qrPanel.id = "offerQrPreview";
      qrPanel.className = "offer-qr-preview";
      const label = document.createElement("p");
      label.textContent = "ऑफरचा QR कोड";
      const image = document.createElement("img");
      image.id = "offerQrImage";
      image.width = 160;
      image.height = 160;
      image.loading = "lazy";
      image.alt = "सार्वजनिक ऑफरचा QR कोड";
      const download = document.createElement("a");
      download.id = "btnDownloadOfferQr";
      download.className = "btn btn-outline btn-sm";
      download.textContent = "QR डाउनलोड करा";
      qrPanel.append(label, image, download);
      result.append(qrPanel);
    }
    const qrUrl = activeOffer.url + "/qr.svg";
    const qrImage = byId("offerQrImage");
    qrImage.src = qrUrl;
    const qrDownload = byId("btnDownloadOfferQr");
    qrDownload.href = qrUrl;
    qrDownload.download = "marathi-offer-" + activeOffer.slug + "-qr.svg";
  }

  function clearOffer() {
    activeOffer = null;
    pendingCreate = null;
    byId("offerLinkResult").hidden = true;
    byId("offerOwnerTokenPanel").hidden = true;
    byId("offerOwnerTokenValue").textContent = "";
    byId("offerPublicLink").removeAttribute("href");
    byId("btnDownloadOfferPoster").removeAttribute("href");
    byId("btnCreateOffer").hidden = false;
    byId("btnUpdateOffer").hidden = true;
    byId("btnDisableOffer").hidden = true;
    byId("btnDeleteOffer").hidden = true;
    if (qrPanel) {
      qrPanel.remove();
      qrPanel = null;
    }
  }

  async function copyText(value, successMessage) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard API unavailable");
      await navigator.clipboard.writeText(value);
      setStatus(successMessage, "success");
    } catch {
      window.prompt("खालील मजकूर कॉपी करा:", value);
      setStatus("लिंक/कोड कॉपी करण्यासाठी prompt वापरा.", "warning");
    }
  }

  async function createOffer() {
    if (busy || activeOffer) return;
    let payload;
    try {
      payload = buildPayload();
    } catch (error) {
      setStatus(error.message, "error");
      return;
    }

    const fingerprint = JSON.stringify(payload);
    if (pendingCreate && pendingCreate.fingerprint !== fingerprint) {
      setStatus("मागील प्रकाशन विनंतीचा निकाल निश्चित झालेला नाही. duplicate ऑफर टाळण्यासाठी त्याच तपशीलांसह पुन्हा प्रयत्न करा; नवीन तपशीलांसाठी पृष्ठ रीलोड करा.", "warning");
      return;
    }
    if (!pendingCreate) {
      try {
        pendingCreate = {
          ownerToken: randomHex(32),
          idempotencyKey: randomHex(16),
          payload,
          fingerprint,
        };
      } catch (error) {
        setStatus(error.message, "error");
        return;
      }
    }

    setBusy(true);
    setStatus("ऑफर सुरक्षितपणे प्रकाशित होत आहे…");
    try {
      const response = await fetch("/api/offers", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "content-type": "application/json",
          "Idempotency-Key": pendingCreate.idempotencyKey,
        },
        body: JSON.stringify({ ...pendingCreate.payload, owner_token: pendingCreate.ownerToken }),
      });
      const data = await readJson(response);
      const slug = String(data.slug || "");
      const url = checkedOfferUrl(data.url, slug);
      const posterUrl = checkedOfferUrl(data.poster_url, slug, "/poster.svg");
      activeOffer = { slug, url, posterUrl, ownerToken: pendingCreate.ownerToken, state: "published" };
      pendingCreate = null;
      renderOffer();
      setStatus("ऑफर प्रकाशित झाली. सार्वजनिक लिंक आणि एकदाच दाखवलेला व्यवस्थापन कोड सुरक्षित ठेवा.", "success");
    } catch (error) {
      if (error.status >= 400 && error.status < 500 && error.status !== 409 && error.status !== 429) {
        pendingCreate = null;
      }
      setStatus(error.message || "ऑफर प्रकाशित करता आली नाही.", "error");
    } finally {
      setBusy(false);
      if (activeOffer) renderOffer();
    }
  }

  async function updateOffer() {
    if (busy || !activeOffer) return;
    let payload;
    try {
      payload = buildPayload();
    } catch (error) {
      setStatus(error.message, "error");
      return;
    }
    setBusy(true);
    setStatus("ऑफर अपडेट होत आहे…");
    try {
      const response = await fetch("/api/offers/" + activeOffer.slug, {
        method: "PUT",
        credentials: "same-origin",
        headers: {
          "content-type": "application/json",
          "X-Offer-Edit-Token": activeOffer.ownerToken,
        },
        body: JSON.stringify(payload),
      });
      const data = await readJson(response);
      activeOffer.url = checkedOfferUrl(data.url, activeOffer.slug);
      activeOffer.state = "published";
      renderOffer();
      setStatus("ऑफर अपडेट करून पुन्हा प्रकाशित केली.", "success");
    } catch (error) {
      setStatus(error.message || "ऑफर अपडेट करता आली नाही.", "error");
    } finally {
      setBusy(false);
      if (activeOffer) renderOffer();
    }
  }

  async function disableOffer() {
    if (busy || !activeOffer || activeOffer.state === "disabled") return;
    if (!window.confirm("ही सार्वजनिक ऑफर बंद करायची आहे का?")) return;
    setBusy(true);
    setStatus("ऑफर बंद होत आहे…");
    try {
      const response = await fetch("/api/offers/" + activeOffer.slug + "/disable", {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-Offer-Edit-Token": activeOffer.ownerToken },
      });
      await readJson(response);
      activeOffer.state = "disabled";
      renderOffer();
      setStatus("ऑफर बंद केली. सार्वजनिक लिंक आता उपलब्ध नाही.", "success");
    } catch (error) {
      setStatus(error.message || "ऑफर बंद करता आली नाही.", "error");
    } finally {
      setBusy(false);
      if (activeOffer) renderOffer();
    }
  }

  async function deleteOffer() {
    if (busy || !activeOffer) return;
    if (!window.confirm("ही ऑफर कायमची हटवायची आहे का? ही कृती पूर्ववत करता येणार नाही.")) return;
    setBusy(true);
    setStatus("ऑफर हटवत आहे…");
    try {
      const response = await fetch("/api/offers/" + activeOffer.slug + "/delete", {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-Offer-Edit-Token": activeOffer.ownerToken },
      });
      await readJson(response);
      clearOffer();
      setStatus("ऑफर कायमची हटवली.", "success");
    } catch (error) {
      setStatus(error.message || "ऑफर हटवता आली नाही.", "error");
    } finally {
      setBusy(false);
      if (activeOffer) renderOffer();
    }
  }

  async function loadTemplatePacks() {
    try {
      const response = await fetch("/api/templates", { credentials: "same-origin", cache: "no-store" });
      const data = await readJson(response);
      templatePacks = new Map((Array.isArray(data.packs) ? data.packs : []).map((pack) => [pack.id, pack]));
    } catch {
      setStatus("टेम्पलेट यादी उपलब्ध नाही. तुम्ही तपशील स्वतः भरून ऑफर प्रकाशित करू शकता.", "warning");
    }
  }

  byId("btnCreateOffer")?.addEventListener("click", createOffer);
  byId("btnUpdateOffer")?.addEventListener("click", updateOffer);
  byId("btnDisableOffer")?.addEventListener("click", disableOffer);
  byId("btnDeleteOffer")?.addEventListener("click", deleteOffer);
  byId("btnCopyOfferLink")?.addEventListener("click", () => {
    if (activeOffer) void copyText(activeOffer.url, "सार्वजनिक ऑफर लिंक कॉपी झाली.");
  });
  byId("btnShareOfferLink")?.addEventListener("click", async () => {
    if (!activeOffer) return;
    try {
      if (navigator.share) {
        await navigator.share({ title: "मराठी ऑफर", text: byId("bizHead")?.value || "ऑफर पहा", url: activeOffer.url });
        setStatus("ऑफर शेअर केली.", "success");
      } else {
        await copyText(activeOffer.url, "शेअर करण्यासाठी लिंक कॉपी झाली.");
      }
    } catch (error) {
      if (error?.name !== "AbortError") setStatus("शेअर करता आले नाही.", "warning");
    }
  });
  byId("btnCopyOfferOwnerToken")?.addEventListener("click", () => {
    if (activeOffer) void copyText(activeOffer.ownerToken, "व्यवस्थापन कोड कॉपी झाला.");
  });
  byId("bizApplyTemplatePack")?.addEventListener("click", () => {
    const id = byId("bizTemplatePack")?.value || "retail-new-stock";
    const pack = templatePacks.get(id);
    if (!pack) {
      setStatus("निवडलेले टेम्पलेट उपलब्ध नाही. तपशील स्वतः भरा.", "warning");
      return;
    }
    for (const [fieldId, value] of [["bizHead", pack.headline], ["bizDesc", pack.description], ["bizBadge", pack.badge]]) {
      const field = byId(fieldId);
      if (field) {
        field.value = value || "";
        field.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }
    setStatus("टेम्पलेटचा मजकूर भरला. प्रकाशित करण्यापूर्वी तपशील तपासा.", "success");
  });

  void loadTemplatePacks();
}
