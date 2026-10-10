/* 分享页评论区：发表、删除、实时字数。
 *
 * 评论为纯文本（不走 Markdown 渲染）：列表刷新时一律用 textContent 写入 DOM，
 * 绝不使用 innerHTML 注入评论内容，与后端的 Jinja2 autoescape 形成双重防护。
 * 依赖 share.js 提供的 `window.api.requestFull`（返回完整响应体）与
 * `window.api.confirmHtml`（支持 HTML 换行的二次确认弹窗）。
 */
(function () {
  "use strict";

  if (!window.api) { return; }

  var root = document.querySelector(".comments");
  if (!root) { return; }

  var MAX_LEN = 500;
  var WARN_LEN = 450;          // 接近上限即转危险色

  var noteId = root.getAttribute("data-note-id");
  var list = root.querySelector("[data-comment-list]");
  var emptyBox = root.querySelector("[data-comment-empty]");
  var headCount = root.querySelector("[data-comment-count]");
  var form = root.querySelector("[data-comment-form]");
  var input = document.getElementById("comment-input");
  var countLabel = root.querySelector("[data-comment-count-label]");
  var request = window.api.requestFull;

  if (!request || !list || !form || !input) { return; }

  // ---------- 工具 ----------
  function hueOf(name) {
    var sum = 0;
    for (var i = 0; i < name.length; i += 1) { sum += name.charCodeAt(i); }
    return sum % 6;
  }

  function pad(value) {
    return (value < 10 ? "0" : "") + value;
  }

  /* UTC ISO 字符串 → 本地时间，格式与 Jinja2 `localtime` 过滤器默认值一致 */
  function formatTime(value) {
    if (!value) { return ""; }
    var date = new Date(value);
    if (isNaN(date.getTime())) { return value; }
    return pad(date.getMonth() + 1) + "-" + pad(date.getDate()) + " " +
      pad(date.getHours()) + ":" + pad(date.getMinutes());
  }

  function setLoading(button, loading) {
    if (!button) { return; }
    button.disabled = Boolean(loading);
    button.classList.toggle("is-loading", Boolean(loading));
    button.setAttribute("aria-busy", loading ? "true" : "false");
  }

  function clear(node) {
    while (node.firstChild) { node.removeChild(node.firstChild); }
  }

  // ---------- 渲染 ----------
  function buildAvatar(comment) {
    var avatar = document.createElement("span");
    if (comment.avatar_url) {
      avatar.className = "avatar avatar--sm";
      var img = document.createElement("img");
      img.src = comment.avatar_url;
      img.alt = comment.username + " 的头像";
      avatar.appendChild(img);
      return avatar;
    }
    avatar.className = "avatar avatar--sm avatar--initial";
    avatar.setAttribute("data-hue", String(hueOf(comment.username)));
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = (comment.username || "").trim().charAt(0) || "?";
    return avatar;
  }

  function buildComment(comment) {
    var item = document.createElement("li");
    var article = document.createElement("article");
    article.className = "comment";
    article.setAttribute("data-comment-id", String(comment.id));

    var head = document.createElement("header");
    head.className = "comment__head";
    head.appendChild(buildAvatar(comment));

    var author = document.createElement("span");
    author.className = "comment__author";
    author.textContent = "@" + comment.username;
    head.appendChild(author);

    var time = document.createElement("time");
    time.className = "comment__time";
    time.setAttribute("datetime", comment.created_at);
    time.textContent = formatTime(comment.created_at);
    head.appendChild(time);

    if (comment.can_delete) {
      var del = document.createElement("button");
      del.className = "btn btn--ghost comment__delete";
      del.type = "button";
      del.setAttribute("data-comment-delete", "");
      del.setAttribute("data-comment-id", String(comment.id));
      del.setAttribute("aria-label", "删除评论");
      del.textContent = "删除";
      head.appendChild(del);
    }
    article.appendChild(head);

    // 纯文本写入，禁止 innerHTML
    var body = document.createElement("p");
    body.className = "comment__body";
    body.textContent = comment.content;
    article.appendChild(body);

    item.appendChild(article);
    return item;
  }

  function render(comments) {
    clear(list);
    comments.forEach(function (comment) { list.appendChild(buildComment(comment)); });

    if (headCount) { headCount.textContent = String(comments.length); }
    if (emptyBox) { emptyBox.hidden = comments.length > 0; }
  }

  function refresh() {
    return request("/api/notes/" + noteId + "/comments", { method: "GET" }).then(function (payload) {
      if (!payload || payload.code !== "OK") {
        if (payload) { window.api.toast(payload.message, "error"); }
        return;
      }
      render(payload.data.comments);
    });
  }

  // ---------- 字数 ----------
  function updateCount() {
    var length = input.value.length;
    if (countLabel) {
      countLabel.textContent = length + "/" + MAX_LEN;
      countLabel.classList.toggle("is-limit", length >= WARN_LEN);
    }
  }

  input.addEventListener("input", updateCount);
  updateCount();

  // ---------- 发表 ----------
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var button = form.querySelector('button[type="submit"]');
    var content = input.value.trim();

    if (!content) {
      window.api.toast("评论内容不能为空", "error");
      input.focus();
      return;
    }
    if (content.length > MAX_LEN) {
      window.api.toast("评论最多 " + MAX_LEN + " 字", "error");
      input.focus();
      return;
    }

    setLoading(button, true);
    request("/api/notes/" + noteId + "/comments", {
      method: "POST",
      body: { content: content },
    }).then(function (payload) {
      setLoading(button, false);
      if (!payload) {
        window.api.toast("网络异常，请稍后重试", "error");
        return;
      }
      if (payload.code !== "OK") {
        window.api.toast(payload.message, "error");
        return;                  // 保留输入内容，便于修改后重试
      }
      input.value = "";
      updateCount();
      window.api.toast(payload.message, "success");
      refresh();
    });
  });

  // ---------- 删除 ----------
  function deleteComment(commentId) {
    request("/api/comments/" + commentId, { method: "DELETE", body: {} }).then(function (payload) {
      if (!payload) {
        window.api.toast("网络异常，请稍后重试", "error");
        return;
      }
      if (payload.code !== "OK") {
        window.api.toast(payload.message, "error");
        return;
      }
      window.api.toast(payload.message, "success");
      refresh();
    });
  }

  list.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-comment-delete]");
    if (!button) { return; }
    event.preventDefault();
    var commentId = button.getAttribute("data-comment-id");

    if (window.api.confirmHtml) {
      window.api.confirmHtml({
        title: "删除评论",
        html: "删除后无法恢复。<br>确定删除这条评论吗？",
        confirmLabel: "删除",
        danger: true,
        onConfirm: function () { deleteComment(commentId); },
      }, button);
      return;
    }
    if (window.api.confirmDialog("删除后无法恢复。确定删除这条评论吗？")) {
      deleteComment(commentId);
    }
  });
})();
