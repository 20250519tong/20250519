/* 全站统一请求封装与提示工具，导出 window.api */
(function () {
  "use strict";

  // 401 时已跳转登录页，request() 据此避免再弹一条「网络异常」的误报
  var redirectingToLogin = false;

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function region() {
    return document.querySelector(".toast-region");
  }

  // 同一时刻最多一条提示：成功 3s 自动消失，错误需手动关闭
  function toast(message, type) {
    var box = region();
    if (!box) {
      window.alert(message);
      return;
    }
    box.innerHTML = "";

    var node = document.createElement("div");
    node.className = "toast toast--" + (type || "info");
    // 成功用外层容器的 role="status" + aria-live="polite"；
    // 错误在容器内另渲染 role="alert" + aria-live="assertive" 节点，供读屏立即播报（设计文档 8.5）
    if (type === "error") {
      node.setAttribute("role", "alert");
      node.setAttribute("aria-live", "assertive");
    }

    var text = document.createElement("span");
    text.textContent = message;
    node.appendChild(text);

    if (type === "error") {
      var close = document.createElement("button");
      close.type = "button";
      close.setAttribute("aria-label", "关闭提示");
      close.textContent = "×";
      close.addEventListener("click", function () { node.remove(); });
      node.appendChild(close);
    } else {
      window.setTimeout(function () {
        if (node.parentNode === box) { node.remove(); }
      }, 3000);
    }

    box.appendChild(node);
  }

  /* 全站唯一的传输层：发请求、解析 JSON、处理 401 跳转。
     返回完整响应体 {code, message, data}；网络异常或 401 时返回 null。
     不自动弹提示，由调用方按 code 决定提示方式。 */
  async function requestFull(url, options) {
    options = options || {};
    var init = {
      method: options.method || "GET",
      headers: {},
      credentials: "same-origin",
    };

    if (options.body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    } else if (options.form) {
      init.body = options.form;
      init.headers["X-Requested-With"] = "XMLHttpRequest";
    }

    var response;
    try {
      response = await fetch(url, init);
    } catch (error) {
      return null;
    }

    var payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      payload = null;
    }

    if (payload && payload.code === "UNAUTHORIZED") {
      redirectingToLogin = true;
      var next = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.href = "/login?next=" + next;
      return null;
    }
    return payload;
  }

  /* 便捷封装：直接返回 data，失败时统一弹错误提示并返回 null。
     ⚠️ 局限：删除类接口成功时 data 为 null，本函数无法与失败区分。
     需要区分「成功但无数据」与「失败」的调用点，请改用 requestFull 并判断 code。 */
  async function request(url, options) {
    var payload = await requestFull(url, options);
    if (!payload) {
      if (!redirectingToLogin) {
        toast("网络异常，请稍后重试", "error");
      }
      redirectingToLogin = false;
      return null;
    }
    if (payload.code !== "OK") {
      toast(payload.message || "网络异常，请稍后重试", "error");
      return null;
    }
    return payload.data;
  }

  function confirmDialog(message) {
    return window.confirm(message);
  }

  /* 服务端 Markdown 渲染：成功返回过滤后的 HTML，失败返回 null（提示由 request 统一处理）。
     前端不得自行拼接 Markdown，预览内容只能来自本接口。 */
  async function preview(content) {
    var data = await request("/api/markdown/preview", {
      method: "POST",
      body: { content: content },
    });
    return data ? data.html : null;
  }

  window.api = {
    request: request,
    requestFull: requestFull,
    toast: toast,
    confirmDialog: confirmDialog,
    escapeHtml: escapeHtml,
    preview: preview,
  };
})();
