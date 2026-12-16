(() => {
  const feedback = document.getElementById("cartFeedback");
  const cart = document.getElementById("cartContent");
  let timer;
  let cartBusy = false;
  /** Показывает временное сообщение корзины и при необходимости добавляет ссылку. */
  function notify(message, error = false, link = null) {
    clearTimeout(timer);
    feedback.textContent = message;
    feedback.classList.toggle("is-error", error);
    if (link) {
      const anchor = document.createElement("a");
      anchor.href = link.url;
      anchor.textContent = link.text;
      feedback.append(anchor);
    }
    feedback.hidden = false;
    timer = setTimeout(() => { feedback.hidden = true; }, 8000);
  }
  /** Отправляет действие корзины и показывает ошибку или приглашение войти. */
  async function send(url, body) {
    const response = await fetch(url, {method: "POST", body, credentials: "same-origin", headers: {Accept: "application/json"}});
    const data = await response.json().catch(() => ({error: "Не удалось обновить корзину. Обновите страницу и повторите попытку."}));
    if (!response.ok) {
      notify(data.error || "Не удалось обновить корзину.", true, data.login_url ? {url: data.login_url, text: "Войти"} : null);
      return null;
    }
    return data;
  }
  document.addEventListener("submit", async event => {
    const form = event.target.closest("[data-cart-add]");
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector("button");
    if (button.disabled) return;
    button.disabled = true;
    try {
      const data = await send(form.action, new FormData(form));
      if (data) notify(data.message, false, {url: "/orders/", text: "Открыть корзину"});
    } catch (error) {
      notify("Не удалось связаться с сервером. Проверьте корзину перед повторным добавлением.", true);
    } finally { button.disabled = false; }
  });
  if (!cart) return;
  /** Блокирует повторные действия, меняет позицию и заменяет HTML корзины ответом сервера. */
  async function update(item, action, checkbox = null) {
    if (cartBusy) return;
    cartBusy = true;
    const controls = [...cart.querySelectorAll("button, input")].map(node => [node, node.disabled]);
    const body = new FormData(cart.querySelector("#cartToken"));
    body.set("action", action);
    if (checkbox) body.set("selected", String(checkbox.checked));
    controls.forEach(([node]) => { node.disabled = true; });
    try {
      const data = await send(item.dataset.cartUpdate, body);
      if (data) cart.innerHTML = data.html;
      else if (checkbox) checkbox.checked = !checkbox.checked;
    } catch (error) {
      if (checkbox) checkbox.checked = !checkbox.checked;
      notify("Не удалось обновить корзину. Обновите страницу, чтобы проверить её состояние.", true);
    } finally {
      controls.forEach(([node, disabled]) => { node.disabled = disabled; });
      cartBusy = false;
    }
  }
  cart.addEventListener("click", event => {
    const button = event.target.closest("[data-cart-action]");
    if (button && !button.disabled) update(button.closest(".cart-item"), button.dataset.cartAction);
  });
  cart.addEventListener("change", event => {
    if (event.target.matches(".item-check")) update(event.target.closest(".cart-item"), "select", event.target);
  });
})();
