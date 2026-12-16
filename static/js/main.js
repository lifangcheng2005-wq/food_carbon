/**
 * 應用程式主入口：多用戶強制登入小視窗、切換用戶／永久刪除帳號、每日限一次打卡、自動輪換建議
 */
window.EcoApp = (() => {
  const { showToast } = window.EcoUtils;
  const TIP_INDEX_KEY = "eco_last_tip_index";
  let lastKnownDate = new Date().toLocaleDateString("en-CA");
  let currentUser = null;

  function updateClockAndDateRollover() {
    const now = new Date();
    const el = document.getElementById("heroCurrentTime");
    if (el) {
      el.textContent = now.toLocaleString("zh-TW", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
    }

    const todayStr = now.toLocaleDateString("en-CA");
    if (todayStr !== lastKnownDate) {
      lastKnownDate = todayStr;
      if (currentUser) syncStateFromDB();
    }
  }

  function updateRescueButtonState(rescuedToday) {
    const btn = document.getElementById("btnRescue");
    if (!btn) return;
    if (!currentUser) {
      btn.disabled = true;
      btn.classList.remove("is-checked");
      btn.textContent = "今日惜食打卡 +25";
      return;
    }
    if (rescuedToday) {
      btn.disabled = true;
      btn.classList.add("is-checked");
      btn.textContent = "今日已打卡 · 明日重置";
      btn.title = "您今天已完成惜食打卡，明天 00:00 後將自動恢復可按狀態";
    } else {
      btn.disabled = false;
      btn.classList.remove("is-checked");
      btn.textContent = "今日惜食打卡 +25";
      btn.title = "完成今日惜食打卡，獲得 +25 減碳值（每日限一次）";
    }
  }

  function showAuthModal(clearInputs = true) {
    const overlay = document.getElementById("authModalOverlay");
    const errEl = document.getElementById("authErrorMsg");
    const nickEl = document.getElementById("authNickname");
    const pwdEl = document.getElementById("authPassword");
    if (errEl) {
      errEl.style.display = "none";
      errEl.textContent = "";
    }
    if (clearInputs) {
      if (nickEl) nickEl.value = "";
      if (pwdEl) {
        pwdEl.value = "";
        pwdEl.type = "password";
      }
      const toggleBtn = document.getElementById("toggleAuthPassword");
      if (toggleBtn) {
        toggleBtn.textContent = "顯示";
        toggleBtn.setAttribute("aria-label", "顯示密碼");
        toggleBtn.setAttribute("aria-pressed", "false");
      }
    }
    if (overlay) overlay.classList.remove("hidden");
    setTimeout(() => nickEl?.focus(), 60);
  }

  function hideAuthModal() {
    const overlay = document.getElementById("authModalOverlay");
    if (overlay) overlay.classList.add("hidden");
  }

  function applyLoggedInUserUI(user) {
    currentUser = user;
    const menuWrap = document.getElementById("userMenuWrap");
    const navNick = document.getElementById("navUserNickname");
    const navAvatar = document.getElementById("navUserAvatar");
    const dropNick = document.getElementById("dropdownUserNickname");

    if (user) {
      if (menuWrap) menuWrap.style.display = "block";
      if (navNick) navNick.textContent = user.nickname;
      if (dropNick) dropNick.textContent = user.nickname;
      if (navAvatar) navAvatar.textContent = (user.nickname || "U").slice(0, 1).toUpperCase();
      updateRescueButtonState(Boolean(user.rescuedToday));
      hideAuthModal();
    } else {
      window.EcoApi.setAuthToken(null, false);
      if (menuWrap) menuWrap.style.display = "none";
      updateRescueButtonState(false);
      // 切換或登出時清空畫面上的舊資料，確保絕不殘留前一位用戶紀錄
      window.EcoCalculator.resetFormSilent?.();
      window.EcoCalculator.renderMealLogs([]);
      window.EcoCharts.updateSproutAndKpi({ ecoPoints: 0, rescueCount: 0, mealLogs: [], analytics: {} });
      window.EcoAiChat.resetConversation?.();
      showAuthModal(true);
    }

    window.EcoRealtime.setCurrentUser(user);
  }

  function switchTab(targetId) {
    const navBtns = document.querySelectorAll(".nav-link[data-tab]");
    const panels = document.querySelectorAll(".tab-panel");

    navBtns.forEach((btn) => {
      const isActive = btn.dataset.tab === targetId;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    });

    panels.forEach((panel) => {
      panel.classList.toggle("active", panel.id === targetId);
    });

    if (targetId === "panel-sdg") {
      setTimeout(() => window.EcoCharts.resizeAll(), 60);
    }
  }

  function initTopNav() {
    document.querySelectorAll(".nav-link[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    document.getElementById("brandHomeLink")?.addEventListener("click", (e) => {
      e.preventDefault();
      switchTab("panel-map");
    });

    // 使用者下拉選單開關
    const menuBtn = document.getElementById("userMenuBtn");
    const dropdown = document.getElementById("userDropdown");
    menuBtn?.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = dropdown?.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(Boolean(open)));
    });

    document.addEventListener("click", () => {
      dropdown?.classList.remove("open");
      menuBtn?.setAttribute("aria-expanded", "false");
    });

    // 切換用戶 / 登出
    document.getElementById("btnSwitchUser")?.addEventListener("click", async () => {
      dropdown?.classList.remove("open");
      try {
        await window.EcoApi.authLogout();
      } catch {
        // 忽略
      }
      applyLoggedInUserUI(null);
      showToast("已登出，請輸入暱稱與密碼切換使用者");
    });

    // 永久刪除此用戶帳號（清除暱稱、密碼、三餐紀錄與個人情報）
    document.getElementById("btnDeleteAccount")?.addEventListener("click", async () => {
      dropdown?.classList.remove("open");
      if (!currentUser) return;
      const confirmed = window.confirm(
        `確定要永久刪除「${currentUser.nickname}」用戶嗎？\n\n刪除後將一併清除您的暱稱、密碼、所有三餐碳排紀錄、小樹苗進度與發佈過的情報，且無法復原！`
      );
      if (!confirmed) return;

      try {
        await window.EcoApi.deleteAccount();
        const oldName = currentUser.nickname;
        applyLoggedInUserUI(null);
        await window.EcoRealtime.loadMessages();
        showToast(`已徹底刪除「${oldName}」帳號與所有相關紀錄`);
      } catch (err) {
        showToast(`刪除帳號失敗：${err.message}`, true);
      }
    });
  }

  function initAuthForm() {
    const form = document.getElementById("authForm");
    const errEl = document.getElementById("authErrorMsg");
    const submitBtn = document.getElementById("authSubmitBtn");
    const pwdInput = document.getElementById("authPassword");
    const toggleBtn = document.getElementById("toggleAuthPassword");

    toggleBtn?.addEventListener("click", () => {
      if (!pwdInput) return;
      const isHidden = pwdInput.type === "password";
      pwdInput.type = isHidden ? "text" : "password";
      toggleBtn.textContent = isHidden ? "隱藏" : "顯示";
      toggleBtn.setAttribute("aria-label", isHidden ? "隱藏密碼" : "顯示密碼");
      toggleBtn.setAttribute("aria-pressed", String(isHidden));
      pwdInput.focus();
    });

    form?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const nickname = (document.getElementById("authNickname")?.value || "").trim();
      const password = (document.getElementById("authPassword")?.value || "").trim();
      const remember = Boolean(document.getElementById("authRemember")?.checked);

      if (errEl) {
        errEl.style.display = "none";
        errEl.textContent = "";
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "驗證中...";
      }

      try {
        const res = await window.EcoApi.authEnter({ nickname, password, remember });
        window.EcoApi.setAuthToken(res.token, remember);
        applyLoggedInUserUI(res.user);
        await syncStateFromDB();
        if (res.isNew) {
          showToast(`歡迎加入，${res.user.nickname}！已建立您的全新專屬空間`);
        } else {
          showToast(`歡迎回來，${res.user.nickname}！已載入您的歷史紀錄`);
        }
      } catch (err) {
        if (errEl) {
          errEl.textContent = err.message;
          errEl.style.display = "block";
        }
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "進入使用";
        }
      }
    });
  }

  async function loadDailyTip() {
    let nextIndex = null;
    try {
      const saved = localStorage.getItem(TIP_INDEX_KEY);
      if (saved !== null && /^\d+$/.test(saved)) {
        nextIndex = parseInt(saved, 10) + 1;
      } else {
        nextIndex = Math.floor(Math.random() * 5);
      }
    } catch {
      nextIndex = Math.floor(Math.random() * 5);
    }

    try {
      const data = await window.EcoApi.getDailyTip(nextIndex);
      try {
        localStorage.setItem(TIP_INDEX_KEY, String(data.index));
      } catch {
        // 忽略無痕模式
      }
      if (data.tip) {
        const titleEl = document.getElementById("dailyTipTitle");
        const detailEl = document.getElementById("dailyTipDetail");
        const actionEl = document.getElementById("dailyTipAction");
        const sdgEl = document.getElementById("dailyTipSdg");
        if (titleEl) titleEl.textContent = data.tip.title;
        if (detailEl) detailEl.textContent = data.tip.detail;
        if (actionEl) actionEl.textContent = data.tip.action;
        if (sdgEl && data.tip.sdg) sdgEl.textContent = data.tip.sdg;
      }
    } catch (err) {
      console.warn("每日建議讀取失敗:", err);
    }
  }

  async function syncStateFromDB() {
    if (!currentUser) return;
    try {
      const data = await window.EcoApi.getState();
      updateRescueButtonState(Boolean(data.rescuedToday));
      window.EcoCharts.updateSproutAndKpi(data);
      window.EcoCalculator.renderMealLogs(data.mealLogs || []);
    } catch (err) {
      if (err.status === 401) {
        applyLoggedInUserUI(null);
      } else {
        console.warn("無法讀取個人狀態:", err);
      }
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    updateClockAndDateRollover();
    setInterval(updateClockAndDateRollover, 30000);

    initTopNav();
    initAuthForm();
    window.EcoCharts.init();
    window.EcoAiChat.init();
    window.EcoRealtime.init(syncStateFromDB);

    document.getElementById("btnRescue")?.addEventListener("click", async () => {
      const btn = document.getElementById("btnRescue");
      if (!btn || btn.disabled || !currentUser) return;
      btn.disabled = true;

      try {
        await window.EcoApi.postRescue();
        updateRescueButtonState(true);
        showToast("惜食打卡完成！減碳值 +25，明天 00:00 後恢復可打卡");
        await syncStateFromDB();
      } catch (err) {
        await syncStateFromDB();
        showToast(err.message, true);
      }
    });

    await Promise.all([
      loadDailyTip(),
      window.EcoMap.init(),
      window.EcoCalculator.init(syncStateFromDB),
    ]);

    // 每個分頁獨立驗證 sessionStorage token（有勾選「重新整理保持登入」才會自動恢復該分頁身份）
    const savedTabToken = window.EcoApi.restoreTabToken();
    if (savedTabToken) {
      try {
        const me = await window.EcoApi.authMe();
        if (me.authenticated && me.user) {
          applyLoggedInUserUI(me.user);
          await syncStateFromDB();
          return;
        }
      } catch {
        // token 失效則回到登入視窗
      }
      window.EcoApi.setAuthToken(null, false);
    }
    applyLoggedInUserUI(null);
  });

  return {
    switchTab,
    syncStateFromDB,
  };
})();
