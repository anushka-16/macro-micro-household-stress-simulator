CREATE TABLE IF NOT EXISTS user_form_data (
    id INT AUTO_INCREMENT PRIMARY KEY,
    created_at TEXT NOT NULL,

    -- Personal
    name TEXT,
    age INTEGER,
    household_size INTEGER,
    dependents INTEGER,
    employment_type TEXT,
    pincode TEXT,
    state TEXT,
    risk_tolerance TEXT,
    target_retirement_age INTEGER,

    -- Income
    income_primary REAL,
    income_secondary REAL,

    -- Expenses
    exp_housing REAL,
    exp_food REAL,
    exp_health REAL,
    exp_education REAL,
    exp_transport REAL,
    exp_other REAL,

    -- Assets
    bank_savings REAL,
    fixed_deposits REAL,
    equity_value REAL,
    debt_funds_value REAL,
    gold_gms REAL,

    -- Loans
    loan_home REAL,
    loan_other REAL,
    housing_emi REAL,
    other_emis REAL,
    avg_loan_rate REAL,

    -- Insurance
    life_cover REAL,
    health_cover REAL,

    -- Goals
    education_goal REAL,
    major_purchase_goal REAL,

    -- Save entire payload too (optional)
    raw_json TEXT
);
