import { applyTranslations, getLanguage, setLanguage, t } from "./i18n.mjs";

const $ = (selector) => document.querySelector(selector);
const params = new URLSearchParams(location.search);
const PLANS = ["pro_monthly", "pro_yearly"];
let language = getLanguage();
let activeView = "loading";
let currentPlan = PLANS.includes(params.get("plan")) ? params.get("plan") : "";
let currentIntent = null;
let checkoutPhase = "pay";
let currentStatus = null;
let countdownTimer = null;
let toastTimer = null;
let submittingUtr = false;
let errorState = null;

function money(paise) {
  return "₹" + (Number(paise || 0) / 100).toFixed(2);
}

function exactAmountText(paise) {
  return (Number(paise || 0) / 100).toFixed(2);
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(Number(value));
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(language === "mr" ? "mr-IN" : "en-IN", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function showToast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), 2200);
}

async function copyText(text, successMessage) {
  try {
    await navigator.clipboard.writeText(String(text));
    showToast(successMessage);
  } catch {
    const area = document.createElement("textarea");
    area.value = String(text);
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.append(area);
    area.select();
    try {
      if (document.execCommand("copy")) showToast(successMessage);
    } finally {
      area.remove();
    }
  }
}

function setView(view) {
  activeView = view;
  for (const [id, name] of [["loadingState", "loading"], ["signInState", "signIn"], ["planState", "plan"], ["errorState", "error"], ["checkoutState", "checkout"], ["statusState", "status"]]) {
    $(`#${id}`).hidden = name !== view;
  }
}

function setError(keyOrMessage, raw = false) {
  errorState = { keyOrMessage, raw };
  $("#errorMessage").textContent = raw ? keyOrMessage : t(keyOrMessage, language);
  setView("error");
}

function refreshLanguageUi() {
  document.documentElement.lang = language;
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.setAttribute("aria-pressed", String(button.dataset.lang === language));
  }
  applyTranslations(document, language);
  if (activeView === "error" && errorState) setError(errorState.keyOrMessage, errorState.raw);
  if (activeView === "status" && currentStatus) renderStatus(currentStatus);
  if (activeView === "checkout" && currentIntent) renderCheckout(currentIntent, checkoutPhase);
}

function setLanguageAndRefresh(next) {
  language = setLanguage(next);
  refreshLanguageUi();
}

function setStepper(phase, error = false) {
  const order = ["pay", "utr", "pending"];
  const currentIndex = order.indexOf(phase);
  for (const item of document.querySelectorAll("#stepper li")) {
    const index = order.indexOf(item.dataset.step);
    let state = index < currentIndex ? "complete" : index === currentIndex ? "current" : "upcoming";
    if (error && index === currentIndex) state = "error";
    item.dataset.state = state;
  }
}

function startCountdown(expiresAt) {
  clearInterval(countdownTimer);
  const element = $("#countdown");
  const end = Number(expiresAt) || Date.now() + 24 * 3600000;
  function update() {
    const remaining = Math.max(0, end - Date.now());
    if (remaining <= 0) {
      element.dataset.expired = "true";
      element.textContent = t("countdown_expired", language);
      clearInterval(countdownTimer);
      if (activeView === "checkout" && checkoutPhase === "pay") {
        $("#paidButton").disabled = true;
        for (const link of ["#upiPayLink", "#upiPayLinkMobile"]) {
          link.setAttribute("aria-disabled", "true");
          link.tabIndex = -1;
        }
      }
      return;
    }
    element.dataset.expired = "false";
    const totalSeconds = Math.floor(remaining / 1000);
    const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
    const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
    const seconds = String(totalSeconds % 60).padStart(2, "0");
    element.textContent = t("countdown_label", language) + " " + hours + ":" + minutes + ":" + seconds;
  }
  update();
  countdownTimer = setInterval(update, 1000);
}

function renderCheckout(intent, phase = "pay") {
  currentIntent = intent;
  checkoutPhase = phase;
  setView("checkout");

  const amount = money(intent.amount_paise);
  const amountPlain = exactAmountText(intent.amount_paise);
  $("#exactAmount").textContent = amount;
  $("#payeeName").textContent = intent.payee_name || "—";
  $("#upiId").textContent = intent.upi_vpa || "—";
  $("#orderRef").textContent = intent.payment_ref || "—";
  $("#qrImage").src = "/api/payments/" + encodeURIComponent(intent.payment_ref) + "/qr.svg";
  $("#qrImage").alt = t("qr_alt", language);
  for (const link of ["#upiPayLink", "#upiPayLinkMobile"]) {
    const element = $(link);
    element.href = intent.upi_uri || "#";
    element.setAttribute("aria-disabled", "false");
    element.tabIndex = 0;
  }
  $("#paidButton").disabled = false;
  $("#viewStatusLink").href = "/checkout.html?ref=" + encodeURIComponent(intent.payment_ref);
  $("#pendingNote").textContent = t(intent.expired ? "pending_note_late" : "pending_note", language);

  if (phase === "pending") {
    $("#payActions").hidden = true;
    $("#utrStep").hidden = true;
    $("#pendingStep").hidden = false;
    setStepper("pending");
    $("#pendingNote").textContent = t(intent.late_submission ? "pending_note_late" : "pending_note", language);
  } else if (phase === "utr") {
    $("#payActions").hidden = true;
    $("#utrStep").hidden = false;
    $("#pendingStep").hidden = true;
    setStepper("utr");
  } else {
    $("#payActions").hidden = false;
    $("#utrStep").hidden = true;
    $("#pendingStep").hidden = true;
    setStepper("pay");
  }

  $("#copyAmountButton").onclick = () => copyText(amountPlain, t("copied", language));
  $("#copyUpiButton").onclick = () => copyText(intent.upi_vpa || "", t("copied", language));
  $("#copyRefButton").onclick = () => copyText(intent.payment_ref || "", t("copied", language));
  startCountdown(intent.expires_at);
}

async function startPayment(planCode) {
  currentPlan = planCode;
  errorState = null;
  setView("loading");
  const slug = params.get("offer") || localStorage.getItem("mds_active_offer_slug") || "";
  const token = slug ? localStorage.getItem("mds_offer_owner_" + slug) : "";
  if (!slug || !/^[a-f0-9]{32}$/i.test(slug) || !/^[a-f0-9]{64}$/i.test(token || "")) {
    setError("error_no_auth");
    return;
  }
  try {
    const response = await fetch("/api/offers/" + slug + "/payments", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Offer-Edit-Token": token },
      body: JSON.stringify({ plan_code: planCode })
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 403) {
        setError("error_no_auth");
        return;
      }
      setError(data.error || t("error_title", language), Boolean(data.error));
      return;
    }
    const intent = { ...data, expires_at: Number(data.expires_at) || Date.now() + 24 * 3600000 };
    renderCheckout(intent, intent.utr_submitted ? "pending" : "pay");
  } catch {
    setError("error_network");
  }
}

async function submitUtr(event) {
  event.preventDefault();
  if (submittingUtr || !currentIntent) return;
  const input = $("#utrInput");
  const error = $("#utrError");
  const button = $("#utrSubmitButton");
  const raw = input.value.replace(/\s+/g, "");
  input.value = raw;
  if (!raw) {
    error.textContent = t("utr_error_required", language);
    input.setAttribute("aria-invalid", "true");
    input.focus();
    return;
  }
  if (!/^\d{12}$/.test(raw)) {
    error.textContent = t("utr_error_format", language);
    input.setAttribute("aria-invalid", "true");
    input.focus();
    return;
  }
  error.textContent = "";
  input.setAttribute("aria-invalid", "false");
  submittingUtr = true;
  button.disabled = true;
  button.textContent = t("utr_submitting", language);
  try {
    const response = await fetch("/api/payments/" + encodeURIComponent(currentIntent.payment_ref) + "/utr", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ utr: raw })
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const duplicate = response.status === 409 && /UTR|already|used|changed/i.test(String(data.error || ""));
      error.textContent = duplicate ? t("utr_error_duplicate", language) : t("utr_error_generic", language);
      input.setAttribute("aria-invalid", "true");
      if (!duplicate) setStepper("utr", true);
      return;
    }
    const expired = Number(currentIntent.expires_at) > 0 && Number(currentIntent.expires_at) <= Date.now();
    const next = { ...currentIntent, utr_submitted: true, late_submission: expired };
    renderCheckout(next, "pending");
  } catch {
    error.textContent = t("utr_error_generic", language);
    input.setAttribute("aria-invalid", "true");
  } finally {
    submittingUtr = false;
    button.disabled = false;
    button.textContent = t("utr_submit", language);
  }
}

function statusTone(state) {
  if (state === "approved") return "success";
  if (state === "rejected" || state === "reversed") return "danger";
  if (state === "pending" || state === "expired" || state === "late_payable") return "warning";
  return "accent";
}

function pillClass(tone) {
  return "pill " + ({ success: "pill-success", danger: "pill-danger", warning: "pill-warning", accent: "pill-accent" }[tone] || "");
}

function timelineStep(state, kind, hasUtr, stateKey) {
  if (kind === "created") return { state: "complete", note: formatDate(state.created_at) };
  if (kind === "utr") {
    if (hasUtr) return { state: "complete", note: formatDate(state.utr_submitted_at) };
    if (stateKey === "pending") return { state: "current", note: t("status_step_pending", language) };
    return { state: "upcoming", note: t("status_step_pending", language) };
  }
  if (stateKey === "approved") return { state: "complete", note: formatDate(state.verified_at) };
  if (stateKey === "rejected") return { state: "error", note: t("status_step_rejected", language) };
  if (stateKey === "submitted" || stateKey === "late_payable") return { state: "current", note: t("status_step_pending", language) };
  if (stateKey === "reversed") return { state: "error", note: t("state_reversed", language) };
  return { state: "upcoming", note: t("status_step_pending", language) };
}

function renderStatus(data) {
  currentStatus = data;
  setView("status");
  $("#statusLoading").hidden = true;
  $("#statusError").hidden = true;
  $("#statusContent").hidden = false;

  const stateKey = data.state || "pending";
  const tone = statusTone(stateKey);
  const banner = $("#statusBanner");
  banner.dataset.tone = tone;
  $("#statusPill").className = pillClass(tone);
  $("#statusPill").textContent = t("state_" + stateKey, language);
  $("#statusHeading").textContent = t("state_" + stateKey, language);
  $("#statusNote").textContent = t("state_note_" + stateKey, language);
  $("#statusAmount").textContent = money(data.amount_paise);
  $("#statusRef").textContent = data.payment_ref || "—";
  $("#statusCreated").textContent = formatDate(data.created_at);
  $("#statusUtrTime").textContent = data.utr_submitted_at ? formatDate(data.utr_submitted_at) : "—";
  $("#statusExpires").textContent = formatDate(data.expires_at);

  const reason = stateKey === "rejected" ? data.rejection_reason : stateKey === "reversed" ? data.reversal_note : "";
  $("#statusReasonBox").hidden = !reason;
  $("#statusReason").textContent = reason || "";

  const steps = [
    { kind: "created", label: t("status_step_created", language) },
    { kind: "utr", label: t("status_step_utr", language) },
    { kind: "review", label: t("status_step_review", language) }
  ];
  const timeline = $("#statusTimeline");
  timeline.replaceChildren();
  for (const step of steps) {
    const result = timelineStep(data, step.kind, Boolean(data.utr_submitted), stateKey);
    const item = document.createElement("li");
    item.dataset.state = result.state;
    const dot = document.createElement("span");
    dot.className = "timeline-dot";
    dot.setAttribute("aria-hidden", "true");
    dot.textContent = result.state === "complete" ? "✓" : result.state === "error" ? "!" : "";
    const strong = document.createElement("strong");
    strong.textContent = step.label;
    const small = document.createElement("small");
    small.textContent = result.note;
    item.append(dot, strong, small);
    timeline.append(item);
  }

  const support = $("#supportLink");
  const supportUrl = typeof data.support_url === "string" ? data.support_url.trim() : "";
  if (/^https?:\/\//i.test(supportUrl)) {
    support.href = supportUrl;
    support.hidden = false;
  } else {
    support.hidden = true;
  }
}

async function loadStatus(ref) {
  errorState = null;
  setView("status");
  $("#statusLoading").hidden = false;
  $("#statusContent").hidden = true;
  $("#statusError").hidden = true;
  try {
    const response = await fetch("/api/payments/" + encodeURIComponent(ref));
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      $("#statusLoading").hidden = true;
      $("#statusError").hidden = false;
      $("#statusErrorMessage").textContent = data.error || t("status_error", language);
      return;
    }
    renderStatus(data);
  } catch {
    $("#statusLoading").hidden = true;
    $("#statusError").hidden = false;
    $("#statusErrorMessage").textContent = t("status_error", language);
  }
}

function bindEvents() {
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => setLanguageAndRefresh(button.dataset.lang));
  }
  for (const button of document.querySelectorAll("[data-start-plan]")) {
    button.addEventListener("click", () => void startPayment(button.dataset.startPlan));
  }
  $("#retryButton").addEventListener("click", () => {
    if (currentPlan) void startPayment(currentPlan);
    else {
      setView("plan");
    }
  });
  $("#paidButton").addEventListener("click", () => {
    if (!currentIntent) return;
    checkoutPhase = "utr";
    $("#payActions").hidden = true;
    $("#utrStep").hidden = false;
    $("#pendingStep").hidden = true;
    setStepper("utr");
    $("#utrInput").focus();
  });
  $("#utrForm").addEventListener("submit", submitUtr);
  $("#statusRefreshButton").addEventListener("click", () => {
    const ref = params.get("ref");
    if (ref) void loadStatus(ref);
  });
}

function start() {
  bindEvents();
  refreshLanguageUi();
  const ref = params.get("ref");
  if (ref) {
    if (!/^MDS-[A-F0-9]{24}$/i.test(ref)) {
      setView("status");
      $("#statusLoading").hidden = true;
      $("#statusError").hidden = false;
      $("#statusErrorMessage").textContent = t("status_error", language);
      return;
    }
    void loadStatus(ref.toUpperCase());
    return;
  }
  if (!currentPlan) {
    setView("plan");
    return;
  }
  void startPayment(currentPlan);
}

start();
