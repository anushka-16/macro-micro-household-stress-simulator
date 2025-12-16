import pandas as pd
import numpy as np

def compute_static_features(df_households: pd.DataFrame,
                            df_expenses: pd.DataFrame,
                            df_loans: pd.DataFrame,
                            df_assets: pd.DataFrame) -> pd.DataFrame:
    """
    Build the baseline feature set (one row per household).
    - income_total, expense_total, emi_total
    - core ratios: expense_to_income, emi_to_income, total_burden
    - asset weights: alloc_cash, alloc_equity, alloc_debt, alloc_gold
    """
    hh = df_households.copy()

    # Income
    hh["income_total"] = hh["primary_income_monthly"].fillna(0) + hh["secondary_income_monthly"].fillna(0)

    # Expenses
    exp = df_expenses.copy()
    exp["expense_total"] = exp[["housing","food","health","education","transport","other"]].sum(axis=1)

    # Loans → total EMI
    loans = df_loans.copy()
    if not loans.empty:
        emi_by_lead = loans.groupby("lead_id", as_index=False)["emi"].sum().rename(columns={"emi":"emi_total"})
    else:
        emi_by_lead = pd.DataFrame({"lead_id": hh["lead_id"], "emi_total": 0})

    # Assets
    assets = df_assets.copy()

    # Merge
    base = hh.merge(exp, on="lead_id", how="left") \
             .merge(emi_by_lead, on="lead_id", how="left") \
             .merge(assets, on="lead_id", how="left")

    # Fill expected numeric columns
    for col in ["emi_total","expense_total","bank_savings","equity_value","debt_funds_value","gold_gms"]:
        if col not in base.columns:
            base[col] = 0

    # Gold value placeholder (re-priced in Phase 3 using XAU/INR)
    base["gold_value"] = base["gold_gms"].fillna(0) * 1.0

    # Ratios
    base["expense_to_income"] = np.where(base["income_total"]>0, base["expense_total"]/base["income_total"], np.nan)
    base["emi_to_income"]     = np.where(base["income_total"]>0, base["emi_total"]/base["income_total"], np.nan)
    base["total_burden"]      = np.where(base["income_total"]>0, (base["expense_total"]+base["emi_total"])/base["income_total"], np.nan)

    # Asset allocation weights
    alloc_sum = (base["bank_savings"].fillna(0) + base["equity_value"].fillna(0)
                 + base["debt_funds_value"].fillna(0) + base["gold_value"].fillna(0))
    base["alloc_cash"]   = np.where(alloc_sum>0, base["bank_savings"]/alloc_sum, 0.0)
    base["alloc_equity"] = np.where(alloc_sum>0, base["equity_value"]/alloc_sum, 0.0)
    base["alloc_debt"]   = np.where(alloc_sum>0, base["debt_funds_value"]/alloc_sum, 0.0)
    base["alloc_gold"]   = np.where(alloc_sum>0, base["gold_value"]/alloc_sum, 0.0)

    keep = [
        "lead_id","state","city","pincode","employment_type","risk_tolerance","household_size","dependents_count",
        "income_total","expense_total","emi_total","expense_to_income","emi_to_income","total_burden",
        "bank_savings","equity_value","debt_funds_value","gold_gms","gold_value",
        "alloc_cash","alloc_equity","alloc_debt","alloc_gold"
    ]
    return base[[c for c in keep if c in base.columns]].copy()
