/* 导航交互：汉堡菜单、头像下拉、退出登录 */
(function () {
  "use strict";

  // ---------- 汉堡菜单开合 ----------
  var toggle = document.querySelector(".nav-toggle");
  var menu = document.getElementById("nav-menu");

  if (toggle && menu) {
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      menu.classList.toggle("is-open", !open);
      toggle.setAttribute("aria-label", open ? "打开菜单" : "关闭菜单");
    });

    // Esc 关闭汉堡菜单并把焦点归还给触发按钮（8.6 键盘可达）
    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") { return; }
      if (toggle.getAttribute("aria-expanded") !== "true") { return; }
      toggle.setAttribute("aria-expanded", "false");
      menu.classList.remove("is-open");
      toggle.setAttribute("aria-label", "打开菜单");
      toggle.focus();
    });
  }

  // ---------- 头像下拉 ----------
  var dropdown = document.querySelector("[data-dropdown]");
  if (dropdown) {
    var trigger = dropdown.querySelector("button");

    var closeDropdown = function () {
      dropdown.classList.remove("is-open");
      if (trigger) { trigger.setAttribute("aria-expanded", "false"); }
    };

    if (trigger) {
      trigger.addEventListener("click", function (event) {
        event.stopPropagation();
        var open = trigger.getAttribute("aria-expanded") === "true";
        trigger.setAttribute("aria-expanded", String(!open));
        dropdown.classList.toggle("is-open", !open);
      });

      document.addEventListener("click", function (event) {
        if (!dropdown.contains(event.target)) { closeDropdown(); }
      });

      document.addEventListener("keydown", function (event) {
        if (event.key !== "Escape") { return; }
        var wasOpen = trigger.getAttribute("aria-expanded") === "true";
        closeDropdown();
        if (wasOpen) { trigger.focus(); }
      });
    }
  }

  // ---------- 退出登录（接口在 Phase 2 实现） ----------
  document.addEventListener("click", function (event) {
    var target = event.target.closest && event.target.closest("[data-logout]");
    if (!target) { return; }
    event.preventDefault();
    if (!window.api) { return; }
    window.api.request("/api/auth/logout", { method: "POST", body: {} }).then(function () {
      window.location.href = "/login";
    });
  });
})();
