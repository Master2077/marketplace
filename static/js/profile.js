(() => {
  const settings = document.getElementById("profileSettings");
  document.getElementById("editProfile").addEventListener("click", () => { settings.open = false; });
  document.getElementById("profileEditor").addEventListener("close", () => settings.querySelector("summary").focus());
  const dialog = document.getElementById("logoutDialog");
  document.getElementById("openLogoutDialog").addEventListener("click", () => {
    settings.open = false;
    dialog.showModal();
  });
  document.getElementById("cancelLogout").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => settings.querySelector("summary").focus());
  document.addEventListener("click", (event) => {
    if (!settings.contains(event.target)) settings.open = false;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") settings.open = false;
  });
})();
