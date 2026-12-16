(() => {
  const back = document.querySelector("[data-post-back]");
  if (back) {
    // Сохраняем адрес входа в пост, а отправка комментариев не создаёт переходов.
    let destination = history.state?.postReturnUrl;
    try {
      const referrer = new URL(document.referrer);
      if (!destination && referrer.origin === location.origin && referrer.pathname !== location.pathname) destination = referrer.href;
      const safe = new URL(destination || back.href, location.href);
      back.href = safe.origin === location.origin && safe.pathname !== location.pathname ? safe.href : back.href;
      history.replaceState({...history.state, postReturnUrl: back.href}, "", location.href);
    } catch { /* При прямом открытии используем ссылку на ленту. */ }
  }
  const list = document.querySelector(".comments-list");
  const menu = document.getElementById("commentActionsDialog");
  if (!list || !menu) return;
  let selected = null;
  let busy = false;
  const feedback = document.getElementById("favoriteFeedback");
  /** Показывает ошибку операции с комментариями, не перезагружая страницу. */
  function error(message) { feedback.textContent = message; feedback.hidden = false; }
  /** Выполняет запрос и проверяет, что сервер вернул HTML ветки комментариев. */
  async function send(url, options = {}) {
    const response = await fetch(url, {credentials: "same-origin", ...options, headers: {Accept: "application/json", ...options.headers}});
    const result = await response.json().catch(() => ({error: "Не удалось выполнить действие. Обновите страницу и попробуйте ещё раз."}));
    if (!response.ok || !result.html) throw new Error(result.error || "Не удалось выполнить действие.");
    return result;
  }
  /** Обновляет одну ветку и счётчики, при необходимости прокручивая к новой реплике. */
  function apply(result, focusId) {
    const template = document.createElement("template");
    template.innerHTML = result.html;
    const node = template.content.firstElementChild;
    const old = list.querySelector(`[data-thread-id="${result.thread_id}"]`);
    if (result.remove_thread) { old?.remove(); }
    else if (old) { old.replaceWith(node); }
    else { list.prepend(node); }
    const empty = list.querySelector("[data-comments-empty]");
    if (list.querySelector(".comment-thread")) empty?.remove();
    else if (!empty) {
      const p = document.createElement("p"); p.dataset.commentsEmpty = "";
      p.textContent = "Комментариев пока нет. Будьте первым!"; list.append(p);
    }
    document.querySelectorAll("[data-post-comment-count]").forEach(counter => {
      counter.textContent = result.formatted_comments; counter.title = String(result.comments_count);
      counter.closest("a")?.setAttribute("aria-label", `Комментарии: ${result.comments_count}`);
    });
    if (focusId) {
      const card = document.getElementById(`comment-${focusId}`);
      card?.scrollIntoView({block: "center", behavior: "smooth"});
      card?.querySelector(".comment-actions-trigger")?.focus({preventScroll: true});
    }
    feedback.hidden = true;
  }
  document.addEventListener("submit", async event => {
    const form = event.target.closest(".comment-create-form, .comment-reply-form");
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    if (button.disabled) return;
    button.disabled = true;
    try {
      const result = await send(form.getAttribute("action"), {method: "POST", body: new FormData(form)});
      form.reset();
      apply(result, result.focus_id || result.thread_id);
    } catch (e) { error(e.message); }
    finally { button.disabled = false; }
  });
  document.addEventListener("click", async event => {
    const trigger = event.target.closest(".comment-actions-trigger");
    if (trigger) {
      selected?.closest(".comment-card")?.classList.remove("is-selected");
      selected = trigger;
      selected.closest(".comment-card").classList.add("is-selected");
      menu.querySelector("[data-comment-delete]").hidden = trigger.dataset.canDelete !== "true";
      menu.showModal(); return;
    }
    if (event.target.closest("[data-reply-cancel]")) {
      event.target.closest(".comment-reply-form").remove(); return;
    }
    const toggle = event.target.closest(".comment-replies-toggle");
    if (toggle && !toggle.disabled) {
      const container = document.getElementById(toggle.getAttribute("aria-controls"));
      if (toggle.getAttribute("aria-expanded") === "true") {
        container.hidden = true; toggle.setAttribute("aria-expanded", "false"); return;
      }
      toggle.disabled = true;
      try { apply(await send(toggle.dataset.threadUrl)); }
      catch (e) { error(e.message); }
      finally { toggle.disabled = false; }
    }
  });
  menu.addEventListener("close", () => selected?.closest(".comment-card")?.classList.remove("is-selected"));
  menu.querySelector("[data-comment-menu-close]").addEventListener("click", () => menu.close());
  menu.querySelector("[data-comment-reply]")?.addEventListener("click", () => {
    if (!selected) return;
    document.querySelector(".comment-reply-form")?.remove();
    const form = document.getElementById("replyComposerTemplate").content.firstElementChild.cloneNode(true);
    form.action = selected.dataset.replyUrl;
    form.querySelector("[data-reply-recipient]").textContent = `@${selected.dataset.recipient}`;
    selected.closest(".comment-card").after(form);
    menu.close();
    form.querySelector("textarea").focus();
  });
  const deletion = document.getElementById("commentDeleteDialog");
  let deletionTarget = null;
  menu.querySelector("[data-comment-delete]").addEventListener("click", () => {
    if (!selected || selected.dataset.canDelete !== "true" || busy) return;
    deletionTarget = selected;
    const reply = !!selected.closest(".comment-reply");
    document.getElementById("commentDeleteTitle").textContent = reply ? "Удалить ответ?" : "Удалить комментарий?";
    menu.close();
    deletion.showModal();
  });
  deletion.querySelector("[data-comment-delete-cancel]").addEventListener("click", () => deletion.close());
  deletion.addEventListener("close", () => {
    deletionTarget?.focus({preventScroll: true});
    deletionTarget = null;
  });
  deletion.querySelector("[data-comment-delete-confirm]").addEventListener("click", async () => {
    if (!deletionTarget || busy) return;
    busy = true;
    const target = deletionTarget;
    const button = deletion.querySelector("[data-comment-delete-confirm]");
    button.disabled = true;
    const token = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
    try {
      const result = await send(target.dataset.deleteUrl, {
        method: "POST", headers: {"X-CSRFToken": token},
        body: new URLSearchParams({confirm_delete: "yes"}),
      });
      deletion.close(); apply(result);
    } catch (e) { deletion.close(); error(e.message); }
    finally { busy = false; button.disabled = false; }
  });
})();
