(() => {
  const dialog = document.getElementById("deletePostDialog");
  const form = document.getElementById("deletePostForm");
  document.querySelectorAll(".blog-delete-trigger").forEach((button) => {
    button.addEventListener("click", () => {
      form.action = button.dataset.deleteUrl;
      document.getElementById("deletePostName").textContent = button.dataset.postName;
      document.getElementById("deletePostNamed").hidden = !button.dataset.postName.trim();
      button.closest("details").open = false;
      dialog.showModal();
    });
  });
  document.getElementById("cancelPostDelete").addEventListener("click", () => dialog.close());
})();
