/* 我的笔记 / 回收站 / 详情页的破坏性操作：删除、恢复、彻底删除。
   统一使用 .modal 二次确认弹窗：role="dialog" + aria-modal + aria-labelledby，
   打开时焦点移入主按钮并锁定在弹窗内，Esc 关闭并把焦点归还触发按钮。 */
(function () {
  "use strict";

  if (!window.api) { return; }

  var modal = null;
  var lastTrigger = null;
  var confirmHandler = null;

  // ---------- 弹窗 ----------
  function buildModal() {
    modal = document.createElement("div");
    modal.className = "modal";
    modal.setAttribute("aria-hidden", "true");
    modal.innerHTML = [
      '<div class="modal__dialog" role="dialog" aria-modal="true" ',
      'aria-labelledby="confirm-title" aria-describedby="confirm-desc">',
      '<h2 class="modal__title" id="confirm-title">确认操作</h2>',
      '<p class="modal__desc" id="confirm-desc"></p>',
      '<div class="modal__actions">',
      '<button class="btn btn--ghost" type="button" data-modal-cancel>取消</button>',
      '<button class="btn btn--danger" type="button" data-modal-confirm>',
      '<span class="btn__label">确认</span>',
      '<span class="spinner" aria-hidden="true"></span>',
      "</button>",
      "</div>",
      "</div>",
    ].join("");
    document.body.appendChild(modal);

    modal.addEventListener("click", function (event) {
      if (event.target === modal) { close(); }          // 点击遮罩关闭
    });
    modal.querySelector("[data-modal-cancel]").addEventListener("click", close);
    modal.querySelector("[data-modal-confirm]").addEventListener("click", function () {
      var handler = confirmHandler;
      close();
      if (handler) { handler(); }
    });
    document.addEventListener("keydown", onKeydown);
  }

  function onKeydown(event) {
    if (!modal || !modal.classList.contains("is-open")) { return; }

    if (event.key === "Escape") {
      event.preventDefault();
      close();
      return;
    }
    if (event.key !== "Tab") { return; }

    var focusables = modal.querySelectorAll(
      'button, a[href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );
    if (!focusables.length) { return; }
    var first = focusables[0];
    var last = focusables[focusables.length - 1];

    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  function open(options, trigger) {
    if (!modal) { buildModal(); }
    lastTrigger = trigger || null;
    confirmHandler = options.onConfirm || null;
    modal.querySelector("#confirm-title").textContent = options.title;
    modal.querySelector("#confirm-desc").textContent = options.description;
    modal.querySelector("[data-modal-confirm] .btn__label").textContent = options.confirmLabel;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    modal.querySelector("[data-modal-confirm]").focus();   // 焦点移入主按钮
  }

  function close() {
    if (!modal || !modal.classList.contains("is-open")) { return; }
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    confirmHandler = null;
    if (lastTrigger && document.contains(lastTrigger)) { lastTrigger.focus(); }
    lastTrigger = null;
  }

  // ---------- 卡片与空状态 ----------
  function setLoading(button, loading) {
    if (!button) { return; }
    button.disabled = Boolean(loading);
    button.classList.toggle("is-loading", Boolean(loading));
    button.setAttribute("aria-busy", loading ? "true" : "false");
  }

  function cardOf(button) {
    return button ? button.closest(".note-card") : null;
  }

  function emptyState() {
    var box = document.createElement("div");
    box.className = "empty-state";
    if (document.getElementById("sec-trash")) {
      box.innerHTML = [
        "<h3>回收站是空的</h3>",
        "<p>删除的笔记会先移入这里，可以随时恢复或彻底删除。</p>",
        '<a class="btn btn--ghost" href="/profile/notes">回到我的笔记</a>',
      ].join("");
      return box;
    }
    // 有筛选条件时用「无结果」文案，否则用「还没有笔记」文案（两种文案不可混用）
    if (/[?&](q|tag)=[^&]/.test(window.location.search)) {
      box.innerHTML = [
        "<h3>没有找到匹配的笔记</h3>",
        "<p>换个关键词，或清除标签筛选后再试。</p>",
        '<a class="btn btn--ghost" href="/profile/notes">清空筛选</a>',
      ].join("");
      return box;
    }
    box.innerHTML = [
      "<h3>还没有笔记，写下第一条吧</h3>",
      "<p>记录当下的想法，之后随时可以继续编辑。</p>",
      '<a class="btn btn--primary" href="/notes/new">写笔记</a>',
    ].join("");
    return box;
  }

  function removeCard(card) {
    if (!card) { return; }
    var list = card.closest(".note-cards");
    var item = card.closest("li") || card;
    var parent = item.parentNode;
    item.remove();
    // 列表清空后展示对应空状态
    if (list && !list.querySelector(".note-card") && parent) {
      parent.replaceChild(emptyState(), list);
    }
  }

  // ---------- 操作 ----------
  // 用 requestFull 而非 request：删除/恢复/彻底删除成功时后端返回 data:null，
  // 而 request() 只回传 data，无法与失败区分（详见 api.js 注释）。
  function request(url, method, message, button, card, redirect) {
    setLoading(button, true);
    window.api.requestFull(url, { method: method, body: {} }).then(function (res) {
      if (!res) {
        setLoading(button, false);      // 网络异常或 401 跳转中，提示已由 api.js 处理
        return;
      }
      if (res.code !== "OK") {
        window.api.toast(res.message || "网络异常，请稍后重试", "error");
        setLoading(button, false);
        return;
      }
      window.api.toast(message, "success");
      if (card) {
        removeCard(card);
        return;
      }
      if (redirect) { window.location.href = redirect; }
      else { setLoading(button, false); }
    });
  }

  function askDelete(button) {
    var noteId = button.getAttribute("data-note-id");
    var card = cardOf(button);
    open({
      title: "删除笔记",
      description: "笔记将移入回收站，可以随时恢复。",
      confirmLabel: "删除",
      onConfirm: function () {
        request("/api/notes/" + noteId, "DELETE", "已移入回收站", button, card,
                card ? null : "/profile/notes");
      },
    }, button);
  }

  function restoreNote(button) {
    var noteId = button.getAttribute("data-note-id");
    request("/api/notes/" + noteId + "/restore", "POST", "已恢复",
            button, cardOf(button), null);
  }

  function askForceDelete(button) {
    var noteId = button.getAttribute("data-note-id");
    open({
      title: "彻底删除笔记",
      description: "笔记及其标签关联、评论、收藏与分享记录将被永久清除，不可恢复。",
      confirmLabel: "彻底删除",
      onConfirm: function () {
        request("/api/notes/" + noteId + "/force", "DELETE", "已彻底删除",
                button, cardOf(button), null);
      },
    }, button);
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-action]");
    if (!button) { return; }
    var action = button.getAttribute("data-action");
    if (action === "delete") {
      event.preventDefault();
      askDelete(button);
    } else if (action === "restore") {
      restoreNote(button);
    } else if (action === "force") {
      askForceDelete(button);
    }
  });
})();
