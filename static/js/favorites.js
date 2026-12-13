(() => {
  const dialog = document.getElementById("favoriteRemoveDialog");
  const feedback = document.getElementById("favoriteFeedback");
  let pending = null;
  /** Показывает сообщение об ошибке изменения избранного. */
  function report(message) { feedback.textContent = message; feedback.hidden = false; }
  /** Отправляет изменение и синхронизирует сердца одного объекта и счётчик лайков на странице. */
  async function save(form) {
    const button = form.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    try {
      const response = await fetch(form.getAttribute("action"), {method: "POST", body: new FormData(form), headers: {Accept: "application/json"}, credentials: "same-origin"});
      const data = await response.json().catch(() => ({error: "Не удалось изменить избранное. Обновите страницу и попробуйте ещё раз."}));
      if (!response.ok) throw new Error(data.error || "Не удалось изменить избранное. Попробуйте ещё раз.");
      document.querySelectorAll("[data-favorite-key]").forEach(other => {
        if (other.dataset.favoriteKey !== form.dataset.favoriteKey) return;
        const control = other.querySelector("button");
        control.classList.toggle("is-saved", data.saved);
        control.setAttribute("aria-pressed", String(data.saved));
        control.setAttribute("aria-label", data.saved ? "Убрать из избранного" : "Добавить в избранное");
        control.querySelector("i").className = data.saved ? "bi bi-heart-fill" : "bi bi-heart";
        other.elements.action.value = data.saved ? "remove" : "add";
        if (typeof data.likes_count === "number") {
          const postId = form.dataset.favoriteKey.replace("post-", "");
          document.querySelectorAll(`[data-post-like-count="${postId}"]`).forEach(counter => {
            counter.textContent = data.formatted_likes;
            counter.title = String(data.likes_count);
          });
        }
      });
      if (!data.saved && form.hasAttribute("data-confirm-remove")) {
        const item = form.closest("[data-favorite-item]");
        const panel = item.closest('[role="tabpanel"]');
        item.remove();
        panel.querySelector("[data-favorite-empty]").hidden = !!panel.querySelector("[data-favorite-item]");
        document.querySelector(`[aria-controls="${panel.id}"]`).focus();
      }
      feedback.hidden = true;
    } catch (error) {
      report(error.message || "Не удалось изменить избранное. Попробуйте ещё раз.");
    } finally { button.disabled = false; }
  }
  document.addEventListener("submit", event => {
    const form = event.target.closest(".favorite-control");
    if (!form) return;
    event.preventDefault();
    if (form.elements.action.value === "remove") {
      pending = form;
      document.getElementById("favoriteRemoveKind").textContent = form.dataset.favoriteKey.startsWith("post-") ? "пост" : "товар";
      dialog.showModal();
    } else { save(form); }
  });
  dialog.querySelector("[data-favorite-cancel]").addEventListener("click", () => dialog.close());
  dialog.querySelector("[data-favorite-confirm]").addEventListener("click", () => {
    const form = pending;
    dialog.close();
    if (form) save(form);
  });
  dialog.addEventListener("close", () => { pending = null; });
  const tabs = [...document.querySelectorAll("[data-favorite-tab]")];
  /** Переключает раздел избранного и сохраняет его в параметрах поиска и сброса. */
  function activate(tab) {
    const section = document.getElementById("favoriteSearchSection");
    if (section) section.value = tab.id === "favoritePostsTab" ? "posts" : "products";
    const reset = document.querySelector("[data-favorite-reset]");
    if (reset && section) {
      const url = new URL(reset.href);
      url.searchParams.set("section", section.value);
      reset.href = url.href;
    }
    tabs.forEach(item => {
      const selected = item === tab;
      item.classList.toggle("active", selected);
      item.setAttribute("aria-selected", String(selected));
      item.tabIndex = selected ? 0 : -1;
      document.getElementById(item.getAttribute("aria-controls")).hidden = !selected;
    });
    window.dispatchEvent(new Event("resize"));
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(tab));
    tab.addEventListener("keydown", event => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      activate(tabs[next]); tabs[next].focus();
    });
  });
})();
