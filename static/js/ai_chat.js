/**
 * 浮動 AI 低碳惜食顧問抽屜模組（呼應 ch7 Ollama & ch8 LangChain RAG）
 */
window.EcoAiChat = (() => {
  const { escapeHtml } = window.EcoUtils;

  function appendBubble(role, text, sources = []) {
    const container = document.getElementById("aiMessages");
    if (!container) return;

    const wrap = document.createElement("div");
    wrap.className = `ai-msg ${role === "user" ? "ai-msg-user" : "ai-msg-bot"}`;

    const bubble = document.createElement("div");
    bubble.className = "ai-bubble";
    bubble.textContent = text;
    wrap.appendChild(bubble);

    if (role === "bot" && Array.isArray(sources) && sources.length > 0) {
      const srcEl = document.createElement("div");
      srcEl.className = "ai-sources";
      srcEl.innerHTML = `📚 RAG 檢索來源：${escapeHtml(sources.join("、"))}`;
      wrap.appendChild(srcEl);
    }

    container.appendChild(wrap);
    container.scrollTop = container.scrollHeight;
    return wrap;
  }

  async function sendQuestion(question) {
    const cleanQ = (question || "").trim();
    if (!cleanQ) return;

    const inputEl = document.getElementById("aiInput");
    const sendBtn = document.getElementById("aiSendBtn");
    if (inputEl) inputEl.value = "";

    appendBubble("user", cleanQ);
    const loadingEl = appendBubble("bot", "正在檢索 SDGs 知識庫與您的飲食紀錄思考中...");
    if (sendBtn) sendBtn.disabled = true;

    try {
      const data = await window.EcoApi.askAi(cleanQ);
      if (loadingEl) loadingEl.remove();
      appendBubble("bot", data.reply || "暫時無法產生回覆，請稍後再試。", data.sources || []);
    } catch (err) {
      if (loadingEl) loadingEl.remove();
      appendBubble("bot", `發生錯誤：${err.message}`);
    } finally {
      if (sendBtn) sendBtn.disabled = false;
      inputEl?.focus();
    }
  }

  async function refreshStatus() {
    const labelEl = document.getElementById("aiEngineLabel");
    if (!labelEl) return;
    try {
      const status = await window.EcoApi.getAiStatus();
      labelEl.textContent = `引擎狀態：${status.label}`;
    } catch {
      labelEl.textContent = "引擎狀態：離線 RAG 知識庫模式";
    }
  }

  function init() {
    const fab = document.getElementById("aiFabBtn");
    const drawer = document.getElementById("aiDrawer");
    const closeBtn = document.getElementById("aiCloseBtn");
    const form = document.getElementById("aiForm");
    const inputEl = document.getElementById("aiInput");

    const toggleDrawer = (forceOpen = null) => {
      if (!drawer) return;
      const shouldOpen = forceOpen !== null ? forceOpen : !drawer.classList.contains("open");
      drawer.classList.toggle("open", shouldOpen);
      drawer.setAttribute("aria-hidden", String(!shouldOpen));
      if (shouldOpen) {
        refreshStatus();
        inputEl?.focus();
      }
    };

    fab?.addEventListener("click", () => toggleDrawer());
    closeBtn?.addEventListener("click", () => toggleDrawer(false));

    document.querySelectorAll(".ai-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const q = chip.dataset.q;
        if (q) sendQuestion(q);
      });
    });

    form?.addEventListener("submit", (e) => {
      e.preventDefault();
      sendQuestion(inputEl?.value || "");
    });

    refreshStatus();
  }

  function resetConversation() {
    const container = document.getElementById("aiMessages");
    if (!container) return;
    container.innerHTML = `
      <div class="ai-msg ai-msg-bot">
        <div class="ai-bubble">
          您好！您可以自由問我任何問題，例如：
          • 即時試算（如「200g 雞肉配 150g 地瓜碳排多少？」）
          • 食材比較、外食點餐（火鍋／牛肉麵／手搖飲／滷味）
          • 沙鹿各路超商查詢、同學最新回報的即期品庫存
          • 健身／素食／月底省錢菜單，或分析您今天的飲食紀錄！
        </div>
      </div>
    `;
  }

  return { init, resetConversation };
})();
