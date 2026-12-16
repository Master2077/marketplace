(() => {
  const form = document.getElementById("recoveryForm");
  if (!form) return;
  const panels = [...document.querySelectorAll("[data-recovery-panel]")];
  const errorBox = document.getElementById("recoveryErrors");
  const emailErrors = document.getElementById("recoveryEmailErrors");
  const codeErrors = document.getElementById("recoveryCodeErrors");
  const next = document.getElementById("recoveryNext");
  const skip = document.getElementById("recoverySkip");
  const back = document.getElementById("recoveryBack");
  const resend = document.getElementById("recoveryResend");
  const timer = document.getElementById("recoveryTimer");
  let current = "login", busy = false, email = "", deadline = 0, interval;

  /** Обновляет минутное ожидание, не создавая параллельные таймеры. */
  function tick() {
    const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    resend.disabled = busy || seconds > 0;
    timer.textContent = seconds ? `Повтор через ${seconds} с` : "";
    if (!seconds) { clearInterval(interval); interval = undefined; }
  }

  /** Блокирует повторные запросы и переходы во время отправки или анимации. */
  function lock(value) {
    busy = value;
    [next, skip, back, document.getElementById("openRecovery")].forEach(button => { button.disabled = value; });
    tick();
  }

  /** Повторяет горизонтальный переход регистрации с учётом reduced motion. */
  async function move(target) {
    if (target === current) return;
    emailErrors.textContent = "";
    form.elements.email.removeAttribute("aria-invalid");
    codeErrors.textContent = "";
    form.elements.code.removeAttribute("aria-invalid");
    const previous = panels.find(panel => panel.dataset.recoveryPanel === current);
    const upcoming = panels.find(panel => panel.dataset.recoveryPanel === target);
    const direction = panels.indexOf(upcoming) > panels.indexOf(previous) ? -1 : 1;
    const animate = !matchMedia("(prefers-reduced-motion: reduce)").matches && previous.animate;
    if (animate) await previous.animate([
      {transform: "translateX(0)", opacity: 1},
      {transform: `translateX(${direction * 100}%)`, opacity: 0},
    ], {duration: 180, easing: "ease-in"}).finished;
    current = target;
    form.hidden = target === "login";
    panels.forEach(panel => {
      panel.hidden = panel !== upcoming;
      panel.inert = panel !== upcoming;
      if (panel !== panels[0]) panel.querySelectorAll("input").forEach(input => { input.disabled = panel !== upcoming; });
    });
    skip.hidden = target !== "password";
    next.textContent = target === "password" ? "Сохранить и войти" : "Продолжить";
    if (animate) await upcoming.animate([
      {transform: `translateX(${-direction * 100}%)`, opacity: 0},
      {transform: "translateX(0)", opacity: 1},
    ], {duration: 180, easing: "ease-out"}).finished;
    upcoming.querySelector("input")?.focus();
  }

  /** Отправляет шаг с CSRF; пароль никогда не сохраняется в браузерном хранилище. */
  async function submit(action) {
    if (busy) return;
    lock(true);
    errorBox.textContent = "";
    emailErrors.textContent = "";
    form.elements.email.removeAttribute("aria-invalid");
    codeErrors.textContent = "";
    form.elements.code.removeAttribute("aria-invalid");
    const body = new FormData(form);
    body.set("action", action);
    if (action === "send") {
      if (current === "email") email = form.elements.email.value.trim();
      body.set("email", email);
    }
    try {
      const response = await fetch(form.action, {method: "POST", body, credentials: "same-origin"});
      if (response.status === 403) throw new Error("Обновите страницу и повторите попытку: защитный токен устарел.");
      if (!response.ok && response.status !== 400) throw new Error("Не удалось выполнить запрос. Попробуйте позже.");
      const data = await response.json();
      if (!response.ok) {
        const codeError = current === "code" && action === "verify";
        const target = current === "email" ? emailErrors : codeError ? codeErrors : errorBox;
        target.textContent = data.error || Object.values(data.errors || {}).flat().map(item => item.message).join(" ");
        if (current === "email") form.elements.email.setAttribute("aria-invalid", "true");
        if (codeError) form.elements.code.setAttribute("aria-invalid", "true");
        return;
      }
      if (data.redirect_url) { location.assign(data.redirect_url); return; }
      if (data.resend_wait) {
        deadline = Date.now() + data.resend_wait * 1000;
        clearInterval(interval); interval = setInterval(tick, 250); tick();
        form.elements.code.value = "";
      }
      await move(data.step);
    } catch (error) { errorBox.textContent = error.message || "Ошибка соединения. Попробуйте позже."; }
    finally { lock(false); }
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    submit({email: "send", code: "verify", password: "finish"}[current]);
  });
  skip.addEventListener("click", () => submit("skip"));
  resend.addEventListener("click", () => submit("send"));
  document.getElementById("openRecovery").addEventListener("click", async () => {
    if (busy) return;
    lock(true); errorBox.textContent = "";
    await move("email"); lock(false);
  });
  back.addEventListener("click", async () => {
    if (busy) return;
    lock(true); errorBox.textContent = "";
    await move(current === "email" ? "login" : "email"); lock(false);
  });
})();
