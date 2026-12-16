/**
 * 三餐食材碳排計算器與歷史紀錄表模組
 * - 食材克數預設為 0g
 * - 「清空勾選與克數」同步取消勾選並將所有克數歸零為 0g
 */
window.EcoCalculator = (() => {
  const {
    escapeHtml,
    getCurrentLocalDateTimeInput,
    formatDisplayDateTime,
    showToast,
    getCarbonLevel,
    exportMealLogsToCsv,
  } = window.EcoUtils;

  let foodsData = [];
  let activeCategory = "全部";
  let cachedMealLogs = [];
  let onStateChangedCallback = null;

  function applyFoodFilters() {
    const keyword = (document.getElementById("foodSearchInput")?.value || "").trim().toLowerCase();
    document.querySelectorAll(".food-row").forEach((row) => {
      const matchCat = activeCategory === "全部" || row.dataset.category === activeCategory;
      const matchSearch = !keyword || row.dataset.name.toLowerCase().includes(keyword);
      row.classList.toggle("hidden", !(matchCat && matchSearch));
    });
  }

  function updateLivePreview() {
    let previewTotal = 0;
    document.querySelectorAll(".food-check:checked").forEach((chk) => {
      const id = chk.dataset.id;
      const food = foodsData.find((f) => f.id === id);
      const gramsInput = document.querySelector(`.food-grams[data-id="${id}"]`);
      const grams = parseFloat(gramsInput ? gramsInput.value : "0") || 0;
      if (food && grams > 0) {
        previewTotal += (grams / 100.0) * Number(food.co2e_per_100g);
      }
    });

    const previewEl = document.getElementById("livePreviewCo2e");
    const levelEl = document.getElementById("livePreviewLevel");
    if (previewEl) previewEl.textContent = previewTotal.toFixed(3);
    if (levelEl) {
      const lv = getCarbonLevel(previewTotal);
      levelEl.textContent = lv.label;
      levelEl.className = `carbon-level ${lv.cls}`;
    }
  }

  function clearSelectionsAndGrams() {
    document.querySelectorAll(".food-check").forEach((chk) => {
      chk.checked = false;
    });
    document.querySelectorAll(".food-grams").forEach((input) => {
      input.value = "0";
    });
    updateLivePreview();
  }

  function renderFoods() {
    const listEl = document.getElementById("foodList");
    if (!listEl) return;
    listEl.innerHTML = "";

    foodsData.forEach((food) => {
      const row = document.createElement("div");
      row.className = "food-row";
      row.dataset.category = food.category;
      row.dataset.name = food.name;

      const isHigh = Number(food.co2e_per_100g) >= 1.0;
      const coeffColor = isHigh ? "#b42318" : "var(--muted)";

      row.innerHTML = `
        <label class="food-label">
          <input type="checkbox" class="food-check" data-id="${escapeHtml(food.id)}" />
          <span>
            <strong>${escapeHtml(food.name)}</strong>
            <small style="color:${coeffColor}; margin-left:4px;">${Number(food.co2e_per_100g).toFixed(2)} kg/100g</small>
          </span>
        </label>
        <input
          type="number"
          class="food-grams"
          data-id="${escapeHtml(food.id)}"
          min="0"
          max="5000"
          step="10"
          value="0"
          aria-label="${escapeHtml(food.name)}克數"
        />
        <span style="font-size:0.8rem; color:var(--muted);">g</span>
      `;

      const chk = row.querySelector(".food-check");
      const grams = row.querySelector(".food-grams");

      chk.addEventListener("change", () => {
        if (!chk.checked) {
          grams.value = "0";
        } else if ((parseFloat(grams.value) || 0) <= 0) {
          grams.focus();
          grams.select();
        }
        updateLivePreview();
      });

      grams.addEventListener("input", () => {
        const val = parseFloat(grams.value) || 0;
        chk.checked = val > 0;
        updateLivePreview();
      });

      grams.addEventListener("blur", () => {
        if (grams.value === "" || (parseFloat(grams.value) || 0) < 0) {
          grams.value = "0";
          chk.checked = false;
          updateLivePreview();
        }
      });

      listEl.appendChild(row);
    });
  }

  async function calculateAndSaveMeal() {
    const items = [];
    document.querySelectorAll(".food-check:checked").forEach((chk) => {
      const id = chk.dataset.id;
      const gramsInput = document.querySelector(`.food-grams[data-id="${id}"]`);
      const grams = parseFloat(gramsInput ? gramsInput.value : "0") || 0;
      if (grams > 0) {
        items.push({ id, grams });
      }
    });

    if (items.length === 0) {
      showToast("請至少勾選一項食材並輸入大於 0g 的克數", true);
      return;
    }

    const mealType = document.getElementById("mealType").value;
    const dtInput = document.getElementById("mealDateTime").value;
    const nowSec = String(new Date().getSeconds()).padStart(2, "0");
    const formattedDateTime = `${formatDisplayDateTime(dtInput)}:${nowSec}`;

    try {
      const result = await window.EcoApi.calculateMeal({
        items,
        mealType,
        datetime: formattedDateTime,
      });

      const co2 = Number(result.total_co2e || 0);
      const gain = Number(result.points_gain || 0);
      document.getElementById("totalCo2e").textContent = co2.toFixed(3);
      const km = (co2 / 0.21).toFixed(1);
      const equivEl = document.getElementById("calcEquivHint");
      if (equivEl) {
        equivEl.textContent = `約等同一般汽車行駛 ${km} 公里碳排放`;
      }

      const sugEl = document.getElementById("suggestionList");
      sugEl.innerHTML = "";
      const list = result.suggestions && result.suggestions.length > 0
        ? result.suggestions
        : ["本餐低碳搭配表現很棒，繼續保持！"];
      list.forEach((s) => {
        const li = document.createElement("li");
        li.textContent = s;
        sugEl.appendChild(li);
      });

      if (gain > 0) {
        showToast(`已儲存低碳「${mealType}」（${co2.toFixed(3)} kg CO₂e），獲得 +${gain} 樹苗成長值！`);
      } else {
        showToast(`已儲存「${mealType}」（${co2.toFixed(3)} kg CO₂e，屬中／高碳餐不加分）`);
      }
      document.getElementById("mealDateTime").value = getCurrentLocalDateTimeInput();
      if (onStateChangedCallback) await onStateChangedCallback();
    } catch (err) {
      showToast(`儲存失敗：${err.message}`, true);
    }
  }

  function resetFormSilent() {
    clearSelectionsAndGrams();
    const totalEl = document.getElementById("totalCo2e");
    const equivEl = document.getElementById("calcEquivHint");
    const sugEl = document.getElementById("suggestionList");
    if (totalEl) totalEl.textContent = "0.000";
    if (equivEl) equivEl.textContent = "輸入克數即可即時試算碳足跡";
    if (sugEl) sugEl.innerHTML = "<li>輸入克數並點擊「計算並儲存紀錄」查看個人化建議。</li>";
  }

  function resetFoods() {
    resetFormSilent();
    showToast("已清空勾選、克數（0g）與本次儲存碳排");
  }

  function renderMealLogs(mealLogs) {
    cachedMealLogs = Array.isArray(mealLogs) ? mealLogs : [];
    const tbody = document.getElementById("mealLogsBody");
    const totalEl = document.getElementById("historyTotalCo2e");
    const filterVal = document.getElementById("historyMealFilter")?.value || "全部";

    const filtered = filterVal === "全部"
      ? cachedMealLogs
      : cachedMealLogs.filter((l) => l.mealType === filterVal);

    const sumAll = filtered.reduce((acc, log) => acc + Number(log.total_co2e || 0), 0);
    if (totalEl) totalEl.textContent = sumAll.toFixed(3);

    if (!tbody) return;
    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" class="muted-text">目前尚無符合條件的三餐紀錄。</td></tr>`;
      return;
    }

    tbody.innerHTML = "";
    filtered.forEach((log) => {
      const itemsText = (log.details || []).map((d) => `${d.name} ${d.grams}g`).join("、");
      const lv = getCarbonLevel(Number(log.total_co2e || 0));

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(log.datetime)}</td>
        <td><span class="badge">${escapeHtml(log.mealType)}</span></td>
        <td>${escapeHtml(itemsText)}</td>
        <td>
          <strong>${Number(log.total_co2e).toFixed(3)}</strong>
          <span class="carbon-level ${lv.cls}" style="margin-left:6px;">${lv.label}</span>
        </td>
        <td><button type="button" class="btn-danger-sm">刪除</button></td>
      `;

      tr.querySelector("button").addEventListener("click", async () => {
        if (!window.confirm(`確定要刪除 ${log.datetime} 的「${log.mealType}」紀錄嗎？`)) return;
        try {
          const res = await window.EcoApi.deleteLog(log.id);
          const ded = Number(res.pointsDeducted || 0);
          showToast(ded > 0 ? `已刪除該筆低碳紀錄（收回 ${ded} 點成長值）` : "已刪除該筆紀錄");
          if (onStateChangedCallback) await onStateChangedCallback();
        } catch (err) {
          showToast(`刪除失敗：${err.message}`, true);
        }
      });

      tbody.appendChild(tr);
    });
  }

  async function init(onStateChanged) {
    onStateChangedCallback = onStateChanged;

    const dtEl = document.getElementById("mealDateTime");
    if (dtEl) dtEl.value = getCurrentLocalDateTimeInput();

    const data = await window.EcoApi.getFoods();
    foodsData = data.foods || [];
    renderFoods();
    updateLivePreview();

    document.querySelectorAll(".btn-cat").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCategory = btn.dataset.cat;
        document.querySelectorAll(".btn-cat").forEach((b) => {
          b.classList.toggle("active", b.dataset.cat === activeCategory);
        });
        applyFoodFilters();
      });
    });

    document.getElementById("foodSearchInput")?.addEventListener("input", applyFoodFilters);
    document.getElementById("btnCalc")?.addEventListener("click", calculateAndSaveMeal);
    document.getElementById("btnReset")?.addEventListener("click", resetFoods);
    document.getElementById("historyMealFilter")?.addEventListener("change", () => {
      renderMealLogs(cachedMealLogs);
    });
    document.getElementById("btnExportCsv")?.addEventListener("click", () => {
      exportMealLogsToCsv(cachedMealLogs);
    });
    document.getElementById("btnClearLogs")?.addEventListener("click", async () => {
      if (cachedMealLogs.length === 0) {
        showToast("目前沒有可清空的紀錄");
        return;
      }
      if (!window.confirm("確定要清空所有三餐歷史紀錄嗎？")) return;
      try {
        const res = await window.EcoApi.clearAllLogs();
        const ded = Number(res.pointsDeducted || 0);
        showToast(ded > 0 ? `已清空全部三餐紀錄（收回 ${ded} 點成長值）` : "已清空全部三餐紀錄");
        if (onStateChangedCallback) await onStateChangedCallback();
      } catch (err) {
        showToast(`清空失敗：${err.message}`, true);
      }
    });
  }

  return {
    init,
    renderMealLogs,
    resetFormSilent,
  };
})();
