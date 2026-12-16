(() => {
  const token = document.querySelector('#blogViewToken input[name="csrfmiddlewaretoken"]')?.value;
  if (!token) return;
  const states = [...document.querySelectorAll(".blog-post[data-view-url]")].map((card) => ({
    card, timer: null, pending: false, done: false, attempts: 0, retryAt: 0,
  }));

  /** Проверяет видимость вкладки, раздела и достаточной части карточки поста на экране. */
  function visible(card) {
    if (document.visibilityState !== "visible" || card.closest('[hidden], [inert], .is-switching')) return false;
    const rect = card.getBoundingClientRect();
    const height = Math.min(rect.bottom, innerHeight) - Math.max(rect.top, 0);
    const width = Math.min(rect.right, innerWidth) - Math.max(rect.left, 0);
    // Для высокого поста достаточно половины доступной высоты экрана.
    return rect.height > 0 && rect.width > 0
      && height >= Math.min(rect.height, innerHeight) / 2
      && width >= Math.min(rect.width, innerWidth) / 2;
  }

  /** Запускает учёт после трёх секунд просмотра; прерывает ожидание для скрытого поста. */
  function check(state) {
    if (state.done || state.pending || state.attempts >= 3 || Date.now() < state.retryAt || !visible(state.card)) {
      clearTimeout(state.timer);
      state.timer = null;
      return;
    }
    if (state.timer !== null) return;
    state.timer = setTimeout(async () => {
      state.timer = null;
      if (!visible(state.card)) return;
      state.pending = true;
      state.attempts += 1;
      try {
        const response = await fetch(state.card.dataset.viewUrl, {
          method: "POST", credentials: "same-origin",
          headers: { "X-CSRFToken": token },
        });
        if (!response.ok) throw new Error("View request failed");
        const result = await response.json();
        if (!Number.isSafeInteger(result.views_count) || result.views_count < 0) throw new Error("Invalid count");
        state.card.querySelector("[data-view-count]").textContent = String(result.views_count);
        state.done = true;
      } catch {
        state.retryAt = Date.now() + 10000;
        if (state.attempts < 3) setTimeout(() => check(state), 10000);
      } finally {
        state.pending = false;
      }
    }, 3000);
  }

  /** Повторно проверяет видимость всех постов после прокрутки или смены раздела. */
  const checkAll = () => states.forEach(check);
  const observer = new IntersectionObserver(checkAll, { threshold: [0, 0.25, 0.5, 0.75, 1] });
  const sizes = new ResizeObserver(checkAll);
  states.forEach(({ card }) => { observer.observe(card); sizes.observe(card); });
  window.addEventListener("scroll", checkAll, { passive: true });
  window.addEventListener("resize", checkAll, { passive: true });
  document.addEventListener("visibilitychange", checkAll);
  window.addEventListener("pagehide", () => {
    states.forEach((state) => { clearTimeout(state.timer); state.timer = null; });
  });
  window.addEventListener("pageshow", checkAll);
  const panels = document.getElementById("authorPanels");
  if (panels) new MutationObserver(checkAll).observe(panels, {
    attributes: true, subtree: true, attributeFilter: ["hidden", "inert", "class"],
  });
  checkAll();
})();
