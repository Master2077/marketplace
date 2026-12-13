(() => {
  const initializedVideos = new WeakSet();
  /** Один раз подключает управление видео и размытым фоном к указанной обложке. */
  function initializeMedia(container) {
    const main = container.querySelector("video.cover-main");
    const blur = container.querySelector("canvas.cover-blur");
    if (!main || initializedVideos.has(main)) return;
    initializedVideos.add(main);
    const play = container.querySelector(".cover-play");
    const sound = container.querySelector(".cover-sound");
    // Фон рисует кадры основного видео: второго плеера и перемоток нет.
    const context = blur.getContext("2d");
    let frameRequest = null;
    let lastFrameTime = -Infinity;
    const videoFrames = typeof main.requestVideoFrameCallback === "function";
    /** Рисует уменьшенный кадр основного видео на canvas для размытого фона. */
    function drawFrame() {
      if (!context || main.readyState < 2 || !main.videoWidth) return;
      const scale = Math.min(1, 480 / Math.max(main.videoWidth, main.videoHeight));
      const width = Math.max(1, Math.round(main.videoWidth * scale));
      const height = Math.max(1, Math.round(main.videoHeight * scale));
      if (blur.width !== width || blur.height !== height) {
        blur.width = width;
        blur.height = height;
      }
      context.drawImage(main, 0, 0, width, height);
    }
    /** Отменяет ожидающий кадр фона и сбрасывает время последнего обновления. */
    function stopFrames() {
      lastFrameTime = -Infinity;
      if (frameRequest === null) return;
      if (videoFrames) main.cancelVideoFrameCallback(frameRequest);
      else cancelAnimationFrame(frameRequest);
      frameRequest = null;
    }
    /** Поддерживает один цикл обновления фона и не запускает его для остановленного видео. */
    function scheduleFrame() {
      if (frameRequest !== null || main.paused || main.ended) return;
      /** Обновляет фон не чаще примерно 30 раз в секунду и планирует следующий кадр. */
      const update = (now) => {
        frameRequest = null;
        // Размытый фон не требует частоты исходного видео (например, 60 FPS).
        if (now - lastFrameTime >= 1000 / 30 - 1) {
          drawFrame();
          lastFrameTime = now;
        }
        scheduleFrame();
      };
      frameRequest = videoFrames ? main.requestVideoFrameCallback(update) : requestAnimationFrame(update);
    }
    main.addEventListener("play", () => {
      play.textContent = "Пауза";
      drawFrame();
      scheduleFrame();
    });
    main.addEventListener("pause", () => {
      play.textContent = "Воспроизвести";
      stopFrames();
      drawFrame();
    });
    main.addEventListener("ended", stopFrames);
    main.addEventListener("loadeddata", drawFrame);
    main.addEventListener("seeked", () => { drawFrame(); scheduleFrame(); });
    main.addEventListener("volumechange", () => {
      sound.textContent = main.muted ? "Включить звук" : "Выключить звук";
      sound.setAttribute("aria-pressed", String(!main.muted));
    });
    play.addEventListener("click", () => {
      if (main.paused) main.play().catch(() => { play.textContent = "Повторить воспроизведение"; });
      else main.pause();
    });
    sound.addEventListener("click", () => {
      const enable = main.muted;
      if (enable) document.querySelectorAll("video.cover-main").forEach((video) => { if (video !== main) video.muted = true; });
      main.muted = !enable;
      if (enable) main.play().catch(() => { main.muted = true; });
    });
    if (container.dataset.preview !== "true") {
      // При возврате из истории браузер может восстановить приостановленный плеер.
      // Перезапускаем только основную обложку, не закрытый предпросмотр редактора.
      window.addEventListener("pagehide", () => {
        stopFrames();
        main.pause();
      });
      window.addEventListener("pageshow", (event) => {
        if (!event.persisted) return;
        stopFrames();
        main.pause();
        main.currentTime = 0;
        main.play().then(() => {
          play.textContent = "Пауза";
          drawFrame();
          scheduleFrame();
        }).catch(() => {
          play.textContent = "Воспроизвести";
        });
      });
      main.play().then(() => {
        play.textContent = "Пауза";
        drawFrame();
        scheduleFrame();
      }).catch(() => {});
    }
  }

  document.querySelectorAll("[data-cover-media]").forEach(initializeMedia);
  if (!document.getElementById("profileEditor")) return;

  const editor = document.getElementById("profileEditor");
  const form = document.getElementById("profileEditorForm");
  const avatarPanel = document.getElementById("avatarEditorPanel");
  const coverPanel = document.getElementById("coverEditorPanel");
  const previous = document.getElementById("previousProfileMedia");
  const next = document.getElementById("nextProfileMedia");
  const title = document.getElementById("profileMediaTitle");
  const input = form.elements.namedItem("profile-cover");
  const preview = document.getElementById("coverPreview");
  const error = document.getElementById("coverPreviewError");
  const savedContent = preview.innerHTML;
  let objectUrl = null;

  /** Переключает редактор между аватаром и обложкой, останавливая скрытый предпросмотр. */
  function showPanel(cover) {
    avatarPanel.hidden = cover;
    coverPanel.hidden = !cover;
    previous.hidden = !cover;
    next.hidden = cover;
    title.textContent = cover ? "Обложка" : "Аватар";
    const video = preview.querySelector("video.cover-main");
    if (video) {
      if (cover) video.play().catch(() => {});
      else { video.pause(); video.muted = true; }
    }
  }

  /** Показывает ошибку обложки и не даёт отправить форму с неподходящим файлом. */
  function reportError(message) {
    input.setCustomValidity(message);
    error.textContent = message;
    error.hidden = !message;
  }

  previous.addEventListener("click", () => showPanel(false));
  next.addEventListener("click", () => showPanel(true));
  input.addEventListener("invalid", () => showPanel(true));
  form.addEventListener("invalid", (event) => {
    if (event.target.name.startsWith("profile-avatar")) showPanel(false);
  }, true);
  input.addEventListener("change", () => {
    preview.querySelectorAll("video").forEach((video) => video.pause());
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    reportError("");
    const file = input.files[0];
    if (!file) {
      preview.innerHTML = savedContent;
      initializeMedia(preview);
      return;
    }
    if (file.size > 100 * 1024 * 1024) { reportError("Размер файла должен быть не больше 100 МБ."); return; }
    const videoFile = /\.(mp4|webm)$/i.test(file.name);
    if (!videoFile && !/\.(jpe?g|png|webp)$/i.test(file.name)) {
      reportError("Выберите JPG, PNG, WebP, MP4 или WebM."); return;
    }
    objectUrl = URL.createObjectURL(file);
    const currentUrl = objectUrl;
    preview.replaceChildren();
    const blur = document.createElement(videoFile ? "canvas" : "img");
    const main = document.createElement(videoFile ? "video" : "img");
    blur.className = "cover-blur"; main.className = "cover-main";
    blur.setAttribute("aria-hidden", "true");
    if (!videoFile) {
      blur.alt = ""; main.alt = "Предпросмотр обложки";
      main.addEventListener("error", () => { if (objectUrl === currentUrl) reportError("Не удалось прочитать изображение."); });
    } else {
      reportError("Дождитесь проверки видео.");
      main.muted = true; main.loop = true; main.playsInline = true; main.preload = "metadata";
      main.addEventListener("loadedmetadata", () => {
        if (objectUrl !== currentUrl) return;
        if (!Number.isFinite(main.duration) || main.duration <= 0 || main.duration > 30) {
          reportError("Видео должно длиться не больше 30 секунд."); return;
        }
        reportError("");
        if (!coverPanel.hidden && editor.open) main.play().catch(() => {});
      });
      main.addEventListener("error", () => { if (objectUrl === currentUrl) reportError("Браузер не может воспроизвести видео. Выберите MP4 (H.264) или WebM."); });
    }
    preview.append(blur, main);
    if (videoFile) {
      const controls = document.createElement("div"); controls.className = "cover-controls";
      const play = document.createElement("button"); play.type = "button"; play.className = "cover-play"; play.textContent = "Воспроизвести";
      const sound = document.createElement("button"); sound.type = "button"; sound.className = "cover-sound"; sound.textContent = "Включить звук"; sound.setAttribute("aria-pressed", "false");
      controls.append(play, sound); preview.append(controls); initializeMedia(preview);
    }
    if (!videoFile) blur.src = currentUrl;
    main.src = currentUrl;
  });
  editor.addEventListener("close", () => {
    preview.querySelectorAll("video").forEach((video) => video.pause());
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    reportError("");
    preview.innerHTML = savedContent;
    initializeMedia(preview);
    showPanel(false);
  });
  if (coverPanel.dataset.hasErrors === "true") showPanel(true);
})();
