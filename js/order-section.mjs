import { ORDER_CONFIG, findOffer, offerWhatsAppUrl, orderUpiUri } from "./order-config.mjs";

function copyValue(value) {
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(String(value));
  const area = document.createElement("textarea");
  area.value = String(value);
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.append(area);
  area.select();
  const copied = document.execCommand("copy");
  area.remove();
  if (!copied) throw new Error("copy failed");
  return Promise.resolve();
}

export function initOrderSection(root = document) {
  const section = root.querySelector("#custom-orders");
  if (!section) return false;

  const paymentPanel = root.querySelector("#custom-order-payment");
  const closePanel = root.querySelector("#orderPanelClose");
  const orderLinks = [...root.querySelectorAll(".order-wa[data-order-id]")];
  let selectedOfferId = "";
  let lastTrigger = null;

  if (paymentPanel) paymentPanel.hidden = true;

  const setExpanded = (open, offerId = selectedOfferId) => {
    for (const item of orderLinks) {
      item.setAttribute("aria-expanded", String(open && item.dataset.orderId === offerId));
    }
  };

  const close = () => {
    if (!paymentPanel || paymentPanel.hidden) return;
    paymentPanel.hidden = true;
    document.body.classList.remove("order-modal-open");
    selectedOfferId = "";
    setExpanded(false);
    const trigger = lastTrigger;
    lastTrigger = null;
    if (trigger && typeof trigger.focus === "function") trigger.focus();
  };

  const openOrder = (offer, trigger) => {
    if (!paymentPanel || !offer) return;
    selectedOfferId = offer.id;
    lastTrigger = trigger || null;
    const title = root.querySelector("#orderSelectedTitle");
    const price = root.querySelector("#orderSelectedPrice");
    const desc = root.querySelector("#orderSelectedDesc");
    const wa = root.querySelector("#orderSelectedWhatsApp");
    if (title) title.textContent = offer.title;
    if (price) price.textContent = "किंमत: " + offer.price;
    if (desc) desc.textContent = offer.description + " · डिलिव्हरी: " + offer.delivery;
    const url = offerWhatsAppUrl(offer);
    if (wa) {
      if (url) { wa.href = url; wa.hidden = false; } else { wa.removeAttribute("href"); wa.hidden = true; }
    }
    setExpanded(true, offer.id);
    paymentPanel.hidden = false;
    document.body.classList.add("order-modal-open");
    requestAnimationFrame(() => {
      const focusTarget = closePanel || paymentPanel.querySelector("a, button");
      if (focusTarget) focusTarget.focus();
    });
  };

  for (const link of orderLinks) {
    const offer = findOffer(link.dataset.orderId);
    const url = offer ? offerWhatsAppUrl(offer) : "";
    if (url) {
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.setAttribute("aria-controls", "custom-order-payment");
      link.setAttribute("aria-haspopup", "dialog");
      link.setAttribute("aria-expanded", "false");
      link.addEventListener("click", (event) => {
        event.preventDefault();
        openOrder(offer, link);
      });
    } else {
      link.removeAttribute("href");
      link.setAttribute("aria-disabled", "true");
    }
  }

  if (closePanel) closePanel.addEventListener("click", close);
  if (paymentPanel) {
    paymentPanel.addEventListener("click", (event) => {
      if (event.target === paymentPanel) close();
    });
    paymentPanel.addEventListener("keydown", (event) => {
      if (event.key !== "Tab" || paymentPanel.hidden) return;
      const focusables = [...paymentPanel.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')]
        .filter((item) => item.offsetParent !== null);
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && paymentPanel && !paymentPanel.hidden) {
      event.stopPropagation();
      close();
    }
  });

  const upiTarget = root.querySelector("#orderUpiId");
  if (upiTarget) upiTarget.textContent = ORDER_CONFIG.upiId;
  const payeeTarget = root.querySelector("#orderPayeeName");
  if (payeeTarget) payeeTarget.textContent = ORDER_CONFIG.payeeName;
  const qrLink = root.querySelector("#orderUpiPayLink");
  if (qrLink) qrLink.href = orderUpiUri();
  const qrImage = root.querySelector("#orderUpiQr");
  if (qrImage) qrImage.alt = "UPI पेमेंट QR — " + ORDER_CONFIG.payeeName;

  const delivery = root.querySelector("#orderDeliveryNote");
  if (delivery) delivery.textContent = ORDER_CONFIG.deliveryNote;
  const refund = root.querySelector("#orderRefundNote");
  if (refund) refund.textContent = ORDER_CONFIG.refundNote;
  const payNote = root.querySelector("#orderPaymentNote");
  if (payNote) payNote.textContent = ORDER_CONFIG.paymentNote;

  const copyButton = root.querySelector("#copyOrderUpi");
  const copyStatus = root.querySelector("#orderCopyStatus");
  if (copyButton) {
    copyButton.addEventListener("click", async () => {
      try {
        await copyValue(ORDER_CONFIG.upiId);
        if (copyStatus) copyStatus.textContent = "UPI ID कॉपी झाली.";
      } catch {
        if (copyStatus) copyStatus.textContent = "UPI ID कॉपी करता आली नाही. कृपया हाताने कॉपी करा.";
      }
      if (copyStatus) {
        setTimeout(() => { copyStatus.textContent = ""; }, 3000);
      }
    });
  }
  return true;
}
