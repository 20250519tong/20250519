/* 个人主页 · 个人信息 tab：改用户名、改密码、上传 / 移除头像 */
(function () {
  "use strict";

  var USERNAME_RE = /^[\w\u4e00-\u9fa5]{2,20}$/;
  var ALLOWED_EXT = ["jpg", "jpeg", "png", "webp"];
  var MAX_AVATAR_BYTES = 2 * 1024 * 1024;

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

  function setLoading(button, loading) {
    if (!button) { return; }
    button.disabled = Boolean(loading);
    button.classList.toggle("is-loading", Boolean(loading));
    button.setAttribute("aria-busy", loading ? "true" : "false");
  }

  // ---------- 修改用户名 ----------
  var usernameForm = document.getElementById("username-form");
  if (usernameForm) {
    usernameForm.addEventListener("submit", function (event) {
      event.preventDefault();
      var value = usernameForm.elements["username"].value.trim();
      if (!USERNAME_RE.test(value)) {
        setFieldError("username", "用户名需为 2-20 个中文、字母、数字或下划线");
        return;
      }
      setFieldError("username", "");
      var button = usernameForm.querySelector('button[type="submit"]');
      setLoading(button, true);
      window.api.request("/api/profile", { method: "PUT", body: { username: value } }).then(function (res) {
        setLoading(button, false);
        if (!res) { return; }
        var display = document.querySelector("[data-username-display]");
        if (display) { display.textContent = "@" + res.username; }
        window.api.toast("保存成功", "success");
      });
    });
  }

  // ---------- 修改密码 ----------
  var passwordForm = document.getElementById("password-form");
  if (passwordForm) {
    passwordForm.addEventListener("submit", function (event) {
      event.preventDefault();
      var password = passwordForm.elements["password"].value;
      var confirm = passwordForm.elements["password_confirm"].value;
      var errs = {};
      if (password.length < 8 || password.length > 64) {
        errs.password = "密码长度需为 8-64 位";
      } else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        errs.password = "密码需同时包含字母和数字";
      }
      if (confirm !== password) { errs.password_confirm = "两次输入的密码不一致"; }

      setFieldError("password", errs.password);
      setFieldError("password_confirm", errs.password_confirm);
      if (errs.password) { passwordForm.elements["password"].focus(); return; }
      if (errs.password_confirm) { passwordForm.elements["password_confirm"].focus(); return; }

      var button = passwordForm.querySelector('button[type="submit"]');
      setLoading(button, true);
      window.api.request("/api/profile", {
        method: "PUT",
        body: { password: password, password_confirm: confirm }
      }).then(function (res) {
        setLoading(button, false);
        if (!res) { return; }
        passwordForm.reset();
        window.api.toast("密码已更新", "success");
      });
    });
  }

  // ---------- 上传头像 ----------
  var avatarInput = document.getElementById("avatar");
  var uploadButton = document.getElementById("avatar-upload");
  if (avatarInput && uploadButton) {
    uploadButton.addEventListener("click", function () {
      var file = avatarInput.files && avatarInput.files[0];
      if (!file) {
        setFieldError("avatar", "请选择要上传的头像文件");
        return;
      }
      var ext = file.name.indexOf(".") >= 0 ? file.name.split(".").pop().toLowerCase() : "";
      if (ALLOWED_EXT.indexOf(ext) < 0) {
        setFieldError("avatar", "仅支持 JPG、PNG、WebP 格式的头像");
        return;
      }
      if (file.size > MAX_AVATAR_BYTES) {
        setFieldError("avatar", "头像文件不能超过 2MB");
        return;
      }
      setFieldError("avatar", "");

      var formData = new FormData();
      formData.append("avatar", file);
      setLoading(uploadButton, true);
      window.api.request("/api/profile/avatar", { method: "POST", form: formData }).then(function (res) {
        setLoading(uploadButton, false);
        if (res) { window.location.reload(); }
      });
    });
  }

  // ---------- 移除头像 ----------
  var removeButton = document.getElementById("avatar-remove");
  if (removeButton) {
    removeButton.addEventListener("click", function () {
      if (!window.api.confirmDialog("确定要移除当前头像吗？")) { return; }
      setLoading(removeButton, true);
      window.api.request("/api/profile/avatar", { method: "DELETE", body: {} }).then(function (res) {
        setLoading(removeButton, false);
        if (res) { window.location.reload(); }
      });
    });
  }
})();
