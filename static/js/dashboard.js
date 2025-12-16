// static/js/dashboard.js

// --------------- UTILITIES ---------------

function num(x) {
  const n = parseFloat(x);
  return isNaN(n) ? 0 : n;
}

// Global plan reference so charts and retirement button can use it
let currentPlan = null;
let scenarioSnapshotChart = null;


// --------------- MOCK PLAN (FRONT-END SUMMARY) ---------------

function generateMockPlan(data) {
  const { personal, income, expenses, assets, loans, insurance, goals } = data;

  const totalExpenses =
    num(expenses.exp_housing) +
    num(expenses.exp_food) +
    num(expenses.exp_health) +
    num(expenses.exp_education) +
    num(expenses.exp_transport) +
    num(expenses.exp_other);

  const totalIncome =
    num(income.income_primary) +
    num(income.income_secondary);

  const surplus = totalIncome - totalExpenses;

  const totalAssets =
    num(assets.bank_savings) +
    num(assets.fixed_deposits) +
    num(assets.equity_value) +
    num(assets.debt_funds_value);

  const totalDebt =
    num(loans.loan_home) +
    num(loans.loan_other);

  const emiTotal =
    num(loans.housing_emi) +
    num(loans.other_emis);

  const burdenRatio = emiTotal / Math.max(totalIncome || 1, 1);
  const runwayMonths = totalAssets / Math.max(totalExpenses || 1, 1);

  let suggestedRetirementAge = num(personal.target_retirement_age) || 60;
  if (surplus > 0.4 * totalIncome) suggestedRetirementAge -= 2;
  if (surplus < 0.1 * totalIncome) suggestedRetirementAge += 3;

  const age = num(personal.age) || 30;
  let equityWeight = Math.max(0.2, Math.min(0.8, (100 - age) / 100));

  if (personal.risk_tolerance === "conservative") equityWeight -= 0.1;
  if (personal.risk_tolerance === "aggressive") equityWeight += 0.1;
  equityWeight = Math.max(0.1, Math.min(0.85, equityWeight));

  const goldWeight = 0.1;
  const debtWeight = 1 - equityWeight - goldWeight;
  const cashWeight = Math.max(0, 1 - equityWeight - debtWeight - goldWeight);

  const recommendedLifeCover = totalIncome * 12 * 15;
  const lifeGap = recommendedLifeCover - num(insurance.life_cover);

  const recommendedHealthCover =
    500000 + 100000 * Math.max(num(personal.dependents) || 0, 0);
  const healthGap = recommendedHealthCover - num(insurance.health_cover);

  return {
    summary: {
      surplus,
      totalAssets,
      totalDebt,
      suggestedRetirementAge,
      currentAge: age,
      totalIncome,
      totalExpenses,
      emiTotal,
    },
    allocation: {
      equity: equityWeight,
      debt: debtWeight,
      gold: goldWeight,
      cash: cashWeight,
    },
    risk: {
      burdenRatio,
      runwayMonths,
      hasHighBurden: burdenRatio > 0.5,
      hasShortRunway: runwayMonths < 3,
    },
    protection: {
      recommendedLifeCover,
      lifeGap,
      recommendedHealthCover,
      healthGap,
    },
  };
}

// --------------- RENDER: SNAPSHOT CARDS ---------------

function renderPlan(plan) {
  const fmtINR = (x) =>
    "₹" + Math.round(x).toLocaleString("en-IN");

  const income = plan.summary.totalIncome;
  const expenses = plan.summary.totalExpenses;
  const surplus = plan.summary.surplus;
  const surplusRate = income > 0 ? (surplus / income) * 100 : 0;

  const assets = plan.summary.totalAssets;
  const debt = plan.summary.totalDebt;

  // ---------- SUMMARY CARD ----------
  document.getElementById("summary-list").innerHTML = `
    <li>Monthly Income: <strong>${fmtINR(income)}</strong></li>
    <li>Monthly Expenses: <strong>${fmtINR(expenses)}</strong></li>
    <li>Monthly Surplus: <strong>${fmtINR(surplus)}</strong></li>
    <li>Surplus Rate: <strong>${surplusRate.toFixed(1)}%</strong></li>
    <li>Total Assets: <strong>${fmtINR(assets)}</strong></li>
    <li>Total Debt: <strong>${fmtINR(debt)}</strong></li>
    <li>Retirement Age (est): <strong>${plan.summary.suggestedRetirementAge}</strong></li>
  `;

  // ---------- ASSET ALLOCATION CARD ----------
  const eqPct = plan.allocation.equity * 100;
  const debtPct = plan.allocation.debt * 100;
  const goldPct = plan.allocation.gold * 100;
  const cashPct = plan.allocation.cash * 100;

  const eqAmt = assets * plan.allocation.equity;
  const debtAmt = assets * plan.allocation.debt;
  const goldAmt = assets * plan.allocation.gold;
  const cashAmt = assets * plan.allocation.cash;

  document.getElementById("allocation-list").innerHTML = `
    <li>Equity: <strong>${eqPct.toFixed(0)}%</strong> (${fmtINR(eqAmt)})</li>
    <li>Debt: <strong>${debtPct.toFixed(0)}%</strong> (${fmtINR(debtAmt)})</li>
    <li>Gold: <strong>${goldPct.toFixed(0)}%</strong> (${fmtINR(goldAmt)})</li>
    <li>Cash: <strong>${cashPct.toFixed(0)}%</strong> (${fmtINR(cashAmt)})</li>
  `;

  // ---------- RISK & LIQUIDITY CARD ----------
  const emiPct = plan.risk.burdenRatio * 100;
  const runway = plan.risk.runwayMonths;

  document.getElementById("risk-list").innerHTML = `
    <li>
      EMI / Income: <strong>${emiPct.toFixed(1)}%</strong>
      <div class="risk-bar">
        <div class="risk-bar-fill" style="width: ${Math.min(emiPct, 100)}%;"></div>
      </div>
      <small>Ideal: keep EMIs within 30–40% of income.</small>
    </li>
    <li>
      Liquidity Runway: <strong>${runway.toFixed(1)} months</strong>
      <div class="risk-bar">
        <div class="risk-bar-fill" style="width: ${Math.min(
          (runway / 12) * 100,
          100
        )}%;"></div>
      </div>
      <small>Target: 6–12 months of monthly expenses in liquid form.</small>
    </li>
  `;

  // ---------- RECOMMENDATIONS CARD ----------
  const recos = [];

  if (surplus <= 0) {
    recos.push("Your monthly budget is in deficit. First stabilise cash flow (reduce spends / increase income).");
  } else if (surplusRate < 5) {
    recos.push("Surplus is very thin. Try to free up at least 10% of income as surplus.");
  } else if (surplusRate < 20) {
    recos.push("Good starting surplus. Systematic investing can meaningfully build wealth over time.");
  } else {
    recos.push("Strong surplus. You can be more aggressive towards long-term goals after securing safety nets.");
  }

  if (plan.risk.hasHighBurden) {
    recos.push("Your EMI burden looks high. Aim to keep EMIs under ~40% of income over time.");
  }

  if (plan.risk.hasShortRunway) {
    recos.push("Emergency fund is low. Prioritise building 6–12 months of expenses in bank / liquid funds.");
  }

  if (plan.protection.lifeGap > 0) {
    recos.push("Life cover appears insufficient versus income. Consider term insurance for your earning member(s).");
  }

  if (plan.protection.healthGap > 0) {
    recos.push("Health cover looks low for your family size. Explore higher cover or super top-up plans.");
  }

  recos.push("Invest surplus using the suggested monthly plan and review this dashboard annually or after major life events.");

  document.getElementById("recommendations-list").innerHTML =
    recos.map((r) => `<li>${r}</li>`).join("");
}

// --------------- RENDER: INVESTMENT PLAN ---------------

function renderInvestmentPlan(plan) {
  const list = document.getElementById("investment-plan-list");
  if (!list) return;

  const ip = plan.investment_plan || {};
  const investable =
    ip.monthly_investable != null
      ? ip.monthly_investable
      : Math.max(0, plan.summary.surplus);

  const eq = ip.sip_equity != null ? ip.sip_equity : investable * plan.allocation.equity;
  const debt =
    ip.sip_debt != null ? ip.sip_debt : investable * plan.allocation.debt;
  const gold =
    ip.sip_gold != null ? ip.sip_gold : investable * plan.allocation.gold;
  const cash =
    ip.sip_cash != null ? ip.sip_cash : investable * plan.allocation.cash;

  list.innerHTML = `
    <li>Monthly investable surplus (60% of surplus): <strong>₹${investable.toFixed(
      0
    )}</strong></li>
    <li>Suggested SIP in Equity funds: <strong>₹${eq.toFixed(
      0
    )}</strong> (diversified large/mid-cap)</li>
    <li>Suggested SIP in Debt funds / RD: <strong>₹${debt.toFixed(
      0
    )}</strong></li>
    <li>Suggested SIP in Gold (SGB / ETF): <strong>₹${gold.toFixed(
      0
    )}</strong></li>
    <li>Keep in bank / liquid fund: <strong>₹${cash.toFixed(
      0
    )}</strong> for short-term needs.</li>
  `;
}

// --------------- RENDER: PROTECTION METERS ---------------

function renderProtectionMeters(plan) {
  const lifeFill = document.getElementById("life-meter-fill");
  const lifeText = document.getElementById("life-meter-text");
  const healthFill = document.getElementById("health-meter-fill");
  const healthText = document.getElementById("health-meter-text");

  if (!lifeFill || !lifeText || !healthFill || !healthText) return;

  const lifeRecommended = plan.protection.recommendedLifeCover || 0;
  const lifeGap = Math.max(0, plan.protection.lifeGap || 0);
  const lifeAdequacy =
    lifeRecommended > 0 ? Math.max(0, 1 - lifeGap / lifeRecommended) : 0;

  const healthRecommended = plan.protection.recommendedHealthCover || 0;
  const healthGap = Math.max(0, plan.protection.healthGap || 0);
  const healthAdequacy =
    healthRecommended > 0 ? Math.max(0, 1 - healthGap / healthRecommended) : 0;

  const lifePct = Math.round(Math.min(lifeAdequacy * 100, 120));
  const healthPct = Math.round(Math.min(healthAdequacy * 100, 120));

  lifeFill.style.width = lifePct + "%";
  healthFill.style.width = healthPct + "%";

  if (lifeRecommended === 0) {
    lifeText.textContent = "No recommendation available";
  } else {
    lifeText.textContent = `${Math.min(lifePct, 100)}% of recommended cover`;
  }

  if (healthRecommended === 0) {
    healthText.textContent = "No recommendation available";
  } else {
    healthText.textContent = `${Math.min(healthPct, 100)}% of recommended cover`;
  }
}

// --------------- RENDER: EXTRA CHARTS (ALLOCATION + CASHFLOW) ---------------

let allocationChart = null;
let cashflowChart = null;

function renderAllocationChart(plan) {
  const canvas = document.getElementById("allocationChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  const labels = ["Equity", "Debt", "Gold", "Cash"];
  const data = [
    plan.allocation.equity * 100,
    plan.allocation.debt * 100,
    plan.allocation.gold * 100,
    plan.allocation.cash * 100,
  ];

  if (allocationChart) allocationChart.destroy();

  allocationChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [
        {
          data,
          borderWidth: 1,
        },
      ],
    },
    options: {
      plugins: {
        legend: { position: "bottom" },
        tooltip: {
          callbacks: {
            label: (context) =>
              `${context.label}: ${context.parsed.toFixed(1)}%`,
          },
        },
      },
    },
  });
}

function renderCashflowChart(plan) {
  const canvas = document.getElementById("cashflowChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  const income = plan.summary.totalIncome;
  const expenses = plan.summary.totalExpenses;
  const emis = plan.summary.emiTotal;
  const surplus = plan.summary.surplus;

  const labels = ["Income", "Expenses", "EMIs", "Surplus"];
  const data = [income, expenses, emis, surplus];

  if (cashflowChart) cashflowChart.destroy();

  cashflowChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "₹ per month",
          data,
          borderWidth: 1,
        },
      ],
    },
    options: {
      indexAxis: "y",
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) => `₹${context.parsed.x.toFixed(0)}`,
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
        },
      },
    },
  });
}

// --------------- BACKEND PIPELINE + DASHBOARD DATA ---------------

let scenarioChart = null;
let scenarioDataGlobal = null;
let currentMetric = "net_assets";
let currentHorizonMonths = 24;
let currentHorizonMode = "fixed"; // "fixed" or "retirement"

function fetchScenarioData(leadId) {
  fetch(`/api/dashboard_data?lead_id=${encodeURIComponent(leadId)}`)
    .then((res) => res.json())
    .then((data) => {
      console.log("Dashboard data:", data);
      if (data.status === "ok") {
        scenarioDataGlobal = data.scenarios || [];
        if (!scenarioDataGlobal.length) {
          console.warn("No scenarios received for lead:", leadId);
        }
        renderScenarioChart();
      } else {
        console.error("Dashboard data error:", data.message);
      }
    })
    .catch((err) => console.error("Error fetching dashboard data:", err));
}

function runBackendPipeline(payload) {
  const payloadString = JSON.stringify(payload);

  console.log("[DASHBOARD] Calling /api/run_pipeline for payload hash:", payloadString.length);

  fetch("/api/run_pipeline", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: payloadString,
  })
    .then((res) => res.json())
    .then((data) => {
      console.log("Pipeline response:", data);

      if (data.status !== "ok") {
        alert("Simulation failed: " + (data.message || "Unknown error"));
        return;
      }

      const leadId = data.lead_id;
      localStorage.setItem("last_lead_id", leadId);
      localStorage.setItem("last_payload", payloadString);

      fetchScenarioData(leadId);
    })
    .catch((err) => {
      console.error("Pipeline error:", err);
      alert("Simulation failed due to a network or server error. Check console.");
    });
}

// Helper to decide effective horizon in months
function getEffectiveHorizon(maxAvailableMonth) {
  if (currentHorizonMode === "retirement" && currentPlan) {
    const age = currentPlan.summary.currentAge || 0;
    const retireAge = currentPlan.summary.suggestedRetirementAge || age;
    const yearsLeft = Math.max(0, retireAge - age);
    const monthsLeft = yearsLeft * 12;
    return Math.max(6, Math.min(maxAvailableMonth, monthsLeft || maxAvailableMonth));
  }
  return Math.min(currentHorizonMonths, maxAvailableMonth);
}

// --------------- SCENARIO CHART ---------------

function getMetricArrayForScenario(sc) {
  if (currentMetric === "net_assets") return sc.net_assets;
  if (currentMetric === "bank_savings") return sc.bank_savings;
  return sc.liquidity_runway;
}

function getMetricLabel(metric) {
  if (metric === "net_assets") return "Net Worth";
  if (metric === "bank_savings") return "Bank Savings";
  return "Liquidity Runway (months)";
}

function renderScenarioChart() {
  const canvas = document.getElementById("scenarioChart");
  if (!canvas || !scenarioDataGlobal || scenarioDataGlobal.length === 0) return;

  const ctx = canvas.getContext("2d");

  let maxAvailableMonth = 0;
  scenarioDataGlobal.forEach((sc) => {
    const localMax = Math.max.apply(null, sc.months || [0]);
    if (localMax > maxAvailableMonth) maxAvailableMonth = localMax;
  });

  const effectiveHorizon = getEffectiveHorizon(maxAvailableMonth);

  let labels = [];
  const datasets = [];

  scenarioDataGlobal.forEach((sc) => {
    const months = [];
    const values = [];

    const metricArray =
      currentMetric === "net_assets"
        ? sc.net_assets
        : currentMetric === "bank_savings"
        ? sc.bank_savings
        : sc.liquidity_runway;

    for (let i = 0; i < sc.months.length; i++) {
      const m = sc.months[i];
      if (m > effectiveHorizon) break;
      months.push(`M${m}`);
      values.push(metricArray[i]);
    }

    if (labels.length === 0) {
      labels = months;
    }

    datasets.push({
      label: sc.scenario_name || sc.scenario,
      data: values,
      borderWidth: 2,
      fill: false,
      tension: 0.2,
      pointRadius: 2,
      pointHoverRadius: 4,
    });
  });

  if (scenarioChart) {
    scenarioChart.destroy();
  }

  scenarioChart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets,
    },
    options: {
      responsive: true,
      plugins: {
        legend: { position: "top" },
        tooltip: {
          callbacks: {
            label: function (context) {
              const label = context.dataset.label || "";
              const value = context.parsed.y;
              if (currentMetric === "liquidity_runway") {
                return `${label}: ${value.toFixed(1)} months`;
              }
              return `${label}: ₹${value.toFixed(0)}`;
            },
          },
        },
      },
      scales: {
        y: {
          beginAtZero: false,
        },
      },
      onClick: (evt, elements, chart) => {
        if (!elements || !elements.length) return;
        const point = elements[0];
        const dataset = chart.data.datasets[point.datasetIndex];
        const value = dataset.data[point.index];
        const monthLabel = chart.data.labels[point.index];
        showChartInsight(dataset.label, currentMetric, monthLabel, value);
      },
    },
  });
  renderScenarioSnapshot();
}

function renderScenarioSnapshot() {
  const canvas = document.getElementById("scenarioSnapshotChart");
  if (!canvas || !scenarioDataGlobal || scenarioDataGlobal.length === 0) return;

  const ctx = canvas.getContext("2d");

  // Find the max month available across all scenarios
  let maxAvailableMonth = 0;
  scenarioDataGlobal.forEach((sc) => {
    const localMax = Math.max.apply(null, sc.months || [0]);
    if (localMax > maxAvailableMonth) maxAvailableMonth = localMax;
  });

  const effectiveHorizon = getEffectiveHorizon(maxAvailableMonth);

  const labels = [];
  const values = [];

  scenarioDataGlobal.forEach((sc) => {
    const metricArray = getMetricArrayForScenario(sc);

    // Find the index closest to the effectiveHorizon
    let closestIdx = 0;
    let closestDiff = Infinity;

    for (let i = 0; i < sc.months.length; i++) {
      const diff = Math.abs(sc.months[i] - effectiveHorizon);
      if (diff < closestDiff) {
        closestDiff = diff;
        closestIdx = i;
      }
    }

    labels.push(sc.scenario_name || sc.scenario);
    values.push(metricArray[closestIdx] || 0);
  });

  if (scenarioSnapshotChart) {
    scenarioSnapshotChart.destroy();
  }

  const metricLabel = getMetricLabel(currentMetric);

  scenarioSnapshotChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: metricLabel,
          data: values,
          borderWidth: 1,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: function (context) {
              const value = context.parsed.x;
              if (currentMetric === "liquidity_runway") {
                return `${context.label}: ${value.toFixed(1)} months`;
              }
              return `${context.label}: ₹${value.toFixed(0)}`;
            },
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
        },
      },
    },
  });
}

// Simple interpretation engine
function showChartInsight(scenarioName, metric, monthLabel, value) {
  const box = document.getElementById("chart-insights");
  if (!box) return;

  const monthNum = parseInt((monthLabel || "M0").replace("M", ""), 10) || 0;

  let metricLabel = "";
  let interpretation = "";

  if (metric === "liquidity_runway") {
    metricLabel = "Liquidity runway (months of expenses covered)";
    if (value < 3) {
      interpretation =
        "Your emergency savings are quite thin. Aim for at least 6 months of expenses.";
    } else if (value < 6) {
      interpretation =
        "You have a basic emergency cushion, but pushing towards 6–12 months would be safer.";
    } else if (value < 12) {
      interpretation =
        "Comfortable buffer. This is usually considered a healthy emergency fund.";
    } else {
      interpretation =
        "Very strong liquidity position. You can consider deploying some surplus towards long-term goals.";
    }
  } else if (metric === "net_assets") {
    metricLabel = "Net worth (assets – liabilities)";
    interpretation =
      "Track whether net worth is steadily rising across scenarios. Flat or falling trends under stress indicate vulnerability to shocks.";
  } else if (metric === "bank_savings") {
    metricLabel = "Bank / liquid savings";
    interpretation =
      "If bank savings fall sharply under stress, you may be forced to dip into long-term investments or borrow during emergencies.";
  }

  let displayValue;
  if (metric === "liquidity_runway") {
    displayValue = value.toFixed(1) + " months";
  } else {
    const rounded = Math.round(value);
    displayValue = "₹" + rounded.toLocaleString("en-IN");
  }

  box.innerHTML = `
    <strong>${scenarioName}</strong> – <em>${metricLabel}</em><br/>
    At <strong>${monthLabel}</strong>, value is <strong>${displayValue}</strong>.<br/>
    <span>${interpretation}</span>
  `;
}

// --------------- SCENARIO CONTROLS ---------------

function setupScenarioControls() {
  const buttons = document.querySelectorAll(".horizon-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const h = btn.dataset.horizon;

      if (h === "retirement") {
        currentHorizonMode = "retirement";
      } else {
        currentHorizonMode = "fixed";
        currentHorizonMonths = parseInt(h, 10);
      }

      buttons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      renderScenarioChart();
    });
  });

  const metricSelect = document.getElementById("metric-select");
  if (metricSelect) {
    metricSelect.addEventListener("change", () => {
      currentMetric = metricSelect.value;
      renderScenarioChart();
    });
  }
}

// ------------------ CHATBOT ------------------

function setupChatbot() {
  const sendBtn = document.getElementById("chat-send");
  const input = document.getElementById("chat-input");
  const chatBox = document.getElementById("chat-box");

  function addMessage(role, text) {
    const div = document.createElement("div");
    div.className = role === "bot" ? "bot-msg" : "user-msg";
    div.innerHTML = `<strong>${role === "bot" ? "Bot" : "You"}:</strong> ${text.replace(/\n/g, "<br>")}`;
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  async function sendMessage() {
    const msg = input.value.trim();
    if (!msg) return;

    addMessage("user", msg);
    input.value = "";

    addMessage("bot", "Thinking...");

    // Extract financial context
    let rawUserData = {};
    try {
      rawUserData = JSON.parse(localStorage.getItem("last_payload") || "{}");
    } catch (err) {
      rawUserData = {};
    }

    const chatPayload = {
      message: msg,
      financial_summary: currentPlan || {},
      raw_user_data: rawUserData || {}
    };

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(chatPayload)
      });

      const data = await res.json();

      // Remove "Thinking..." placeholder
      const last = chatBox.lastChild;
      if (last && last.innerText && last.innerText.startsWith("Bot: Thinking")) {
        last.remove();
      }

      if (!data) {
        addMessage("bot", "No response from server.");
        return;
      }

      if (data.status === "ok") {
        addMessage("bot", data.answer || "No answer returned.");
      } else {
        addMessage("bot", "Error: " + (data.message || "Server error"));
      }

    } catch (err) {
      const last = chatBox.lastChild;
      if (last && last.innerText && last.innerText.startsWith("Bot: Thinking")) {
        last.remove();
      }

      addMessage("bot", "Network error: " + err.message);
      console.error("chat fetch error:", err);
    }
  }

  sendBtn.onclick = sendMessage;
  input.addEventListener("keypress", (e) => {
    if (e.key === "Enter") sendMessage();
  });
}

document.addEventListener("DOMContentLoaded", setupChatbot);

// --------------- BOOTSTRAP ---------------

document.addEventListener("DOMContentLoaded", () => {
  const raw = localStorage.getItem("financial_payload");

  if (!raw) {
    alert("No data found — please fill the form again.");
    window.location.href = "index.html";
    return;
  }

  const payload = JSON.parse(raw);
  const payloadString = JSON.stringify(payload);

  // --- NEW: sync lead_id from server session, if available ---
  fetch("/api/current_lead")
    .then((res) => res.json())
    .then((info) => {
      if (info.lead_id) {
        console.log("[DASHBOARD] Syncing lead_id from server:", info.lead_id);
        localStorage.setItem("last_lead_id", info.lead_id);
      }

      const lastLeadId = localStorage.getItem("last_lead_id");
      const lastPayload = localStorage.getItem("last_payload");

      if (lastLeadId && lastPayload === payloadString) {
        console.log("Reusing existing pipeline results for lead:", lastLeadId);
        fetchScenarioData(lastLeadId);   // will now use the *fresh* lead_id
      } else {
        console.log("Running backend pipeline for new/changed payload");
        runBackendPipeline(payload);
      }

          // ---- after deciding on lead_id & running /api/run_pipeline OR fetchScenarioData ----

    // Fetch plan summary (income/expenses/assets/allocation/risk/protection)
    fetch("/api/plan_summary")
      .then((res) => res.json())
      .then((plan) => {
        let actualPlan = plan;

        if (!plan || plan.status !== "ok") {
          console.warn(
            "[DASHBOARD] /api/plan_summary not ok, falling back to local mock plan"
          );
          actualPlan = generateMockPlan(payload); // fallback only
        }

        currentPlan = actualPlan;
        renderPlan(actualPlan);
        renderInvestmentPlan(actualPlan);
        renderProtectionMeters(actualPlan);
        renderAllocationChart(actualPlan);
        renderCashflowChart(actualPlan);

        setupScenarioControls();
        setupChatbot();
      })
      .catch((err) => {
        console.error(
          "[DASHBOARD] /api/plan_summary failed, using local mock plan:",
          err
        );
        const fallback = generateMockPlan(payload);
        currentPlan = fallback;
        renderPlan(fallback);
        renderInvestmentPlan(fallback);
        renderProtectionMeters(fallback);
        renderAllocationChart(fallback);
        renderCashflowChart(fallback);
        setupScenarioControls();
        setupChatbot();
      });

    })
    .catch((err) => {
      console.error("[DASHBOARD] /api/current_lead failed, falling back to local lead_id:", err);

      // Fallback: old behaviour if API fails for some reason
      const lastLeadId = localStorage.getItem("last_lead_id");
      const lastPayload = localStorage.getItem("last_payload");

      if (lastLeadId && lastPayload === payloadString) {
        fetchScenarioData(lastLeadId);
      } else {
        runBackendPipeline(payload);
      }

      const plan = generateMockPlan(payload);
      currentPlan = plan;
      renderPlan(plan);
      renderInvestmentPlan(plan);
      renderProtectionMeters(plan);
      renderAllocationChart(plan);
      renderCashflowChart(plan);

      setupScenarioControls();
      setupChatbot();
    });
});
