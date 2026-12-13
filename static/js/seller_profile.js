const profileEditor = document.getElementById("profileEditor");
const profileEditorForm = document.getElementById("profileEditorForm");
const avatarInput = profileEditorForm.querySelector('input[type="file"]');
const avatarPreview = document.getElementById("avatarPreview");
const avatarCrop = document.getElementById("avatarCrop");
const cropX = profileEditorForm.elements.namedItem("profile-avatar_x");
const cropY = profileEditorForm.elements.namedItem("profile-avatar_y");
const cropZoom = profileEditorForm.elements.namedItem("profile-avatar_zoom");
const savedAvatar = avatarPreview.src;
let avatarPreviewUrl = null;
let drag = null;

/** Применяет положение и масштаб аватара к предпросмотру, не изменяя исходный файл. */
function renderAvatarCrop() {
  avatarCrop.style.setProperty("--avatar-x", `${cropX.value}%`);
  avatarCrop.style.setProperty("--avatar-y", `${cropY.value}%`);
  avatarCrop.style.setProperty("--avatar-zoom", cropZoom.value);
}

/** Возвращает аватар в центр и устанавливает исходный масштаб. */
function resetAvatarCrop() {
  cropX.value = 50;
  cropY.value = 50;
  cropZoom.value = 1;
  renderAvatarCrop();
}

[cropX, cropY, cropZoom].forEach((input) => input.addEventListener("input", renderAvatarCrop));
document.getElementById("resetAvatarCrop").addEventListener("click", resetAvatarCrop);
avatarCrop.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || !avatarPreview.naturalWidth) return;
  const size = avatarCrop.clientWidth;
  const scale = Math.max(size / avatarPreview.naturalWidth, size / avatarPreview.naturalHeight) * Number(cropZoom.value);
  drag = {
    pointer: event.pointerId, startX: event.clientX, startY: event.clientY,
    x: Number(cropX.value), y: Number(cropY.value),
    overflowX: avatarPreview.naturalWidth * scale - size,
    overflowY: avatarPreview.naturalHeight * scale - size,
  };
  avatarCrop.setPointerCapture(event.pointerId);
  event.preventDefault();
});
avatarCrop.addEventListener("pointermove", (event) => {
  if (!drag || drag.pointer !== event.pointerId) return;
  /** Ограничивает положение аватара диапазоном от 0 до 100 процентов. */
  const clamp = (value) => Math.min(100, Math.max(0, value));
  if (drag.overflowX > 0) cropX.value = clamp(drag.x - (event.clientX - drag.startX) / drag.overflowX * 100);
  if (drag.overflowY > 0) cropY.value = clamp(drag.y - (event.clientY - drag.startY) / drag.overflowY * 100);
  renderAvatarCrop();
});
/** Завершает перетаскивание и освобождает захваченный указатель мыши или касания. */
function stopAvatarDrag(event) {
  if (drag?.pointer !== event.pointerId) return;
  drag = null;
  if (avatarCrop.hasPointerCapture(event.pointerId)) avatarCrop.releasePointerCapture(event.pointerId);
}
avatarCrop.addEventListener("pointerup", stopAvatarDrag);
avatarCrop.addEventListener("pointercancel", stopAvatarDrag);
avatarCrop.addEventListener("lostpointercapture", () => { drag = null; });

document.getElementById("editProfile").addEventListener("click", () => profileEditor.showModal());
document.getElementById("cancelProfileEdit").addEventListener("click", () => profileEditor.close());
avatarInput.addEventListener("change", () => {
  if (avatarPreviewUrl) URL.revokeObjectURL(avatarPreviewUrl);
  avatarPreviewUrl = avatarInput.files[0] ? URL.createObjectURL(avatarInput.files[0]) : null;
  avatarPreview.src = avatarPreviewUrl || savedAvatar;
  if (avatarPreviewUrl) {
    resetAvatarCrop();
  } else {
    [cropX, cropY, cropZoom].forEach((input) => { input.value = input.defaultValue; });
    renderAvatarCrop();
  }
});
profileEditor.addEventListener("close", () => {
  profileEditorForm.reset();
  if (avatarPreviewUrl) URL.revokeObjectURL(avatarPreviewUrl);
  avatarPreviewUrl = null;
  avatarPreview.src = savedAvatar;
  drag = null;
  renderAvatarCrop();
});
renderAvatarCrop();
if (profileEditor.dataset.hasErrors === "true") profileEditor.showModal();
