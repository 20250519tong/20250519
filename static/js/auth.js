/* 登录 / 注册表单：前端校验 + 调用统一接口 */
(function () {
  "use strict";

  var EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;
  var USERNAME_RE = /^[\w\u4e00-\u9fa5]{2,20}$/;

  function setFieldError(name, message) {
    var input = document.getElementById(name);
    var box = document.getElementById("err-" + name);
    if (box) { box.textContent = message || ""; }
    if (input) {
      input.classList.toggle("input--invalid", Boolean(message));
      if (message) { input.setAttribute("aria-invalid", "true"); }
      else { input.removeAttribute("aria-invalid"); }
    }
  }

  function setLoading(form, loading) {
    var btn = form.querySelector('button[type="submit"]');
    if (!btn) { return; }
    btn.disabled = Boolean(loading);
    btn.classList.toggle("is-loading", Boolean(loading));
    btn.setAttribute("aria-busy", loading ? "true" : "false");
  }

  function collect(form, names) {
    var out = {};
    names.forEach(function (name) {
      var el = form.elements[name];
      out[name] = el ? el.value : "";
    });
    return out;
  }

  function applyErrors(errs, fields) {
    var first = null;
    fields.forEach(function (name) {
      var message = errs[name] || "";
      setFieldError(name, message);
      if (message && !first) { first = name; }
    });
    if (first) {
      var el = document.getElementById(first);
      if (el) { el.focus(); }
    }
    return Boolean(first);
  }

  function validateRegister(data) {
    var errs = {};
    if (!EMAIL_RE.test(data.email.trim())) {
      errs.email = "请输入正确的邮箱地址";
    }
    if (!USERNAME_RE.test(data.username.trim())) {
      errs.username = "用户名需为 2-20 个中文、字母、数字或下划线";
    }
    if (data.password.length < 8 || data.password.length > 64) {
      errs.password = "密码长度需为 8-64 位";
    } else if (!/[A-Za-z]/.test(data.password) || !/\d/.test(data.password)) {
      errs.password = "密码需同时包含字母和数字";
    }
    if (data.password_confirm !== data.password) {
      errs.password_confirm = "两次输入的密码不一致";
    }
    return errs;
  }

  function validateLogin(data) {
    var errs = {};
    if (!data.email.trim()) { errs.email = "请输入邮箱"; }
    if (!data.password) { errs.password = "请输入密码"; }
    return errs;
  }

  /* fields: 需收集并做校验的字段；另外始终附带 next（若表单存在该隐藏域） */
  function bind(form, action, fields, validate) {
    if (!form) { return; }
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var send = collect(form, fields);
      var nextEl = form.elements["next"];
      if (nextEl) { send.next = nextEl.value; }

      if (applyErrors(validate(send), fields)) { return; }

      setLoading(form, true);
      window.api.request("/api/auth/" + action, { method: "POST", body: send }).then(function (res) {
        setLoading(form, false);
        if (res && res.redirect) { window.location.href = res.redirect; }
      });
    });
  }

  bind(document.getElementById("register-form"), "register",
    ["email", "username", "password", "password_confirm"], validateRegister);

  bind(document.getElementById("login-form"), "login",
    ["email", "password"], validateLogin);
})();
