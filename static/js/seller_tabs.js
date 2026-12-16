(() => {
  const container = document.getElementById("authorPanels");
  const tabs = [...document.querySelectorAll('.author-sections [role="tab"]')];
  const panels = tabs.map((tab) => document.getElementById(tab.getAttribute("aria-controls")));
  const addProduct = document.getElementById("addProductButton");
  const profileForm = document.getElementById("profileEditorForm");
  let active = tabs.findIndex((tab) => tab.getAttribute("aria-selected") === "true");
  let requested = active;
  let switching = false;

  /** Анимирует только панели товаров и блога, не пересоздавая шапку и видеоплеер. */
  async function select(index) {
    requested = index;
    if (switching || index === active) return;
    switching = true;
    const previous = panels[active];
    const next = panels[index];
    const direction = index > active ? 1 : -1;
    const oldHeight = previous.getBoundingClientRect().height;
    next.hidden = false;
    previous.inert = true;
    next.inert = false;
    tabs.forEach((tab, i) => {
      tab.setAttribute("aria-selected", String(i === index));
      tab.tabIndex = i === index ? 0 : -1;
    });
    if (addProduct) addProduct.hidden = index !== 0;
    if (profileForm) {
      const action = new URL(profileForm.action);
      if (index === 1) action.searchParams.set("section", "blog");
      else action.searchParams.delete("section");
      profileForm.action = action.href;
    }

    if (!matchMedia("(prefers-reduced-motion: reduce)").matches && container.animate) {
      container.classList.add("is-switching");
      const options = { duration: 360, easing: "cubic-bezier(.22,.61,.36,1)" };
      const animations = [
        previous.animate([
          { transform: "translateX(0)", opacity: 1 },
          { transform: `translateX(${-direction * 100}%)`, opacity: 0 },
        ], options),
        next.animate([
          { transform: `translateX(${direction * 100}%)`, opacity: 0 },
          { transform: "translateX(0)", opacity: 1 },
        ], options),
        container.animate([
          { height: `${oldHeight}px` },
          { height: `${next.getBoundingClientRect().height}px` },
        ], options),
      ];
      await Promise.allSettled(animations.map((animation) => animation.finished));
      container.classList.remove("is-switching");
    }
    previous.hidden = true;
    active = index;
    switching = false;
    if (requested !== active) select(requested);
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => select(index));
    tab.addEventListener("keydown", (event) => {
      let target;
      if (event.key === "ArrowRight" || event.key === "ArrowLeft") target = 1 - index;
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = 1;
      else return;
      event.preventDefault();
      tabs[target].focus();
      select(target);
    });
  });
})();
