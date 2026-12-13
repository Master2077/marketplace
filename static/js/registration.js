(() => {
  const form = document.getElementById("registrationForm");
  const panels = [...form.querySelectorAll(".registration-step")];
  const next = document.getElementById("registrationNext");
  const back = document.getElementById("registrationBack");
  const skip = document.getElementById("registrationSkip");
  const general = document.getElementById("registrationErrors");
  const progress = document.getElementById("registrationProgress");
  const resend = document.getElementById("registrationResend");
  const codeStatus = document.getElementById("registrationCodeStatus");
  let current = Math.max(0, panels.findIndex(panel => panel.querySelector(".errorlist")));
  let busy = false;
  const resendTimer = document.getElementById("registrationResendTimer");
  let resendDeadline = 0;
  let resendInterval;
  /** Обновляет оставшееся время и блокирует повторную отправку до окончания ожидания. */
  function updateResendTimer() {
    const seconds = Math.max(0, Math.ceil((resendDeadline - Date.now()) / 1000));
    resend.disabled = busy || seconds > 0;
    resendTimer.hidden = seconds === 0;
    resendTimer.textContent = seconds ? `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}` : "";
    if (!seconds) { clearInterval(resendInterval); resendInterval = undefined; }
  }
  /** Устанавливает таймер по ответу сервера, заменяя предыдущий интервал обновления. */
  function syncResendTimer(data) {
    if (!Number.isFinite(data.resend_wait)) return;
    resendDeadline = Date.now() + Math.max(0, data.resend_wait) * 1000;
    clearInterval(resendInterval);
    resendInterval = setInterval(updateResendTimer, 250);
    updateResendTimer();
  }
  /** Показывает текущий шаг регистрации и соответствующие кнопки навигации. */
  function render() {
    panels.forEach((panel, index) => { panel.hidden = index !== current; panel.inert = index !== current; });
    back.hidden = current === 0;
    skip.hidden = current !== 2 && current !== 3;
    next.textContent = current === panels.length - 1 ? "Создать аккаунт" : "Продолжить";
    progress.textContent = `Шаг ${current + 1} из ${panels.length}`;
  }
  /** Блокирует переходы на время запроса, сохраняя ограничение повторной отправки кода. */
  function lock(value) {
    busy = value;
    [next, back, skip].forEach(button => { button.disabled = value; });
    updateResendTimer();
  }
  /** Плавно переключает шаг регистрации и переводит фокус на первое поле. */
  async function move(target) {
    if (target === current) return;
    const direction = target > current ? -1 : 1;
    const animate = !matchMedia("(prefers-reduced-motion: reduce)").matches && panels[current].animate;
    if (animate) await panels[current].animate([
      {transform: "translateX(0)", opacity: 1},
      {transform: `translateX(${direction * 100}%)`, opacity: 0},
    ], {duration: 180, easing: "ease-in"}).finished;
    current = target;
    render();
    if (animate) await panels[current].animate([
      {transform: `translateX(${-direction * 100}%)`, opacity: 0},
      {transform: "translateX(0)", opacity: 1},
    ], {duration: 180, easing: "ease-out"}).finished;
    panels[current].querySelector("input")?.focus();
  }
  /** Убирает прошлые сообщения и отметки ошибочных полей перед новой попыткой. */
  function clearErrors() {
    general.textContent = "";
    form.querySelectorAll("[data-errors-for]").forEach(box => { box.textContent = ""; });
    form.querySelectorAll("[aria-invalid]").forEach(field => field.removeAttribute("aria-invalid"));
  }
  /** Показывает ошибки под полями и открывает шаг с первым неверным значением. */
  async function errors(messages) {
    for (const [name, items] of Object.entries(messages)) {
      const field = form.elements.namedItem(name);
      const box = [...form.querySelectorAll("[data-errors-for]")].find(item => item.dataset.errorsFor === name);
      (box || general).textContent = items.map(item => item.message).join(" ");
      if (field && box) { field.setAttribute("aria-invalid", "true"); field.setAttribute("aria-describedby", box.id); }
    }
    const target = panels.findIndex(panel => panel.querySelector('[aria-invalid="true"]'));
    if (target >= 0) {
      await move(target);
      panels[target].querySelector('[aria-invalid="true"]')?.focus();
    }
  }
  /** Получает свежий CSRF-токен и отправляет данные регистрации с текущими cookie. */
  async function submitRegistration(body, headers) {
    // Токен мог смениться после входа в другой вкладке или возврата назад.
    // Получаем его с сервера: это работает также с HttpOnly и CSRF в сессии.
    const tokenResponse = await fetch(form.action || location.href, {
      headers: {Accept: "application/json", "X-Registration-CSRF": "refresh"},
      credentials: "same-origin", cache: "no-store",
    });
    if (!tokenResponse.ok) throw new Error("CSRF refresh failed");
    const {csrf_token: token} = await tokenResponse.json();
    if (!token) throw new Error("CSRF token missing");
    form.elements.namedItem("csrfmiddlewaretoken").value = token;
    body.set("csrfmiddlewaretoken", token);
    const response = await fetch(form.action || location.href, {
      method: "POST", body, headers, credentials: "same-origin",
    });
    if (response.status === 403) {
      const error = new Error("CSRF rejected");
      error.userMessage = "Не удалось проверить защитный токен формы. Обновите страницу и повторите попытку. Проверьте, что браузер разрешает cookie для сайта.";
      throw error;
    }
    return response;
  }
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    lock(true);
    clearErrors();
    let leaving = false;
    try {
      const headers = {Accept: "application/json"};
      if (current < panels.length - 1) headers["X-Registration-Step"] = String(current);
      const response = await submitRegistration(new FormData(form), headers);
      if (!response.ok && response.status !== 400) throw new Error("Request failed");
      const data = await response.json();
      syncResendTimer(data);
      if (data.errors && Object.keys(data.errors).length) await errors(data.errors);
      else if (response.ok && current < panels.length - 1) await move(current + 1);
      else if (response.ok && data.redirect_url) { leaving = true; location.assign(data.redirect_url); }
      else throw new Error("Unexpected response");
    } catch (error) {
      general.textContent = error.userMessage || "Не удалось завершить запрос. Попробуйте ещё раз или свяжитесь с нами на странице «Контакты».";
    } finally { if (!leaving) lock(false); }
  });
  back.addEventListener("click", async () => {
    if (busy || !current) return;
    lock(true);
    try { await move(current - 1); } finally { lock(false); }
  });
  skip.addEventListener("click", async () => {
    if (busy || (current !== 2 && current !== 3)) return;
    lock(true);
    panels[current].querySelectorAll("input").forEach(input => { input.value = ""; });
    clearErrors();
    try { await move(current + 1); } finally { lock(false); }
  });
  resend.addEventListener("click", async () => {
    if (busy || Date.now() < resendDeadline) return;
    lock(true);
    clearErrors();
    codeStatus.textContent = "";
    try {
      const body = new FormData(form);
      body.set("confirmation_code", "");
      const response = await submitRegistration(body, {
        Accept: "application/json", "X-Registration-Step": "1", "X-Registration-Resend": "yes",
      });
      const data = await response.json();
      syncResendTimer(data);
      if (data.errors && Object.keys(data.errors).length) await errors(data.errors);
      else if (response.ok) {
        form.elements.namedItem("confirmation_code").value = "";
        codeStatus.textContent = "Новый код отправлен. Предыдущий код больше не действует.";
      } else throw new Error("Request failed");
    } catch (error) {
      general.textContent = error.userMessage || "Не удалось отправить код. Попробуйте ещё раз через минуту.";
    } finally { lock(false); }
  });
  render();
})();
