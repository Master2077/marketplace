(() => {
  const confirmation = document.getElementById("unsubscribeDialog");
  let pending = null;
  /** Меняет подписку через сервер и обновляет кнопку и количество подписчиков. */
  async function save(form) {
      const button = form.querySelector("button");
      const feedback = form.querySelector(".subscription-feedback");
      if (button.disabled) return;
      button.disabled = true;
      feedback.hidden = true;
      try {
        const response = await fetch(form.getAttribute("action"), {method: "POST", body: new FormData(form), credentials: "same-origin", headers: {Accept: "application/json"}});
        const data = await response.json().catch(() => ({error: "Не удалось изменить подписку. Обновите страницу и попробуйте ещё раз."}));
        if (!response.ok || typeof data.subscribed !== "boolean") throw new Error(data.error || "Не удалось изменить подписку.");
        form.elements.action.value = data.subscribed ? "unsubscribe" : "subscribe";
        button.classList.toggle("is-following", data.subscribed);
        button.setAttribute("aria-pressed", String(data.subscribed));
        button.textContent = data.subscribed ? "✓ Вы подписаны" : "+ Подписаться";
        document.querySelectorAll("[data-subscriber-count]").forEach(node => { node.textContent = data.subscribers_count; });
      } catch (error) {
        feedback.textContent = error.message || "Не удалось изменить подписку. Попробуйте ещё раз.";
        feedback.hidden = false;
      } finally { button.disabled = false; }
  }
  document.querySelectorAll(".subscription-form").forEach(form => {
    form.addEventListener("submit", event => {
      event.preventDefault();
      if (form.querySelector("button").disabled) return;
      if (form.elements.action.value === "unsubscribe") {
        if (!confirmation) return;
        pending = form;
        confirmation.showModal();
      } else save(form);
    });
  });
  if (confirmation) {
    confirmation.querySelector("[data-unsubscribe-cancel]").addEventListener("click", () => confirmation.close());
    confirmation.querySelector("[data-unsubscribe-confirm]").addEventListener("click", () => {
      const form = pending;
      confirmation.close();
      if (form) save(form);
    });
    confirmation.addEventListener("close", () => { pending = null; });
  }
  const sectionInput = document.getElementById("subscriptionSearchSection");
  const blogTab = document.getElementById("blogTab");
  if (sectionInput && blogTab) {
    new MutationObserver(() => {
      sectionInput.value = blogTab.getAttribute("aria-selected") === "true" ? "blog" : "products";
    }).observe(blogTab, {attributes: true, attributeFilter: ["aria-selected"]});
  }
  const dialog = document.getElementById("subscriptionsDialog");
  const open = document.getElementById("openSubscriptions");
  if (dialog && open) {
    open.addEventListener("click", () => dialog.showModal());
    document.getElementById("closeSubscriptions").addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => open.focus());
  }
})();
