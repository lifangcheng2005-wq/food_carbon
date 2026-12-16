/**
 * 集中管理所有後端 RESTful API 呼叫與錯誤處理（含多用戶認證 API）
 */
window.EcoApi = (() => {
  async function requestJson(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.error || `伺服器回應錯誤 (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  return {
    // 認證與帳號管理
    authMe: () => requestJson("/api/auth/me"),
    authEnter: (payload) =>
      requestJson("/api/auth/enter", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    authLogout: () => requestJson("/api/auth/logout", { method: "POST" }),
    deleteAccount: () => requestJson("/api/auth/account", { method: "DELETE" }),

    // 食材、碳排與個人儀表板
    getFoods: () => requestJson("/api/foods"),
    getDailyTip: (index = null) =>
      requestJson(index !== null ? `/api/daily-tip?index=${encodeURIComponent(index)}` : "/api/daily-tip"),
    getState: () => requestJson("/api/state"),
    postRescue: () => requestJson("/api/rescue", { method: "POST" }),
    calculateMeal: (payload) =>
      requestJson("/api/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    deleteLog: (id) => requestJson(`/api/logs/${encodeURIComponent(id)}`, { method: "DELETE" }),
    clearAllLogs: () => requestJson("/api/logs", { method: "DELETE" }),

    // 地圖與即期品情報板
    getSpots: (type = "全部") =>
      requestJson(type && type !== "全部" ? `/api/spots?type=${encodeURIComponent(type)}` : "/api/spots"),
    getChatMessages: () => requestJson("/api/chat/messages"),
    postChatMessage: (payload) =>
      requestJson("/api/chat/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    deleteChatMessage: (id) =>
      requestJson(`/api/chat/messages/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    updateChatStatus: (id, action) =>
      requestJson(`/api/chat/messages/${encodeURIComponent(id)}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      }),

    // AI 顧問
    getAiStatus: () => requestJson("/api/ai/status"),
    askAi: (question) =>
      requestJson("/api/ai/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      }),
  };
})();
