(() => {
  const dialog = document.getElementById("productEditor");
  if (!dialog) return;
  const content = document.getElementById("productEditorContent");
  let item;
  let busy = false;
  let previewUrl;
  /** Освобождает временный адрес выбранной фотографии, чтобы не удерживать файл в памяти. */
  function clearPreview() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = undefined;
  }
  /** Применяет значения ползунков к предпросмотру фотографии товара. */
  function updateCrop() {
    const form = content.querySelector("form");
    const crop = content.querySelector("[data-product-crop]");
    if (!form || !crop) return;
    for (const [field, variable, suffix] of [["image_x", "--product-x", "%"], ["image_y", "--product-y", "%"], ["image_zoom", "--product-zoom", ""]]) {
      crop.style.setProperty(variable, form.elements.namedItem(`product-edit-${field}`).value + suffix);
    }
  }
  /** Возвращает фотографию товара в центр и устанавливает масштаб 1. */
  function resetCrop() {
    const form = content.querySelector("form");
    for (const [field, value] of [["image_x", 50], ["image_y", 50], ["image_zoom", 1]]) form.elements.namedItem(`product-edit-${field}`).value = value;
    updateCrop();
  }
  dialog.addEventListener("input", event => {
    if (event.target.type === "range") updateCrop();
  });
  document.addEventListener("click", async event => {
    const trigger = event.target.closest("[data-edit-url]");
    if (!trigger || busy) return;
    busy = true;
    item = trigger.closest(".product-item");
    trigger.closest("details")?.removeAttribute("open");
    content.textContent = "Загрузка…";
    dialog.showModal();
    try {
      const response = await fetch(trigger.dataset.editUrl, {credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}});
      if (!response.ok || response.redirected) throw new Error("Load failed");
      const data = await response.json();
      content.innerHTML = data.html;
      updateCrop();
      content.querySelector("input[type=file]")?.focus();
    } catch (error) {
      content.textContent = "Не удалось открыть товар. Закройте окно клавишей Esc и повторите попытку.";
    } finally { busy = false; }
  });
  dialog.addEventListener("click", event => {
    if (event.target.closest("[data-reset-product-crop]") && !busy) resetCrop();
    if (event.target.closest("[data-close-product-editor]") && !busy) dialog.close();
  });
  dialog.addEventListener("cancel", event => { if (busy) event.preventDefault(); });
  dialog.addEventListener("close", clearPreview);
  dialog.addEventListener("change", event => {
    if (event.target.name !== "product-edit-image") return;
    clearPreview();
    const file = event.target.files[0];
    if (!file) return;
    previewUrl = URL.createObjectURL(file);
    const preview = content.querySelector("[data-product-preview]");
    preview.src = previewUrl;
    preview.hidden = false;
    resetCrop();
  });
  dialog.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    const form = event.target;
    const buttons = [...form.querySelectorAll("button")];
    buttons.forEach(button => { button.disabled = true; });
    const general = form.querySelector("[data-product-errors]");
    general.textContent = "";
    form.querySelectorAll("[data-field-error]").forEach(box => { box.textContent = ""; });
    try {
      const response = await fetch(form.action, {method: "POST", body: new FormData(form), credentials: "same-origin", headers: {Accept: "application/json"}});
      if (response.redirected || (!response.ok && response.status !== 400)) throw new Error("Save failed");
      const data = await response.json();
      if (!response.ok) {
        for (const [name, errors] of Object.entries(data.errors)) {
          const box = [...form.querySelectorAll("[data-field-error]")].find(node => node.dataset.fieldError === name) || general;
          box.textContent = errors.map(error => error.message).join(" ");
        }
        const firstError = [...form.querySelectorAll(".errorlist")].find(box => box.textContent);
        firstError?.scrollIntoView({block: "nearest"});
        return;
      }
      const parsed = new DOMParser().parseFromString(data.card, "text/html");
      const updated = parsed.querySelector(".product-item");
      if (!updated) throw new Error("Missing updated card");
      // Сохраняем сам элемент для существующих фильтров. Шапку и видео не трогаем.
      item.innerHTML = updated.innerHTML;
      for (const [key, value] of Object.entries(updated.dataset)) item.dataset[key] = value;
      document.getElementById("productSearch")?.dispatchEvent(new Event("input", {bubbles: true}));
      document.getElementById("authorSearch")?.dispatchEvent(new Event("input", {bubbles: true}));
      dialog.close();
    } catch (error) {
      general.textContent = "Не удалось сохранить товар. Проверьте соединение и повторите попытку. Если ошибка повторяется, обновите страницу.";
    } finally {
      busy = false;
      buttons.forEach(button => { button.disabled = false; });
    }
  });
})();
