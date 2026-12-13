(() => {
  document.querySelectorAll(".blog-post-content").forEach((block) => {
    const text = block.querySelector(".blog-post-text");
    const button = block.querySelector(".blog-text-toggle");
    if (!text || !button) return;
    /** Показывает кнопку раскрытия, только если текст занимает больше шести строк. */
    function measure() {
      if (!text.getBoundingClientRect().width) return;
      const limit = parseFloat(getComputedStyle(text).lineHeight) * 6;
      button.hidden = text.scrollHeight <= limit + 1;
    }
    button.addEventListener("click", () => {
      const expanded = button.getAttribute("aria-expanded") !== "true";
      text.classList.toggle("is-expanded", expanded);
      button.setAttribute("aria-expanded", String(expanded));
      button.replaceChildren(document.createTextNode(expanded ? "Скрыть " : "Еще "));
      const arrow = document.createElement("span");
      arrow.setAttribute("aria-hidden", "true");
      arrow.textContent = expanded ? "↑" : "↓";
      button.append(arrow);
    });
    new ResizeObserver(measure).observe(text);
    measure();
  });
})();
