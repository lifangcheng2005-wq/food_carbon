/**
 * 共用工具函式：XSS 防護跳脫、時間格式化、Toast 輕提示、CSV 匯出
 */
window.EcoUtils = (() => {
  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getCurrentLocalDateTimeInput() {
    const now = new Date();
    const offsetMs = now.getTimezoneOffset() * 60000;
    return new Date(now.getTime() - offsetMs).toISOString().slice(0, 16);
  }

  function formatDisplayDateTime(dtLocalStr) {
    if (!dtLocalStr) {
      return new Date().toLocaleString("zh-TW", { hour12: false });
    }
    return dtLocalStr.replace("T", " ");
  }

  function showToast(message, isError = false) {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    const el = document.createElement("div");
    el.className = `toast${isError ? " toast-error" : ""}`;
    el.textContent = message;
    container.appendChild(el);

    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, 3000);
  }

  function getCarbonLevel(co2e) {
    if (co2e <= 0) return { label: "尚未選取", cls: "level-low" };
    if (co2e <= 0.8) return { label: "低碳餐", cls: "level-low" };
    if (co2e <= 1.8) return { label: "中碳餐", cls: "level-mid" };
    return { label: "高碳警示", cls: "level-high" };
  }

  function exportMealLogsToCsv(mealLogs) {
    if (!Array.isArray(mealLogs) || mealLogs.length === 0) {
      showToast("目前沒有可匯出的三餐紀錄", true);
      return;
    }

    const header = ["紀錄時間", "餐別", "食材明細", "本餐碳排(kg CO2e)"];
    const rows = mealLogs.map((log) => {
      const items = (log.details || [])
        .map((d) => `${d.name} ${d.grams}g (${Number(d.co2e).toFixed(3)}kg)`)
        .join(" / ");
      return [
        log.datetime,
        log.mealType,
        items,
        Number(log.total_co2e || 0).toFixed(3),
      ]
        .map((cell) => `"${String(cell).replace(/"/g, '""')}"`)
        .join(",");
    });

    const csvContent = "\uFEFF" + [header.join(","), ...rows].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `food-carbon-logs-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast("已匯出三餐碳足跡 CSV 報表！");
  }

  return {
    escapeHtml,
    getCurrentLocalDateTimeInput,
    formatDisplayDateTime,
    showToast,
    getCarbonLevel,
    exportMealLogsToCsv,
  };
})();
