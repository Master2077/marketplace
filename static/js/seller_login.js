(() => {
  const form = document.getElementById("sellerLoginForm");
  const status = document.getElementById("loginStatus");
  const serverError = document.getElementById("loginServerError");
  const button = form.querySelector('[type="submit"]');
  let submitting = false;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submitting) return;
    submitting = true;
    button.disabled = true;
    status.hidden = true;
    serverError.hidden = true;
    form.querySelectorAll(".errorlist").forEach((item) => item.remove());
    try {
      const response = await fetch(form.action || location.href, {
        method: "POST", body: new FormData(form),
        headers: {Accept: "application/json"}, credentials: "same-origin",
      });
      if (response.status !== 400 && !response.ok) throw new Error("Login request failed");
      const data = await response.json();
      if (response.status === 400 && data.errors) {
        status.className = "login-notice login-notice-error";
        status.textContent = Object.values(data.errors).flat().map((error) => error.message).join(" ");
        status.hidden = false;
      } else if (response.ok && data.redirect_url) {
        status.className = "login-notice login-notice-success";
        status.textContent = "Выполняется вход";
        status.hidden = false;
        setTimeout(() => location.assign(data.redirect_url), 600);
        return;
      } else throw new Error("Unexpected login response");
    } catch (error) {
      serverError.hidden = false;
    }
    submitting = false;
    button.disabled = false;
  });
})();
