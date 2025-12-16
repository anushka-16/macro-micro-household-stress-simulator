// -------------------- Helper --------------------
function num(value) {
  const n = parseFloat(value);
  return isNaN(n) ? 0 : n;
}

// -------------------- Form Elements --------------------
const form = document.getElementById("planner-form");

// -------------------- Submit Handler --------------------
form.addEventListener("submit", function (e) {
  e.preventDefault();

  const fd = new FormData(form);

  // -------------------- PAYLOAD STRUCTURE --------------------
  const payload = {
    personal: {
      name: fd.get("name"),
      age: num(fd.get("age")),
      household_size: num(fd.get("household_size")),
      dependents: num(fd.get("dependents")),
      employment_type: fd.get("employment_type"),
      pincode: fd.get("pincode"),
      state: fd.get("state"),
      risk_tolerance: fd.get("risk_tolerance"),
      target_retirement_age: num(fd.get("target_retirement_age")),
    },

    income: {
      income_primary: num(fd.get("income_primary")),
      income_secondary: num(fd.get("income_secondary")),
    },

    expenses: {
      exp_housing: num(fd.get("exp_housing")),
      exp_food: num(fd.get("exp_food")),
      exp_health: num(fd.get("exp_health")),
      exp_education: num(fd.get("exp_education")),
      exp_transport: num(fd.get("exp_transport")),
      exp_other: num(fd.get("exp_other")),
    },

    assets: {
      bank_savings: num(fd.get("bank_savings")),
      fixed_deposits: num(fd.get("fixed_deposits")),
      equity_value: num(fd.get("equity_value")),
      debt_funds_value: num(fd.get("debt_funds_value")),
      gold_gms: num(fd.get("gold_gms")),
    },

    loans: {
      loan_home: num(fd.get("loan_home")),
      loan_other: num(fd.get("loan_other")),
      housing_emi: num(fd.get("housing_emi")),
      other_emis: num(fd.get("other_emis")),
      avg_loan_rate: num(fd.get("avg_loan_rate")),
    },

    insurance: {
      life_cover: num(fd.get("life_cover")),
      health_cover: num(fd.get("health_cover")),
    },

    goals: {
      education_goal: num(fd.get("education_goal")),
      major_purchase_goal: num(fd.get("major_purchase_goal")),
    },
  };

  // -------------------- CALL BACKEND TO SAVE IN DB --------------------
  fetch("/index/submit", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  })
    .then((res) => res.json())
    .then((data) => {
      console.log("Backend response:", data);

      let finalPayload = payload;

      // If backend returns user_id, attach it (future-proof)
      if (data && data.status === "ok" && data.user_id) {
        finalPayload = {
          ...payload,
          user_id: data.user_id,
        };
      }

      // -------------------- Save to localStorage (for dashboard) --------------------
      localStorage.setItem("financial_payload", JSON.stringify(finalPayload));

      // -------------------- Redirect to dashboard --------------------
      const redirectUrl =
        data && data.redirect ? data.redirect : "/dashboard";
      window.location.href = redirectUrl;
    })
    .catch((err) => {
      console.error("Error talking to backend:", err);

      // Fallback: still save locally & go to dashboard
      localStorage.setItem("financial_payload", JSON.stringify(payload));
      window.location.href = "/dashboard";
    });
});
