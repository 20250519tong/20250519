/* 分享交互：分享弹窗、复制链接、分享页「关闭分享」、密码解锁表单。
 *
 * 写请求统一使用 `api.requestFull()`（返回完整响应体 {code,message,data}）：
 * 关闭分享等删除类接口成功时 data 为 null，`api.request()` 只回传 data 无法区分
 * 成功与失败；解锁页还需要就地展示 message。成功判定一律以 `code === "OK"` 为准。
 */
(function () {
  "use strict";

  if (!window.api) { return; }

  var requestFull = window.api.requestFull;

  var shareDialogEl = null;
  var confirmEl = null;
  var activeModal = null;
  var lastTrigger = null;
  var confirmHandler = null;
  var dialogNoteId = null;

  var CLOSE_SHARE_HTML = "关闭后该链接立即失效，且需要重新生成新的链接。<br>确定关闭分享吗？";

  // ---------- 剪贴板（含降级提示） ----------
  function copyToClipboard(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      return navigator.clipboard.writeText(text).then(
        function () { return true; },
        function () { return false; }
      );
    }
    return Promise.resolve(false);
  }

  function copyLink(text) {
    copyToClipboard(text).then(function (ok) {
      if (ok) {
        window.api.toast("链接已复制", "success");
      } else {
        window.api.toast("复制失败，请手动复制地址栏链接", "error");
      }
    });
  }

  // ---------- 弹窗骨架与焦点管理 ----------
  function modalRoot() {
    return document.getElementById("share-dialog-root") || document.body;
  }

  function createModal(innerHTML) {
    var modal = document.createElement("div");
    modal.className = "modal";
    modal.setAttribute("aria-hidden", "true");
    modal.innerHTML = innerHTML;
    modal.addEventListener("click", function (event) {
      if (event.target === modal) { closeModal(); }
    });
    modalRoot().appendChild(modal);
    return modal;
  }

  function openModal(modal, trigger, focusTarget) {
    activeModal = modal;
    if (trigger) { lastTrigger = trigger; }
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    var target = focusTarget ||
      modal.querySelector("input:not([hidden]), textarea, button:not([hidden])");
    if (target) { target.focus(); }
  }

  function closeModal() {
    if (!activeModal) { return; }
    var modal = activeModal;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    activeModal = null;
    confirmHandler = null;
    if (lastTrigger && document.contains(lastTrigger)) { lastTrigger.focus(); }
    lastTrigger = null;
  }

  document.addEventListener("keydown", function (event) {
    if (!activeModal || !activeModal.classList.contains("is-open")) { return; }

    if (event.key === "Escape") {
      event.preventDefault();
      closeModal();
      return;
    }
    if (event.key !== "Tab") { return; }

    var nodes = activeModal.querySelectorAll(
      'button:not([hidden]), input:not([hidden]), textarea, a[href], [tabindex]:not([tabindex="-1"])'
    );
    var focusables = [];
    for (var i = 0; i < nodes.length; i += 1) {
      if (nodes[i].offsetParent !== null) { focusables.push(nodes[i]); }
    }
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
  });

  function setLoading(button, loading) {
    if (!button) { return; }
    button.disabled = Boolean(loading);
    button.classList.toggle("is-loading", Boolean(loading));
    button.setAttribute("aria-busy", loading ? "true" : "false");
  }

  // ---------- 二次确认弹窗（支持 HTML 换行） ----------
  function buildConfirm() {
    confirmEl = createModal([
      '<div class="modal__dialog" role="dialog" aria-modal="true" ',
      'aria-labelledby="share-confirm-title" aria-describedby="share-confirm-desc">',
      '<h2 class="modal__title" id="share-confirm-title">确认操作</h2>',
      '<p class="modal__desc" id="share-confirm-desc"></p>',
      '<div class="modal__actions">',
      '<button class="btn btn--ghost" type="button" data-confirm-cancel>取消</button>',
      '<button class="btn btn--primary" type="button" data-confirm-ok>确认</button>',
      '</div>',
      '</div>',
    ].join(""));

    confirmEl.querySelector("[data-confirm-cancel]").addEventListener("click", closeModal);
    confirmEl.querySelector("[data-confirm-ok]").addEventListener("click", function () {
      var handler = confirmHandler;
      closeModal();
      if (handler) { handler(); }
    });
    return confirmEl;
  }

  function openConfirm(options, trigger) {
    var modal = confirmEl || buildConfirm();
    confirmHandler = options.onConfirm || null;
    modal.querySelector("#share-confirm-title").textContent = options.title;
    // 文案由本文件静态提供（不含用户输入），故允许使用 HTML 以保留换行
    modal.querySelector("#share-confirm-desc").innerHTML = options.html;
    var okButton = modal.querySelector("[data-confirm-ok]");
    okButton.textContent = options.confirmLabel;
    okButton.className = options.danger ? "btn btn--danger" : "btn btn--primary";
    openModal(modal, trigger, okButton);
  }

  window.api.confirmHtml = openConfirm;

  // ---------- 分享弹窗 ----------
  function buildShareDialog() {
    shareDialogEl = createModal([
      '<div class="modal__dialog share-dialog" role="dialog" aria-modal="true" ',
      'aria-labelledby="share-dialog-title">',
      '<h2 class="modal__title" id="share-dialog-title">分享笔记</h2>',
      '<p class="modal__desc" data-share-hint>生成链接后，其他登录用户可凭链接查看这篇笔记。</p>',

      '<div class="share-dialog__field" data-share-field>',
      '<label class="field__label" for="share-password">访问密码（可选）</label>',
      '<input class="input" id="share-password" data-share-password type="password" ',
      'placeholder="留空表示不需要密码" autocomplete="new-password" aria-describedby="share-error">',
      '<p class="field__error" id="share-error" role="alert"></p>',
      '</div>',

      '<div class="share-dialog__result" data-share-result hidden>',
      '<label class="field__label" for="share-link">分享链接</label>',
      '<input class="input share-dialog__link" id="share-link" data-share-link type="text" readonly>',
      '</div>',

      '<div class="modal__actions share-dialog__actions">',
      '<button class="btn btn--ghost" type="button" data-share-copy hidden>复制链接</button>',
      '<button class="btn btn--danger" type="button" data-share-close hidden>关闭分享</button>',
      '<button class="btn btn--ghost" type="button" data-share-dismiss>取消</button>',
      '<button class="btn btn--primary" type="button" data-share-generate>',
      '<span class="btn__label">生成链接</span><span class="spinner" aria-hidden="true"></span>',
      '</button>',
      '</div>',
      '</div>',
    ].join(""));

    shareDialogEl.querySelector("[data-share-dismiss]").addEventListener("click", closeModal);
    shareDialogEl.querySelector("[data-share-generate]").addEventListener("click", generateShare);
    shareDialogEl.querySelector("[data-share-copy]").addEventListener("click", function () {
      copyLink(shareDialogEl.querySelector("[data-share-link]").value);
    });
    shareDialogEl.querySelector("[data-share-close]").addEventListener("click", function () {
      askCloseShare(shareDialogEl.querySelector("[data-share-close]"), dialogNoteId, resetShareDialog);
    });
    return shareDialogEl;
  }

  function resetShareDialog() {
    shareDialogEl.querySelector("[data-share-field]").hidden = false;
    shareDialogEl.querySelector("[data-share-result]").hidden = true;
    shareDialogEl.querySelector("[data-share-generate]").hidden = false;
    shareDialogEl.querySelector("[data-share-copy]").hidden = true;
    shareDialogEl.querySelector("[data-share-close]").hidden = true;
    shareDialogEl.querySelector("[data-share-password]").value = "";
    shareDialogEl.querySelector("#share-error").textContent = "";
    shareDialogEl.querySelector("[data-share-link]").value = "";
  }

  function showShareResult(data) {
    shareDialogEl.querySelector("[data-share-field]").hidden = true;
    shareDialogEl.querySelector("[data-share-result]").hidden = false;
    shareDialogEl.querySelector("[data-share-generate]").hidden = true;
    shareDialogEl.querySelector("[data-share-copy]").hidden = false;
    shareDialogEl.querySelector("[data-share-close]").hidden = false;
    shareDialogEl.querySelector("[data-share-link]").value = window.location.origin + data.url;
    shareDialogEl.querySelector("[data-share-copy]").focus();
  }

  function openShareDialog(noteId, trigger) {
    var modal = shareDialogEl || buildShareDialog();
    dialogNoteId = noteId;
    resetShareDialog();
    openModal(modal, trigger, modal.querySelector("[data-share-password]"));
  }

  window.api.shareDialog = openShareDialog;

  function generateShare() {
    var passwordInput = shareDialogEl.querySelector("[data-share-password]");
    var errorBox = shareDialogEl.querySelector("#share-error");
    var button = shareDialogEl.querySelector("[data-share-generate]");
    var password = passwordInput.value;

    if (password && (password.length < 8 || password.length > 64)) {
      errorBox.textContent = "分享密码长度需为 8-64 位";
      passwordInput.focus();
      return;
    }
    errorBox.textContent = "";

    setLoading(button, true);
    requestFull("/api/notes/" + dialogNoteId + "/share", {
      method: "POST",
      body: password ? { password: password } : {},
    }).then(function (payload) {
      setLoading(button, false);
      if (!payload) {
        window.api.toast("网络异常，请稍后重试", "error");
        return;
      }
      if (payload.code !== "OK") {
        errorBox.textContent = payload.message;
        window.api.toast(payload.message, "error");
        return;
      }
      showShareResult(payload.data);
      window.api.toast(payload.message, "success");
    });
  }

  function askCloseShare(trigger, noteId, onClosed) {
    openConfirm({
      title: "关闭分享",
      html: CLOSE_SHARE_HTML,
      confirmLabel: "关闭分享",
      danger: true,
      onConfirm: function () {
        requestFull("/api/notes/" + noteId + "/share", { method: "DELETE", body: {} })
          .then(function (payload) {
            if (!payload || payload.code !== "OK") {
              if (payload) { window.api.toast(payload.message, "error"); }
              return;
            }
            window.api.toast(payload.message, "success");
            if (onClosed) { onClosed(); }
          });
      },
    }, trigger);
  }

  // ---------- 页面事件 ----------
  document.addEventListener("click", function (event) {
    var node = event.target.closest &&
      event.target.closest("[data-share-dialog], [data-copy-link], [data-share-close-direct]");
    if (!node) { return; }

    if (node.hasAttribute("data-share-dialog")) {
      event.preventDefault();
      openShareDialog(node.getAttribute("data-note-id"), node);
    } else if (node.hasAttribute("data-copy-link")) {
      event.preventDefault();
      copyLink(window.location.href);
    } else {
      event.preventDefault();
      var noteId = node.getAttribute("data-note-id");
      askCloseShare(node, noteId, function () {
        window.location.href = "/notes/" + noteId;
      });
    }
  });

  // ---------- 解锁表单 ----------
  var unlockForm = document.getElementById("unlock-form");
  if (unlockForm) {
    unlockForm.addEventListener("submit", function (event) {
      event.preventDefault();
      var token = unlockForm.getAttribute("data-token");
      var input = document.getElementById("unlock-password");
      var errorBox = document.getElementById("unlock-error");
      var button = unlockForm.querySelector('button[type="submit"]');

      if (!input.value) {
        errorBox.textContent = "请输入访问密码";
        input.focus();
        return;
      }
      errorBox.textContent = "";

      setLoading(button, true);
      requestFull("/api/shares/" + encodeURIComponent(token) + "/verify", {
        method: "POST",
        body: { password: input.value },
      }).then(function (payload) {
        setLoading(button, false);
        if (!payload) {
          errorBox.textContent = "网络异常，请稍后重试";
          return;
        }
        if (payload.code === "OK") {
          window.location.href = payload.data.redirect;
          return;
        }
        errorBox.textContent = payload.message;
        input.focus();
        input.select();
      });
    });
  }
})();
