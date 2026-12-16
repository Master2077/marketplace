(() => {
  document.addEventListener("click", event => {
    const button = event.target.closest(".comment-expand");
    if (!button) return;
    const card = button.closest(".comment-card");
    const expanded = button.getAttribute("aria-expanded") !== "true";
    card.querySelector("[data-comment-short]").hidden = expanded;
    card.querySelector("[data-comment-full]").hidden = !expanded;
    button.setAttribute("aria-expanded", String(expanded));
    button.textContent = expanded ? "Скрыть" : "Дальше";
  });
  document.addEventListener("submit", async event => {
    const form = event.target.closest(".comment-like-form");
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    const feedback = document.getElementById("favoriteFeedback");
    try {
      const response = await fetch(form.getAttribute("action"), {method: "POST", body: new FormData(form), credentials: "same-origin", headers: {Accept: "application/json"}});
      const data = await response.json().catch(() => ({error: "Не удалось изменить лайк. Обновите страницу и попробуйте ещё раз."}));
      if (!response.ok || typeof data.liked !== "boolean") throw new Error(data.error || "Не удалось изменить лайк.");
      document.querySelectorAll(".comment-like-form").forEach(other => {
        if (other.dataset.commentId !== form.dataset.commentId) return;
        other.elements.action.value = data.liked ? "remove" : "add";
        const control = other.querySelector("button");
        control.classList.toggle("is-liked", data.liked);
        control.setAttribute("aria-pressed", String(data.liked));
        control.setAttribute("aria-label", data.liked ? "Убрать лайк комментария" : "Нравится комментарий");
        control.querySelector("i").className = data.liked ? "bi bi-heart-fill" : "bi bi-heart";
        const count = other.querySelector("[data-comment-like-count]");
        count.textContent = data.formatted_count;
        count.title = String(data.count);
      });
      feedback.hidden = true;
    } catch (error) {
      feedback.textContent = error.message || "Не удалось изменить лайк. Попробуйте ещё раз.";
      feedback.hidden = false;
    } finally { button.disabled = false; }
  });
})();
