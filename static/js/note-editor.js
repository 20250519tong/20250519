/* 写笔记 / 编辑笔记：标题、标签 chip、双栏预览（防抖 300ms）、存草稿与发布。
   预览 HTML 只能来自服务端 /api/markdown/preview，前端不自行拼接 Markdown。 */
(function () {
  "use strict";

  var DEBOUNCE_MS = 300;
  var MAX_TAGS = 5;

  var form = document.getElementById("note-form");
  if (!form) { return; }

  var titleEl = document.getElementById("note-title");
  var contentEl = document.getElementById("note-content");
  var previewEl = document.getElementById("note-preview");
  var tagListEl = document.getElementById("tag-list");
  var tagInputEl = document.getElementById("tag-input");
  var tagErrorEl = document.getElementById("err-tags");
  var buttons = Array.prototype.slice.call(form.querySelectorAll("[data-action]"));

  // 编辑页带 data-note-id 走 PUT，写笔记页走 POST；data-status 为当前状态（按钮文案由服务端渲染）
  var noteId = form.getAttribute("data-note-id");
  var currentStatus = form.getAttribute("data-status") || "draft";
  var submitUrl = noteId ? "/api/notes/" + noteId : "/api/notes";
  var submitMethod = noteId ? "PUT" : "POST";

  var timer = null;
  var dirty = false;
  var submitting = false;

  // ---------- 预览（防抖 300ms，请求自动合并） ----------
  function schedulePreview() {
    window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      if (!previewEl.innerHTML) { previewEl.classList.add("is-loading"); }
      window.api.preview(contentEl.value).then(function (html) {
        previewEl.classList.remove("is-loading");
        if (html === null) {
          // 失败时提示不可用，textarea 中的原文保持不变
          previewEl.textContent = "预览暂时不可用";
          return;
        }
        previewEl.innerHTML = html;
      });
    }, DEBOUNCE_MS);
  }

  // ---------- 标签 chip ----------
  function setTagError(message) {
    if (tagErrorEl) { tagErrorEl.textContent = message || ""; }
  }

  function collectTags() {
    return Array.prototype.map.call(tagListEl.querySelectorAll("[data-tag]"), function (chip) {
      return chip.getAttribute("data-tag");
    });
  }

  function createChip(name) {
    var chip = document.createElement("li");
    chip.className = "chip";
    chip.setAttribute("data-tag", name);
    chip.appendChild(document.createTextNode(name));

    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "chip__remove";
    remove.setAttribute("aria-label", "移除标签 " + name);
    remove.textContent = "×";
    remove.addEventListener("click", function () {
      chip.remove();
      setTagError("");
    });
    chip.appendChild(remove);
    return chip;
  }

  function addTag(raw) {
    var name = (raw || "").trim();
    if (!name) { return; }
    var current = collectTags();
    if (current.indexOf(name) >= 0) {
      setTagError("");
      return;
    }
    if (current.length >= MAX_TAGS) {
      setTagError("标签最多添加 " + MAX_TAGS + " 个");
      return;
    }
    tagListEl.appendChild(createChip(name));
    setTagError("");
  }

  if (tagInputEl && tagListEl) {
    tagInputEl.addEventListener("keydown", function (event) {
      if (event.key !== "Enter") { return; }
      event.preventDefault();
      addTag(tagInputEl.value);
      tagInputEl.value = "";
    });
  }

  // ---------- 提交 ----------
  function setBusy(busy) {
    submitting = busy;
    buttons.forEach(function (button) {
      button.disabled = busy;
      button.classList.toggle("is-loading", busy);
      button.setAttribute("aria-busy", busy ? "true" : "false");
    });
  }

  function submit(action) {
    if (submitting) { return; }
    var status = action === "publish" ? "published" : "draft";
    setBusy(true);

    window.api.request(submitUrl, {
      method: submitMethod,
      body: {
        title: titleEl.value,
        content: contentEl.value,
        tags: collectTags(),
        status: status,
      },
    }).then(function (res) {
      if (!res) {
        setBusy(false);
        return;
      }
      dirty = false;
      // PUT 返回笔记当前状态，POST 只返回 id，回退到本次提交的目标状态
      var finalStatus = res.status || status || currentStatus;
      window.api.toast(finalStatus === "published" ? "发布成功" : "已保存草稿", "success");
      var target = "/notes/" + (res.id || noteId);
      // 留出提示可见时间，按钮保持禁用以防重复提交
      window.setTimeout(function () { window.location.href = target; }, 600);
    });
  }

  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      submit(button.getAttribute("data-action"));
    });
  });

  form.addEventListener("submit", function (event) { event.preventDefault(); });

  // ---------- 输入变更与离开提醒 ----------
  titleEl.addEventListener("input", function () { dirty = true; });
  contentEl.addEventListener("input", function () {
    dirty = true;
    schedulePreview();
  });

  window.addEventListener("beforeunload", function (event) {
    if (!dirty) { return; }
    event.preventDefault();
    event.returnValue = "";
  });

  // ---------- <768px 的「编辑 / 预览」分段切换 ----------
  var paneSource = document.getElementById("pane-source");
  var panePreview = document.getElementById("pane-preview");
  var switchTabs = Array.prototype.slice.call(document.querySelectorAll(".editor__switch-tab"));

  switchTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      var showPreview = tab.id === "tab-preview";
      paneSource.hidden = showPreview;
      panePreview.hidden = !showPreview;
      switchTabs.forEach(function (other) {
        var active = other === tab;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-selected", active ? "true" : "false");
      });
    });
  });

  if (window.matchMedia && paneSource && panePreview) {
    var desktop = window.matchMedia("(min-width: 768px)");
    var resetPanes = function () {
      if (desktop.matches) {
        paneSource.hidden = false;
        panePreview.hidden = false;
        return;
      }
      var previewTab = document.getElementById("tab-preview");
      var showPreview = Boolean(previewTab && previewTab.classList.contains("is-active"));
      paneSource.hidden = showPreview;
      panePreview.hidden = !showPreview;
    };
    resetPanes();
    if (desktop.addEventListener) { desktop.addEventListener("change", resetPanes); }
  }

  // ---------- 768–1023px 的「预览可折叠」（设计文档 8.3） ----------
  var previewToggle = form.querySelector("[data-preview-toggle]");
  var panesEl = form.querySelector(".editor__panes");
  if (previewToggle && panesEl) {
    previewToggle.addEventListener("click", function () {
      var collapsed = panesEl.classList.toggle("is-preview-collapsed");
      previewToggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
      var label = previewToggle.querySelector("[data-preview-toggle-label]");
      if (label) { label.textContent = collapsed ? "展开预览" : "收起预览"; }
    });
  }

  // 编辑页预填正文时立即渲染一次预览
  if (contentEl.value.trim()) { schedulePreview(); }
})();
