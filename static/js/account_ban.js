(() => {
  if (window.accountBanInitialized) return;
  window.accountBanInitialized = true;
  const script = document.currentScript;
  const dialog = document.getElementById("accountBanDialog");
  const notice = document.getElementById("accountBanNotice");
  let busy = false;

  /** Показывает количество и пояснение только для соответствующих вариантов. */
  function updateFields(root) {
    const form = root.querySelector("[data-ban-form]");
    if (!form || form.elements.confirmation) return;
    const amount = form.elements.amount;
    const explanation = form.elements.explanation;
    const indefinite = form.elements.unit.value === "indefinite";
    amount.closest("p").hidden = indefinite;
    amount.disabled = indefinite;
    amount.required = !indefinite;
    const other = form.elements.reason.value === "other";
    explanation.required = other;
  }

  /** Загружает и заменяет только содержимое диалога, не трогая шапку и видеоплеер. */
  async function load(url, body) {
    if (busy) return;
    busy = true;
    dialog.querySelectorAll("button").forEach(button => { button.disabled = true; });
    try {
      const response = await fetch(url, {
        method: body ? "POST" : "GET", body, headers: {Accept: "application/json"}, credentials: "same-origin",
      });
      if (!response.ok && response.status !== 400) throw new Error("Нет доступа или не удалось выполнить запрос.");
      const result = await response.json();
      if (!result.html) throw new Error("Не удалось получить форму.");
      dialog.innerHTML = result.html;
      updateFields(dialog);
      if (!dialog.open) dialog.showModal();
      dialog.querySelector("input:not([type=hidden]), select, button")?.focus();
    } catch (error) {
      dialog.replaceChildren();
      const text = document.createElement("p"); text.textContent = error.message;
      const close = document.createElement("button"); close.type = "button"; close.dataset.banClose = ""; close.textContent = "Закрыть";
      dialog.append(text, close);
      if (!dialog.open) dialog.showModal();
    } finally { busy = false; }
  }

  document.addEventListener("click", event => {
    const link = event.target.closest(".account-ban-open");
    if (link && dialog) {
      event.preventDefault(); link.closest("details").open = false; load(link.href);
    }
    const close = event.target.closest("[data-ban-close]");
    if (close) {
      if (busy) { event.preventDefault(); return; }
      if (dialog?.open) {
        event.preventDefault();
        dialog.close();
        if (close.hasAttribute("data-ban-refresh")) location.reload();
      }
    }
  });
  document.addEventListener("submit", event => {
    const form = event.target.closest("[data-ban-form]");
    if (form && dialog?.contains(form)) { event.preventDefault(); load(form.action, new FormData(form)); }
  });
  document.addEventListener("change", event => {
    if (event.target.closest("[data-ban-form]")) updateFields(event.target.closest("[data-ban-form]").parentElement);
  });
  updateFields(document);
  notice?.focus();

  /** Обнаруживает блокировку открытой вкладки и возвращает доступ после истечения срока. */
  async function checkStatus() {
    if (!script?.dataset.banStatus || script.dataset.banAppeal || document.hidden) return;
    try {
      const response = await fetch(script.dataset.banStatus, {credentials: "same-origin", cache: "no-store"});
      if (!response.ok) return;
      const result = await response.json();
      if (result.blocked && !notice) location.assign(result.home);
      else if (!result.blocked && notice) location.reload();
    } catch (_) { /* Проверка каждого действия на сервере остаётся обязательной при сбое сети. */ }
  }
  if (script?.dataset.banStatus) {
    setInterval(checkStatus, 30000);
    document.addEventListener("visibilitychange", checkStatus);
  }
})();
