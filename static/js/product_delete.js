(() => {
  const dialog = document.getElementById("deleteProductDialog");
  if (!dialog) return;
  const form = document.getElementById("deleteProductForm");
  document.addEventListener("click", event => {
    const button = event.target.closest(".product-delete-trigger:not(.blog-delete-trigger)");
    if (!button) return;
    form.action = button.dataset.deleteUrl;
    document.getElementById("deleteProductName").textContent = button.dataset.productName;
    dialog.showModal();
  });
  document.getElementById("cancelProductDelete").addEventListener("click", () => dialog.close());
})();
