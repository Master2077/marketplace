(() => {
  const photo = document.querySelector(".product-photo");
  const about = document.querySelector(".product-about");
  const text = document.getElementById("product-description");
  const button = document.querySelector(".product-description-more");
  if (!photo || !about || !text || !button) return;
  /** Ограничивает блок описания высотой изображения и проверяет необходимость прокрутки. */
  function measure() {
    const mobile = window.matchMedia("(max-width: 991px)").matches;
    const height = photo.getBoundingClientRect().height;
    about.style.setProperty("--description-height", `${mobile ? Math.max(360, height) : height}px`);
    button.hidden = true;
    const overflowing = text.scrollHeight > text.clientHeight + 1;
    button.hidden = !overflowing;
    if (!overflowing) {
      text.classList.remove("is-scrollable");
      text.removeAttribute("tabindex");
      button.setAttribute("aria-expanded", "false");
      button.textContent = "Ещё ↓";
    }
  }
  button.addEventListener("click", () => {
    const expanded = !text.classList.contains("is-scrollable");
    text.classList.toggle("is-scrollable", expanded);
    button.setAttribute("aria-expanded", String(expanded));
    button.textContent = expanded ? "Скрыть ↑" : "Ещё ↓";
    if (expanded) { text.tabIndex = 0; text.focus({preventScroll: true}); }
    else { text.scrollTop = 0; text.removeAttribute("tabindex"); }
  });
  new ResizeObserver(measure).observe(photo);
  window.addEventListener("resize", measure);
  if (document.fonts) document.fonts.ready.then(measure);
  measure();
})();
