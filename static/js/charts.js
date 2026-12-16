/**
 * 圖表與永續森林視覺化模組：循環種樹進度（每 100 點種成一棵樹）、任務清單、雷達圖與 7 日趨勢圖
 */
window.EcoCharts = (() => {
  const { escapeHtml } = window.EcoUtils;
  const CATEGORIES = ["肉類", "主食", "蔬果", "乳製品", "豆蛋類"];
  let radarChart = null;
  let trendChart = null;

  function init() {
    const radarCanvas = document.getElementById("radarChart");
    if (radarCanvas && window.Chart) {
      radarChart = new Chart(radarCanvas.getContext("2d"), {
        type: "radar",
        data: {
          labels: CATEGORIES,
          datasets: [
            {
              label: "累積碳排放量 (kg CO₂e)",
              data: [0, 0, 0, 0, 0],
              fill: true,
              backgroundColor: "rgba(31, 111, 61, 0.2)",
              borderColor: "#1f6f3d",
              pointBackgroundColor: "#175730",
              pointRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            r: {
              beginAtZero: true,
              ticks: { backdropColor: "transparent" },
            },
          },
        },
      });
    }

    const trendCanvas = document.getElementById("trendChart");
    if (trendCanvas && window.Chart) {
      trendChart = new Chart(trendCanvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: [],
          datasets: [
            {
              type: "bar",
              label: "每日飲食碳排 (kg CO₂e)",
              data: [],
              backgroundColor: "rgba(47, 110, 58, 0.72)",
              borderColor: "#1f6f3d",
              borderWidth: 1,
              borderRadius: 6,
            },
            {
              type: "line",
              label: "SDG 13 每日建議上限",
              data: [],
              borderColor: "#d97706",
              borderDash: [6, 4],
              borderWidth: 2,
              pointRadius: 0,
              fill: false,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { beginAtZero: true, title: { display: true, text: "kg CO₂e" } },
          },
        },
      });
    }
  }

  function updateSproutAndKpi(stateData) {
    const pts = Math.max(0, Number(stateData.ecoPoints || 0));
    const rescueCount = Number(stateData.rescueCount || 0);
    const mealLogs = stateData.mealLogs || [];
    const analytics = stateData.analytics || {};
    const impact = analytics.sdgImpact || {};
    const forest = analytics.forest || {
      totalPoints: pts,
      pointsPerTree: 100,
      treesGrown: Math.floor(pts / 100),
      currentTreePoints: pts % 100,
      remainingForNext: 100 - (pts % 100),
      stage: "剛播下種子",
      rankTitle: "惜食新手",
      tasks: [],
    };

    const curTreePts = Number(forest.currentTreePoints || 0);
    let foliageHtml = `<circle cx="70" cy="112" r="8" fill="#8d6e63" />`;

    if (curTreePts >= 75) {
      foliageHtml = `
        <circle cx="70" cy="56" r="28" fill="#43a047" />
        <circle cx="50" cy="66" r="20" fill="#66bb6a" />
        <circle cx="90" cy="66" r="20" fill="#2e7d32" />
        <circle cx="62" cy="48" r="5" fill="#fbc02d" />
        <circle cx="80" cy="58" r="5" fill="#fbc02d" />
      `;
    } else if (curTreePts >= 40) {
      foliageHtml = `
        <ellipse cx="54" cy="72" rx="18" ry="10" transform="rotate(-25 54 72)" fill="#66bb6a" />
        <ellipse cx="86" cy="72" rx="18" ry="10" transform="rotate(25 86 72)" fill="#43a047" />
        <circle cx="70" cy="58" r="14" fill="#81c784" />
      `;
    } else if (curTreePts >= 15) {
      foliageHtml = `
        <ellipse cx="58" cy="84" rx="14" ry="8" transform="rotate(-20 58 84)" fill="#81c784" />
        <ellipse cx="82" cy="84" rx="14" ry="8" transform="rotate(20 82 84)" fill="#66bb6a" />
      `;
    }

    const setText = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    // 循環種樹森林面板
    const bar = document.getElementById("progressBar");
    if (bar) bar.style.width = `${Math.min(100, curTreePts)}%`;
    setText("ecoPoints", forest.totalPoints);
    setText("currentTreePoints", curTreePts);
    setText("remainingForNext", forest.remainingForNext);
    setText("forestTreesCount", forest.treesGrown);
    setText("stageLabel", forest.stage);
    setText("forestRankBadge", forest.rankTitle);

    const foliageEl = document.getElementById("foliage");
    if (foliageEl) foliageEl.innerHTML = foliageHtml;

    const tasksWrap = document.getElementById("forestTasks");
    if (tasksWrap && Array.isArray(forest.tasks)) {
      tasksWrap.innerHTML = forest.tasks
        .map(
          (t) => `
          <div class="forest-task-item${t.done ? " is-done" : ""}">
            <span>${t.done ? "✓ " : "○ "}${escapeHtml(t.label)}</span>
            <span class="task-reward">${escapeHtml(t.reward)}</span>
          </div>
        `
        )
        .join("");
    }

    // 4 張 KPI 摘要卡片
    const todayCo2 = Number(analytics.todayCo2e || 0);
    const budget = Number(analytics.dailyBudget || window.APP_CONFIG?.dailyBudget || 3.0);
    const budgetPct = Number(analytics.budgetPercent || 0);

    setText("kpiTodayCo2e", todayCo2.toFixed(3));
    setText("kpiTreesGrown", forest.treesGrown);
    setText("kpiRankTitle", forest.rankTitle);
    setText("kpiEcoPoints", forest.totalPoints);
    setText("kpiRescueCount", rescueCount);
    setText("kpiLogCount", mealLogs.length);
    setText("kpiCarKmSaved", Number(impact.sdg13CarKmSaved || 0).toFixed(1));
    setText("kpiTreeDays", Number(impact.sdg13TreeDays || 0).toFixed(1));

    const budgetBar = document.getElementById("kpiBudgetBar");
    if (budgetBar) {
      budgetBar.style.width = `${Math.min(100, budgetPct)}%`;
      budgetBar.classList.toggle("over-budget", todayCo2 > budget);
    }

    const hintEl = document.getElementById("kpiBudgetHint");
    const historyTotal = Number(analytics.historyTotalCo2e || 0);
    if (hintEl) {
      if (todayCo2 > budget) {
        hintEl.textContent = `超標 ${(todayCo2 - budget).toFixed(2)} kg · 歷史總計 ${historyTotal.toFixed(2)} kg`;
      } else {
        hintEl.textContent = `尚餘 ${(budget - todayCo2).toFixed(2)} kg · 歷史總計 ${historyTotal.toFixed(2)} kg`;
      }
    }

    const balanceScore = Number(impact.sdg3BalanceScore || 0);
    setText("sdg3BalanceChip", `均衡度 ${balanceScore}/100`);

    if (radarChart && analytics.categoryTotals) {
      radarChart.data.datasets[0].data = CATEGORIES.map(
        (cat) => Number(analytics.categoryTotals[cat] || 0)
      );
      radarChart.update();
    }

    if (trendChart && analytics.trend) {
      const labels = analytics.trend.labels || [];
      const values = analytics.trend.values || [];
      trendChart.data.labels = labels;
      trendChart.data.datasets[0].data = values;
      trendChart.data.datasets[1].data = labels.map(() => budget);
      trendChart.update();
    }
  }

  function resizeAll() {
    if (radarChart) radarChart.resize();
    if (trendChart) trendChart.resize();
  }

  return {
    init,
    updateSproutAndKpi,
    resizeAll,
  };
})();
