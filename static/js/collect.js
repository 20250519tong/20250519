/* 收藏按钮：详情页、分享页与「我的收藏」tab 共用。
 *
 * 按当前 `aria-pressed` 决定调用 POST（收藏）还是 DELETE（取消收藏）；
 * 成功后同步 `aria-pressed`、`data-collected` 与按钮文字，图标填充由
 * `.btn--collect[aria-pressed="true"]` 的 CSS 负责切换为 `--color-accent`。
 * 写请求使用 `api.requestFull()`（返回完整响应体），成功判定以 `code === "OK"` 为准。
 */
(function () {
  "use strict";

  if (!window.api) { return; }

  var request = window.api.requestFull;
  if (!request) { return; }

  function applyState(button, collected) {
    button.setAttribute("aria-pressed", collected ? "true" : "false");
    button.setAttribute("data-collected", collected ? "true" : "false");
    var label = button.querySelector("[data-collect-label]");
    if (label) { label.textContent = collected ? "已收藏" : "收藏"; }
  }

  function emptyState() {
    var box = document.createElement("div");
    box.className = "empty-state";
    box.innerHTML = [
      "<h3>还没有收藏任何笔记</h3>",
      "<p>在笔记详情页或分享页点击心形按钮，就能在这里找到它们。</p>",
    ].join("");
    return box;
  }

  function removeCard(button) {
    var card = button.closest("[data-collection-card]");
    if (!card) { return; }
    var list = card.closest("[data-collection-list]");
    var item = card.closest("li") || card;
    var parent = item.parentNode;
    item.remove();
    if (list && !list.querySelector("[data-collection-card]") && parent) {
      parent.replaceChild(emptyState(), list);
    }
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-collect]");
    if (!button || button.disabled) { return; }
    event.preventDefault();

    var noteId = button.getAttribute("data-note-id");
    var collected = button.getAttribute("aria-pressed") === "true";
    var inCard = button.hasAttribute("data-collect-card");

    button.disabled = true;
    request("/api/notes/" + noteId + "/collect", {
      method: collected ? "DELETE" : "POST",
      body: {},
    }).then(function (payload) {
      button.disabled = false;
      if (!payload) {
        window.api.toast("网络异常，请稍后重试", "error");
        return;
      }
      if (payload.code !== "OK") {
        // 失败时保持原状态，仅提示
        window.api.toast(payload.message, "error");
        return;
      }

      var nowCollected = Boolean(payload.data && payload.data.collected);
      if (inCard && !nowCollected) {
        removeCard(button);
      } else {
        applyState(button, nowCollected);
      }
      window.api.toast(payload.message, "success");
    });
  });
})();
