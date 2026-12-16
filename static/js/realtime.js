/**
 * 超商即期品即時回報板（WebSocket + 多用戶嚴格刪除權限）
 * - 留言綁定目前登入帳號的 user_id（author_id = "user_<id>"）
 * - 即使兩位使用者暱稱相同，只要密碼不同（user_id 不同）也無法刪除對方的留言
 */
window.EcoRealtime = (() => {
  const { escapeHtml, showToast } = window.EcoUtils;

  let socket = null;
  let onRemoteStateUpdate = null;
  let allMessages = [];
  let currentUser = null;

  function setCurrentUser(user) {
    currentUser = user || null;
    const nickEl = document.getElementById("chatNickname");
    if (nickEl) {
      nickEl.value = currentUser ? currentUser.nickname : "尚未登入";
    }
    renderFilteredFeed();
  }

  function getStockBadgeClass(stockLevel, soldOut) {
    if (soldOut || stockLevel === "已售完") return "stock-badge stock-out";
    if (stockLevel === "大量") return "stock-badge stock-high";
    if (stockLevel === "快沒了") return "stock-badge stock-low";
    return "stock-badge stock-mid";
  }

  function buildNavUrlForSpot(spotName) {
    const spots = window.EcoMap?.getSpots ? window.EcoMap.getSpots() : [];
    const matched = spots.find((s) => s.name === spotName);
    if (matched && matched.google_maps_url) {
      return matched.google_maps_url;
    }
    return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(spotName + " 沙鹿")}`;
  }

  function renderMessageCard(entry) {
    const isSoldOut = Boolean(entry.sold_out || entry.stock_level === "已售完");
    const isFm = entry.spot_type === "友善食光";
    const myAuthorId = currentUser ? currentUser.authorId : null;
    const isOwner = Boolean(myAuthorId && entry.author_id === myAuthorId);
    const stockText = isSoldOut ? "已售完" : entry.stock_level || "少量";
    const navUrl = buildNavUrlForSpot(entry.spot_name || "");

    const div = document.createElement("div");
    div.className = `chat-item${isSoldOut ? " is-sold-out" : ""}`;
    div.dataset.msgId = entry.id;

    div.innerHTML = `
      <div class="chat-item-head">
        <div class="chat-tags">
          <span class="chat-spot-tag${isFm ? " type-fm" : ""}">${escapeHtml(entry.spot_name)}</span>
          <span class="badge">${escapeHtml(entry.item_category || "便當／主食")}</span>
          <span class="${getStockBadgeClass(entry.stock_level, isSoldOut)}">${escapeHtml(stockText)}</span>
        </div>
        <span class="chat-time">${escapeHtml(entry.created_at || "")}</span>
      </div>

      <div class="chat-body">${escapeHtml(entry.message || "")}</div>

      <div class="chat-footer">
        <span>回報者：<strong>${escapeHtml(entry.nickname || "使用者")}</strong>${isOwner ? "（我）" : ""}</span>
        <div class="chat-actions">
          ${
            !isSoldOut
              ? `<button type="button" class="chat-action-btn btn-confirm">👍 確認還有 (${Number(entry.confirm_count || 0)})</button>
                 <button type="button" class="chat-action-btn btn-soldout">標記售完</button>`
              : ""
          }
          <a class="chat-action-btn" href="${escapeHtml(navUrl)}" target="_blank" rel="noopener noreferrer">導航</a>
          ${isOwner ? `<button type="button" class="chat-action-btn btn-del-own">刪除</button>` : ""}
        </div>
      </div>
    `;

    div.querySelector(".btn-confirm")?.addEventListener("click", () => {
      triggerStatusUpdate(entry.id, "confirm");
    });

    div.querySelector(".btn-soldout")?.addEventListener("click", () => {
      if (!window.confirm(`確認將「${entry.spot_name}」這則情報標記為已售完嗎？`)) return;
      triggerStatusUpdate(entry.id, "sold_out");
    });

    div.querySelector(".btn-del-own")?.addEventListener("click", () => {
      if (!window.confirm("確定要刪除自己發佈的這則即期情報嗎？")) return;
      triggerDeleteOwnMessage(entry.id);
    });

    return div;
  }

  function renderFilteredFeed() {
    const feed = document.getElementById("chatFeed");
    if (!feed) return;

    const catFilter = document.getElementById("feedCategoryFilter")?.value || "全部";
    const availableOnly = Boolean(document.getElementById("feedAvailableOnly")?.checked);

    const visible = allMessages.filter((m) => {
      const matchCat = catFilter === "全部" || m.item_category === catFilter;
      const isOut = Boolean(m.sold_out || m.stock_level === "已售完");
      const matchAvail = !availableOnly || !isOut;
      return matchCat && matchAvail;
    });

    feed.innerHTML = "";
    if (visible.length === 0) {
      feed.innerHTML = `<p class="muted-text">目前尚無即期品情報，歡迎於右側發佈第一手現場消息！</p>`;
      return;
    }

    visible.forEach((m) => feed.appendChild(renderMessageCard(m)));
  }

  async function triggerStatusUpdate(msgId, action) {
    try {
      const res = await window.EcoApi.updateChatStatus(msgId, action);
      if (res.entry) applyMessageUpdate(res.entry);
      showToast(action === "confirm" ? "已確認現場還有庫存！" : "已更新為售完狀態");
    } catch (err) {
      showToast(`更新失敗：${err.message}`, true);
    }
  }

  async function triggerDeleteOwnMessage(msgId) {
    try {
      const res = await window.EcoApi.deleteChatMessage(msgId);
      applyMessageDelete(msgId);
      const ded = Number(res.pointsDeducted || 0);
      showToast(ded > 0 ? `已刪除您的情報（收回 ${ded} 點成長值）` : "已刪除您的情報");
      if (onRemoteStateUpdate) await onRemoteStateUpdate();
    } catch (err) {
      showToast(`刪除失敗：${err.message}`, true);
    }
  }

  function applyMessageUpdate(updated) {
    const idx = allMessages.findIndex((m) => m.id === updated.id);
    if (idx >= 0) {
      allMessages[idx] = updated;
      renderFilteredFeed();
    }
  }

  function applyMessageDelete(msgId) {
    allMessages = allMessages.filter((m) => m.id !== msgId);
    renderFilteredFeed();
  }

  async function loadMessages() {
    try {
      const data = await window.EcoApi.getChatMessages();
      allMessages = Array.isArray(data.messages) ? data.messages : [];
      renderFilteredFeed();
    } catch (err) {
      console.warn("讀取情報歷史失敗:", err);
    }
  }

  function init(stateSyncHandler) {
    onRemoteStateUpdate = stateSyncHandler;
    loadMessages();

    document.getElementById("feedCategoryFilter")?.addEventListener("change", renderFilteredFeed);
    document.getElementById("feedAvailableOnly")?.addEventListener("change", renderFilteredFeed);

    if (typeof window.io === "function") {
      socket = window.io();

      socket.on("online_count", (data) => {
        const el = document.getElementById("onlineCount");
        if (el && data?.count !== undefined) el.textContent = data.count;
      });

      socket.on("chat_history", (data) => {
        if (Array.isArray(data?.messages)) {
          allMessages = data.messages;
          renderFilteredFeed();
        }
      });

      socket.on("new_chat_message", (entry) => {
        if (!allMessages.some((m) => m.id === entry.id)) {
          allMessages.unshift(entry);
          renderFilteredFeed();
        }
      });

      socket.on("chat_message_updated", (updated) => {
        applyMessageUpdate(updated);
      });

      socket.on("chat_message_deleted", (payload) => {
        if (payload?.id) applyMessageDelete(payload.id);
      });

      socket.on("state_updated", (payload) => {
        // 僅同步屬於同一登入用戶的狀態更新，徹底隔離不同使用者
        if (currentUser && payload?.userId && Number(payload.userId) === Number(currentUser.id)) {
          if (onRemoteStateUpdate) onRemoteStateUpdate();
        }
      });
    }

    const form = document.getElementById("chatForm");
    form?.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!currentUser) {
        showToast("請先輸入暱稱與密碼登入後再發佈情報", true);
        return;
      }

      const spotSelect = document.getElementById("chatSpotSelect");
      const catSelect = document.getElementById("chatCategorySelect");
      const stockSelect = document.getElementById("chatStockSelect");
      const msgInput = document.getElementById("chatMessageInput");
      const submitBtn = form.querySelector('button[type="submit"]');

      const message = (msgInput?.value || "").trim();
      if (!message) {
        showToast("請輸入現場品項說明", true);
        return;
      }

      const [spotName, spotType] = (
        spotSelect?.value || "全家 沙鹿靜宜店（校內至善樓）|友善食光"
      ).split("|");

      const payload = {
        spot_name: spotName,
        spot_type: spotType || "友善食光",
        item_category: catSelect?.value || "便當／主食",
        stock_level: stockSelect?.value || "少量",
        message,
      };

      if (submitBtn) submitBtn.disabled = true;
      try {
        const res = await window.EcoApi.postChatMessage(payload);
        if (res.entry && !allMessages.some((m) => m.id === res.entry.id)) {
          allMessages.unshift(res.entry);
        }
        renderFilteredFeed();
        msgInput.value = "";
        if (onRemoteStateUpdate) await onRemoteStateUpdate();

        if (payload.stock_level === "已售完" && document.getElementById("feedAvailableOnly")?.checked) {
          showToast("已發佈情報（+10 成長值）！取消勾選「只看尚有庫存」可檢視售完紀錄");
        } else {
          showToast("已發佈即期品情報，獲得 +10 樹苗成長值！");
        }
      } catch (err) {
        showToast(`發佈失敗：${err.message}`, true);
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }

  return {
    init,
    setCurrentUser,
    loadMessages,
  };
})();
