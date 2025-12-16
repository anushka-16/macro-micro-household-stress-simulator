from flask import *
from flask_mail import Mail, Message
import mysql.connector
from werkzeug.security import check_password_hash, generate_password_hash
import subprocess
import secrets
import datetime
import bcrypt
import json
import pickle
import numpy as np
import pandas as pd
import os
from dotenv import load_dotenv, find_dotenv
from groq import Groq
from flask_cors import CORS
import traceback

app = Flask(__name__)
app.secret_key = "your_secret_key_here"

# --------------------- FLASK APP INIT ----------------------
dotenv_path = find_dotenv()
if dotenv_path:
    load_dotenv(dotenv_path)
else:
    load_dotenv()

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.urandom(24).hex())
CORS(app)

GROQ_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_KEY:
    raise RuntimeError("ERROR: GROQ_API_KEY missing in .env")

groq_client = Groq(api_key=GROQ_KEY)


# Candidate models to try (order: prefer versatile / maintained models)
CANDIDATE_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "gemma2-9b-it",
    "llama-3.1-8b",
    "mixtral-8x7b-32768",
]

# Simple local fallback responder (always returns an answer so UI never shows 'Server error')
def fallback_finance_responder(user_text):
    """
    Very small deterministic fallback for common finance queries.
    This runs entirely locally and guarantees a reply.
    """
    t = (user_text or "").strip().lower()

    if not t:
        return "Please type a question and I'll try to help."

    # keyword-based answers (short, safe)
    if any(k in t for k in ["stock", "stocks", "share", "equity"]):
        return (
            "Stocks (shares) are small pieces of ownership in a company. "
            "When you buy a stock, you own part of that company and can benefit if it grows. "
            "For long-term goals, many Indians use SIPs in equity mutual funds rather than picking single stocks."
        )

    if any(k in t for k in ["asset", "assets"]):
        return (
            "Assets are things you own that have value — cash in the bank, investments, property, gold. "
            "Net worth = total assets − total liabilities (loans). Track assets to see your financial progress."
        )

    if any(k in t for k in ["liabil", "debt", "loan", "liability"]):
        return (
            "Liabilities are your obligations (loans, credit card balances, EMIs). "
            "Manage them by clearing high-interest debt first and keeping EMIs within a sustainable share of your income."
        )

    if any(k in t for k in ["nifty", "sensex", "index"]):
        return (
            "Nifty / Sensex are stock market indices that track a basket of large companies. "
            "They give a quick view of market performance — investors often use index funds or ETFs that track these indices."
        )

    if any(k in t for k in ["emergency", "emergency fund", "runway"]):
        return (
            "An emergency fund is 6–12 months of essential expenses saved in liquid accounts. "
            "It helps avoid selling long-term investments or borrowing during shocks."
        )

    if any(k in t for k in ["sip", "mutual fund", "sip amount", "sip plan"]):
        return (
            "A SIP (Systematic Investment Plan) lets you invest a fixed amount regularly into mutual funds. "
            "It averages out market volatility and is a disciplined way to build wealth over time."
        )

    if any(k in t for k in ["retire", "retirement", "retire by", "retiring"]):
        return (
            "Retirement planning depends on current savings, expected expenses, inflation and expected returns. "
            "Start by estimating your retirement expenses and save/invest the surplus regularly; consider a mix of equity and debt depending on risk tolerance."
        )

    # default fallback (if nothing matched)
    return (
        "I don't have a detailed answer offline for that specific question. "
        "Try asking in a different way (e.g., 'Explain stocks', 'What is an emergency fund?')."
    )

# Chat route (robust)
# --------------------- PROFESSIONAL SYSTEM PROMPT ----------------------



# --------------------- CHAT API (CLEAN + PROFESSIONAL) ----------------------

@app.route("/api/chat", methods=["POST"])
def chat_api():
    try:
        payload = request.get_json(silent=True) or {}
        user_msg = (payload.get("message") or "").strip()
        financial_summary = payload.get("financial_summary") or {}
        raw_user_data = payload.get("raw_user_data") or {}

        if not user_msg:
            return jsonify({"status": "error", "message": "Empty message"}), 400

        # Determine whether personalised data is available
        has_financial_data = bool(financial_summary) or bool(raw_user_data)

        # SYSTEM-level instructions (professional, no markdown, do not invent numbers, treat numbers as INR)
        system_prompt = """
You are FIN-ASSIST, a professional Indian financial planning assistant embedded in a user's dashboard.
Respond in a formal, concise advisor tone. Use plain text only (no markdown, no bullets, no emojis).
Rules:
- Treat all numeric amounts as INR. Do NOT convert to USD or any other currency.
- Do NOT invent, assume, or hallucinate specific numeric values. Use only the numbers provided in the user's data.
- For general informational questions (e.g., "What are stocks?"), answer normally without mentioning missing user data.
- For personalised questions (e.g., "Can I retire at 50?"), if financial data is present use it; if not present, ask the user for the specific missing inputs (income, expenses, assets, goals) and do not fabricate numbers.
- If you need further numeric inputs to produce personalised projections, explicitly list the precise fields required.
"""

        # Build a compact assistant context summarizing available data
        context_parts = []
        if has_financial_data:
            try:
                context_parts.append("User financial summary (as computed by dashboard):\n" + json.dumps(financial_summary))
            except Exception:
                context_parts.append("User financial summary: [unserializable]")
            try:
                context_parts.append("User raw form data:\n" + json.dumps(raw_user_data))
            except Exception:
                context_parts.append("User raw form data: [unserializable]")
        else:
            context_parts.append("No user financial data available for personalization.")

        context_blob = "\n\n".join(context_parts)

        # User prompt — include clear instructions to the model
        user_prompt = (
            f"User message: {user_msg}\n\n"
            f"{context_blob}\n\n"
            "Instruction: Answer in plain text only. Follow system rules above."
        )

        last_error = None

        if groq_client:
            for model_name in CANDIDATE_MODELS:
                try:
                    resp = groq_client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "assistant", "content": context_blob},
                            {"role": "user", "content": user_prompt},
                        ],
                        max_tokens=400,
                        temperature=0.2,
                    )

                    # Robust extraction across SDK shapes
                    bot_text = None
                    try:
                        bot_text = resp.choices[0].message.content
                    except Exception:
                        try:
                            bot_text = resp.choices[0].message["content"]
                        except Exception:
                            bot_text = getattr(resp, "output_text", None) or str(resp)

                    if bot_text and str(bot_text).strip():
                        # Basic sanitization: remove markdown-like characters that slipped through
                        cleaned = str(bot_text)
                        for ch in ["*", "_", "`", "```", "##", "#", ">"]:
                            cleaned = cleaned.replace(ch, "")
                        cleaned = cleaned.strip()
                        return jsonify({"status": "ok", "answer": cleaned})

                    last_error = "empty_response"
                except Exception as e:
                    last_error = e
                    print(f"[chat_api] model {model_name} failed: {repr(e)}")
                    # try next model
                    continue

            # If we reach here, all models failed or returned empty
            print("[chat_api] Groq models exhausted - falling back to local responder. Last error:", repr(last_error))
            fallback = fallback_finance_responder(user_msg)
            return jsonify({"status": "ok", "answer": fallback})

        # If groq_client is not configured for some reason, fallback locally
        fallback = fallback_finance_responder(user_msg)
        return jsonify({"status": "ok", "answer": fallback})

    except Exception as exc:
        print("===== /api/chat UNHANDLED ERROR =====")
        traceback.print_exc()
        print("===== END TRACEBACK =====")
        return jsonify({"status": "error", "message": "Server error — check server logs"}), 500

# --------------------- DB CONFIG ----------------------
db_config = {
    "host": "localhost",
    "user": "root",
    "password": "jUsTseenuday*16",
    "database": "simulator"
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

# --------------------- FRONTEND ROUTES ----------------------

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = %s",
            (email,),
        )
        row = cur.fetchone()
        cur.close()
        conn.close()

        if row is None:
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        user_id, name, db_email, db_hash = row

        if not check_password_hash(db_hash, password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        # ✅ Login successful – set session
        session["user_email"] = db_email
        session["user_name"] = name
        session["user_id"] = user_id

        # 🔍 Check if this user has any previous form submission
        payload = get_last_payload_for_user(user_id)
        print("[LOGIN] payload_found:", bool(payload), "for user_id=", user_id)


        if payload:
            # They are a returning user → re-run pipeline using last payload
            try:
                lead_id = run_full_pipeline_for_one_user(payload)
                session["last_lead_id"] = lead_id  # used by /api/dashboard_data
                flash("Welcome back! Regenerating your dashboard...", "success")
                return redirect(url_for("dashboard"))
            except Exception as e:
                print("[LOGIN] Auto pipeline failed:", e)
                flash(
                    "We couldn't regenerate your dashboard automatically. "
                    "Please fill the form again.",
                    "warning",
                )
                return redirect(url_for("index"))
        else:
            # First-time user → go to form
            flash("Welcome! Please fill the planner form to generate your dashboard.", "info")
            return redirect(url_for("index"))

    # GET
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("signup.html")

        # Hash password
        password_hash = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor()

        try:
            # Insert new user
            cur.execute(
                """
                INSERT INTO users (name, email, password_hash)
                VALUES (%s, %s, %s)
                """,
                (name, email, password_hash),
            )
            conn.commit()
            user_id = cur.lastrowid
        except mysql.connector.IntegrityError:
            # Email already exists (UNIQUE constraint)
            conn.rollback()
            flash("An account with this email already exists. Please login.", "warning")
            cur.close()
            conn.close()
            return redirect(url_for("login"))
        finally:
            cur.close()
            conn.close()

        # Set session variables
        session["user_email"] = email
        session["user_name"] = name

        flash("Account created successfully. Welcome!", "success")
        return redirect(url_for("index"))

    # GET request
    return render_template("signup.html")

@app.route("/index")
def index():
    # Allow access ONLY if a session variable is present
    if "user_email" not in session:
        flash("Please login or signup to access the planner.", "warning")
        return redirect(url_for("login"))

    return render_template("index.html")

@app.route("/dashboard")
def dashboard():
    if "user_email" not in session:
        flash("Please login to view your dashboard.", "warning")
        return redirect(url_for("login"))

    return render_template("dashboard.html")

@app.route("/api/current_lead", methods=["GET"])
def api_current_lead():
    """
    Return the latest lead_id from the session (if any).
    Used by dashboard.js to sync localStorage with server runs
    (for example, when pipeline was run during login).
    """
    lead_id = session.get("last_lead_id", "")
    return jsonify({"lead_id": lead_id})

@app.route("/api/plan_summary", methods=["GET"])
def api_plan_summary():
    """
    Return a plan summary for the current household/lead_id so that
    the dashboard header + suggestion panel use numbers consistent
    with Phase 2/3/5 outputs.
    """
    import pandas as pd

    # 1) Find lead_id (query param or from session)
    lead_id = request.args.get("lead_id", "").strip()
    if not lead_id:
        lead_id = str(session.get("last_lead_id", "")).strip()

    if not lead_id:
        return jsonify({"status": "error", "message": "Missing lead_id"}), 400

    # 2) Load features from Phase 2 / 2.5
    features_path2 = os.path.join(DATAI, "households_features_phase2p5.csv")
    if os.path.exists(features_path2):
        features_path = features_path2
    else:
        features_path = os.path.join(DATAI, "households_features.csv")

    if not os.path.exists(features_path):
        return jsonify({"status": "error", "message": "Features file not found"}), 500

    feats = pd.read_csv(features_path)
    sub = feats[feats["lead_id"].astype(str) == str(lead_id)]
    if sub.empty:
        return jsonify(
            {"status": "error", "message": f"No features found for lead_id={lead_id}"}
        ), 404

    row = sub.iloc[0]

    def s(col, default=0.0):
        try:
            if col in row and pd.notna(row[col]):
                return float(row[col])
        except Exception:
            pass
        return default

    def s_int(col, default=0):
        try:
            if col in row and pd.notna(row[col]):
                return int(row[col])
        except Exception:
            pass
        return default

    # --- Core cash-flow & assets from Phase 2 ---
    income_total = s("income_total")
    expense_total = s("expense_total")
    emi_total = s("emi_total")

    surplus = income_total - expense_total

    bank = s("bank_savings")
    equity = s("equity_value")
    debt_funds = s("debt_funds_value")
    gold_val = s("gold_value") or s("gold_mark_to_market_t0")

    total_assets = bank + equity + debt_funds + gold_val

    total_debt = s("loan_home", 0.0) + s("loan_other", 0.0)

    burden_ratio = emi_total / income_total if income_total > 0 else 0.0
    # use total assets vs expenses as a conservative runway proxy
    runway_months = total_assets / expense_total if expense_total > 0 else 0.0

    has_high_burden = burden_ratio > 0.5
    has_short_runway = runway_months < 6

    # --- Allocation: use alloc_* if present, else derive from amounts ---
    alloc_equity = s("alloc_equity")
    alloc_debt = s("alloc_debt")
    alloc_cash = s("alloc_cash")
    alloc_gold = s("alloc_gold")

    if alloc_equity + alloc_debt + alloc_cash + alloc_gold <= 0:
        denom = total_assets if total_assets > 0 else 1.0
        alloc_cash = bank / denom
        alloc_equity = equity / denom
        alloc_debt = debt_funds / denom
        alloc_gold = gold_val / denom

    # --- Protection inputs (from features if present) ---
    life_si = s("life_cover_sum_insured")
    health_si = s("health_cover_sum_insured")

    # try other possible column names in features
    if life_si <= 0:
        life_si = s("life_sum_insured") or s("term_sum_insured") or s("life_cover")
    if health_si <= 0:
        health_si = s("health_sum_insured") or s("sum_insured_health") or s("health_cover")

    # FINAL FALLBACK: read from synth_partB/household_assets.csv (we know we write SI there)
    try:
        assets_csv = os.path.join(SYNTH_PARTB, "household_assets.csv")
        if (life_si <= 0 or health_si <= 0) and os.path.exists(assets_csv):
            assets_df = pd.read_csv(assets_csv)
            a_sub = assets_df[assets_df["lead_id"].astype(str) == str(lead_id)]
            if not a_sub.empty:
                a_row = a_sub.iloc[0]

                def a(col, default=0.0):
                    try:
                        if col in a_row and pd.notna(a_row[col]):
                            return float(a_row[col])
                    except Exception:
                        pass
                    return default

                if life_si <= 0:
                    life_si = a("life_cover_sum_insured")
                if health_si <= 0:
                    health_si = a("health_cover_sum_insured")
    except Exception as e:
        print("[plan_summary] Warning: could not read household_assets.csv for SI:", e)

    age = s_int("age", 30)
    dependents = s_int("dependents_count", 0)
    target_retirement = s_int("target_retirement_age", 60)

    # --- Thumb rules, but on pipeline numbers ---
    recommended_life = income_total * 12 * 15  # 15× annual income
    recommended_health = 500000 + 100000 * max(dependents, 0)

    life_gap = max(0.0, recommended_life - life_si)
    health_gap = max(0.0, recommended_health - health_si)

    suggested_ret_age = target_retirement
    if surplus > 0.4 * income_total:
        suggested_ret_age = max(age + 5, target_retirement - 2)
    elif surplus < 0.1 * income_total:
        suggested_ret_age = target_retirement + 3

    # --- Build plan object expected by dashboard.js ---
    plan = {
        "status": "ok",
        "lead_id": lead_id,
        "summary": {
            "surplus": surplus,
            "totalAssets": total_assets,
            "totalDebt": total_debt,
            "suggestedRetirementAge": suggested_ret_age,
            "currentAge": age,
            "totalIncome": income_total,
            "totalExpenses": expense_total,
            "emiTotal": emi_total,
        },
        "allocation": {
            "equity": alloc_equity,
            "debt": alloc_debt,
            "gold": alloc_gold,
            "cash": alloc_cash,
        },
        "risk": {
            "burdenRatio": burden_ratio,
            "runwayMonths": runway_months,
            "hasHighBurden": has_high_burden,
            "hasShortRunway": has_short_runway,
        },
        "protection": {
            "recommendedLifeCover": recommended_life,
            "lifeGap": life_gap,
            "recommendedHealthCover": recommended_health,
            "healthGap": health_gap,
            # expose actual SIs too (handy later / for debugging)
            "actualLifeCover": life_si,
            "actualHealthCover": health_si,
        },
    }

    # Pre-compute investment plan too (all numbers driven by surplus/allocation above)
    investable = max(0.0, surplus) * 0.6  # 60% of surplus invested
    plan["investment_plan"] = {
        "monthly_investable": investable,
        "sip_equity": investable * alloc_equity,
        "sip_debt": investable * alloc_debt,
        "sip_gold": investable * alloc_gold,
        "sip_cash": investable * alloc_cash,
    }

    return jsonify(plan)

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        message = request.form.get("message", "").strip()

        if not email or not phone or not message:
            flash("Please fill all the fields.", "danger")
            return render_template("contact.html")

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO contact_messages (email, phone, message)
            VALUES (%s, %s, %s)
            """,
            (email, phone, message),
        )
        conn.commit()
        cur.close()
        conn.close()

        flash("Thank you for contacting us. We will get back to you soon.", "success")
        return redirect(url_for("contact"))

    # GET
    return render_template("contact.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

# --------------------- INSERT FUNCTION ----------------------

def save_user_payload(payload: dict) -> int:

    personal = payload.get("personal", {})
    income = payload.get("income", {})
    expenses = payload.get("expenses", {})
    assets = payload.get("assets", {})
    loans = payload.get("loans", {})
    insurance = payload.get("insurance", {})
    goals = payload.get("goals", {})

    conn = get_db_connection()
    cur = conn.cursor()

    sql = """
        INSERT INTO user_form_data (
            created_at,
            name, age, household_size, dependents, employment_type,
            pincode, state, risk_tolerance, target_retirement_age,
            income_primary, income_secondary,
            exp_housing, exp_food, exp_health, exp_education, exp_transport, exp_other,
            bank_savings, fixed_deposits, equity_value, debt_funds_value, gold_gms,
            loan_home, loan_other, housing_emi, other_emis, avg_loan_rate,
            life_cover, health_cover,
            education_goal, major_purchase_goal,
            raw_json
        )
        VALUES (%s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s,
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s,
                %s, %s,
                %s)
    """

    values = (
        datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),

        personal.get("name"),
        personal.get("age"),
        personal.get("household_size"),
        personal.get("dependents"),
        personal.get("employment_type"),
        personal.get("pincode"),
        personal.get("state"),
        personal.get("risk_tolerance"),
        personal.get("target_retirement_age"),

        income.get("income_primary"),
        income.get("income_secondary"),

        expenses.get("exp_housing"),
        expenses.get("exp_food"),
        expenses.get("exp_health"),
        expenses.get("exp_education"),
        expenses.get("exp_transport"),
        expenses.get("exp_other"),

        assets.get("bank_savings"),
        assets.get("fixed_deposits"),
        assets.get("equity_value"),
        assets.get("debt_funds_value"),
        assets.get("gold_gms"),

        loans.get("loan_home"),
        loans.get("loan_other"),
        loans.get("housing_emi"),
        loans.get("other_emis"),
        loans.get("avg_loan_rate"),

        insurance.get("life_cover"),
        insurance.get("health_cover"),

        goals.get("education_goal"),
        goals.get("major_purchase_goal"),

        json.dumps(payload)
    )

    cur.execute(sql, values)
    row_id = cur.lastrowid  # capture inserted row id

    # 🔗 attach currently logged-in user (if any) to this row
    user_id = session.get("user_id")
    if user_id:
        try:
            cur.execute(
                "UPDATE user_form_data SET user_id = %s WHERE id = %s",
                (user_id, row_id),
            )
        except Exception as e:
            print("[user_form_data] Failed to attach user_id:", e)

    conn.commit()
    cur.close()
    conn.close()

    return row_id

def get_last_payload_for_user(user_id: int):
    """
    Returns the most recent raw_json payload for the given user_id,
    or None if they have never filled the form.
    Includes debug prints + a safe fallback to the most recent row overall
    (useful while you are testing with only one user).
    """
    conn = get_db_connection()
    cur = conn.cursor()

    # 1) normal case: look for rows of this user
    cur.execute(
        """
        SELECT id, raw_json
        FROM user_form_data
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (user_id,),
    )
    row = cur.fetchone()

    # If no row for this user, try a global fallback (last row overall)
    if not row:
        print(f"[get_last_payload_for_user] No rows for user_id={user_id}, using global last row fallback")
        cur.execute(
            """
            SELECT id, raw_json
            FROM user_form_data
            ORDER BY created_at DESC
            LIMIT 1
            """
        )
        row = cur.fetchone()

    cur.close()
    conn.close()

    if not row:
        print(f"[get_last_payload_for_user] Still no rows at all in user_form_data")
        return None

    row_id, raw_json = row
    print(f"[get_last_payload_for_user] Using row_id={row_id} for user_id={user_id}")

    if not raw_json:
        print(f"[get_last_payload_for_user] raw_json is NULL/empty for row_id={row_id}")
        return None

    try:
        return json.loads(raw_json)
    except json.JSONDecodeError as e:
        print(f"[get_last_payload_for_user] JSON decode failed for row_id={row_id}: {e}")
        return None

# --------------------- PIPELINE HELPERS (PHASE 2–6 FOR ONE USER) ----------------------

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
SYNTH_PARTB = os.path.join(PROJECT_ROOT, "synth_partB")
DATAI = os.path.join(PROJECT_ROOT, "data_interim")

os.makedirs(SYNTH_PARTB, exist_ok=True)
os.makedirs(DATAI, exist_ok=True)


def _num(x, default=0.0):
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _str(x, default=""):
    return default if x is None else str(x)


def build_partb_files_from_payload(payload: dict, lead_id: str) -> None:
    """
    Build synth_partB/households.csv, household_expenses.csv,
    household_loans.csv, household_assets.csv for ONE user.

    Column names are aligned with compute_static_features expectations:
    primary_income_monthly, secondary_income_monthly, etc.
    """

    personal = payload.get("personal", {})
    income = payload.get("income", {})
    expenses = payload.get("expenses", {})
    assets = payload.get("assets", {})
    loans = payload.get("loans", {})
    insurance = payload.get("insurance", {})
    goals = payload.get("goals", {})

    # ---------- households.csv ----------
    hh_row = {
        "lead_id": lead_id,
        "name": _str(personal.get("name")),
        "age": _num(personal.get("age")),
        "state": _str(personal.get("state")),
        "city": _str(personal.get("city")),     # safe even if blank
        "pincode": _str(personal.get("pincode")),
        "employment_type": _str(personal.get("employment_type")),
        "risk_tolerance": _str(personal.get("risk_tolerance")),
        "household_size": _num(personal.get("household_size")),
        "dependents_count": _num(personal.get("dependents")),

        # ****** CRITICAL: names must match what Phase 2 expects ******
        "primary_income_monthly": _num(income.get("income_primary")),
        "secondary_income_monthly": _num(income.get("income_secondary")),
        "other_income_monthly": 0.0,
    }
    pd.DataFrame([hh_row]).to_csv(
        os.path.join(SYNTH_PARTB, "households.csv"), index=False
    )

    # ---------- household_expenses.csv ----------
    exp_row = {
        "lead_id": lead_id,
        "housing": _num(expenses.get("exp_housing")),
        "food": _num(expenses.get("exp_food")),
        "health": _num(expenses.get("exp_health")),
        "education": _num(expenses.get("exp_education")),
        "transport": _num(expenses.get("exp_transport")),
        "other": _num(expenses.get("exp_other")),
    }
    pd.DataFrame([exp_row]).to_csv(
        os.path.join(SYNTH_PARTB, "household_expenses.csv"), index=False
    )

        # ---------- household_loans.csv ----------
    housing_emi = _num(loans.get("housing_emi"))
    other_emis = _num(loans.get("other_emis"))

    loans_row = {
        "lead_id": lead_id,
        "home_loan_principal": _num(loans.get("loan_home")),
        "other_loan_principal": _num(loans.get("loan_other")),

        # fields you were already storing
        "housing_emi": housing_emi,
        "other_emis": other_emis,
        "avg_loan_rate": _num(loans.get("avg_loan_rate")),

        # ****** CRITICAL: column that compute_static_features expects ******
        "emi": housing_emi + other_emis,
    }

    pd.DataFrame([loans_row]).to_csv(
        os.path.join(SYNTH_PARTB, "household_loans.csv"), index=False
    )


    # ---------- household_assets.csv ----------
    assets_row = {
        "lead_id": lead_id,
        "bank_savings": _num(assets.get("bank_savings")),
        "fixed_deposits": _num(assets.get("fixed_deposits")),
        "equity_value": _num(assets.get("equity_value")),
        "debt_funds_value": _num(assets.get("debt_funds_value")),
        "gold_gms": _num(assets.get("gold_gms")),
        # let Monte-Carlo mark to market; keep base value 0
        "gold_value": 0.0,
        "life_cover_sum_insured": _num(insurance.get("life_cover")),
        "health_cover_sum_insured": _num(insurance.get("health_cover")),
    }
    pd.DataFrame([assets_row]).to_csv(
        os.path.join(SYNTH_PARTB, "household_assets.csv"), index=False
    )


def run_full_pipeline_for_one_user(payload: dict) -> str:
    """
    Run Phase 2 → 2.5 → 3 → 4 → (5,6 best-effort) for one user and return lead_id.
    Phase 2–4 are REQUIRED for the UI charts.
    Phase 5–6 are OPTIONAL; failures there will be logged but will not block the UI.
    """
    now = datetime.datetime.now()
    lead_id = f"H{now.strftime('%Y%m%d%H%M%S%f')}"

    # 1) Build Part-B CSVs for this user
    build_partb_files_from_payload(payload, lead_id)

    def run_phase(label: str, cmd: list[str], required: bool = True):
        """
        Helper to run each phase with nice logging.
        If required=True and the script fails → re-raise to abort the pipeline.
        If required=False → just log the failure and continue.
        """
        print(f"[PIPELINE] Starting {label}: {' '.join(cmd)}")
        try:
            subprocess.run(cmd, cwd=PROJECT_ROOT, check=True)
            print(f"[PIPELINE] Finished {label}")
        except subprocess.CalledProcessError as e:
            print(
                f"[PIPELINE] {label} FAILED with return code {e.returncode}. "
                f"Cmd={cmd}"
            )
            if required:
                raise

    # ---- REQUIRED for graph ----
    run_phase("Phase 2 (features)", ["python", "run_phase2_build_features.py"], required=True)
    run_phase("Phase 2.5 (snapshot)", ["python", "run_phase2p5.py"], required=True)
    run_phase("Phase 3 (household results)", ["python", "run_phase3.py"], required=True)
    run_phase("Phase 4 (Monte-Carlo)", ["python", "monte_carlo.py"], required=True)

    # ---- OPTIONAL (do not block UI if they fail) ----
    run_phase("Phase 5 (KPIs)", ["python", "phase5_kpis.py"], required=False)
    run_phase(
    "Phase 6 (validation & backtests)",
    ["python", os.path.join("partA", "phase6_validation.py")],
    required=False,)
    
    return lead_id

# --------------------- SUBMIT ROUTE (LIKE YOUR QUIZ EXAMPLE) ----------------------

@app.route("/index/submit", methods=["POST"])
def index_submit():
    """
    Main submit handler:
    - receives JSON payload
    - saves to DB
    - runs pipeline
    - stores lead_id in session
    - returns JSON with redirect (quiz style)
    """
    try:
        payload = request.get_json(force=True)
    except Exception:
        return jsonify({"status": "error", "message": "Invalid JSON"}), 400

    try:
        user_id = save_user_payload(payload)

        # Run pipeline NOW so dashboard has fresh outputs
        lead_id = run_full_pipeline_for_one_user(payload)

        # Store both in session
        session["last_user_id"] = user_id
        session["last_lead_id"] = lead_id

        # Return redirect response
        return jsonify({"status": "ok", "redirect": "/dashboard", "lead_id": lead_id})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# --------------------- PIPELINE ROUTE (RUN PHASE 1–6 FOR ONE USER) ----------------------

@app.route("/api/run_pipeline", methods=["POST"])
def api_run_pipeline():
    """
    Takes the SAME JSON payload as index_submit, runs Phase 2–6 for ONE user,
    and returns the lead_id used for that run.

    Frontend can call this after /index/submit (or instead of it, if you prefer).
    """
    try:
        payload = request.get_json(force=True)
    except Exception:
        return jsonify({"status": "error", "message": "Invalid JSON"}), 400

    try:
        lead_id = run_full_pipeline_for_one_user(payload)
    except subprocess.CalledProcessError as e:
        # If any phase script fails, surface the error
        return jsonify(
            {
                "status": "error",
                "message": f"Pipeline script failed: {e}",
            }
        ), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

    # Optionally remember this in session if you want to fetch outputs later
    session["last_lead_id"] = lead_id

    return jsonify(
        {
            "status": "ok",
            "lead_id": lead_id,
            "message": "Phase 2–6 pipeline completed for this user.",
        }
    )

@app.route("/api/dashboard_data", methods=["GET"])
def api_dashboard_data():
    """
    Return per-scenario time series for the chart.
    Source: Phase 4 Monte-Carlo household paths.
    """
    import pandas as pd
    import os

    lead_id = request.args.get("lead_id", "").strip()
    if not lead_id:
        # new: fall back to session
        lead_id = str(session.get("last_lead_id", "")).strip()

    if not lead_id:
        return jsonify({"status": "error", "message": "Missing lead_id"}), 400

    # Use the same DATAI as the rest of the pipeline
    paths_csv = os.path.join(DATAI, "phase4_mc_household_paths.csv")

    if not os.path.exists(paths_csv):
        print(f"[DASHBOARD] No Phase 4 paths file found at {paths_csv}")
        return jsonify({"status": "ok", "scenarios": []})

    df = pd.read_csv(paths_csv)

    # Filter for the selected household
    df = df[df["lead_id"].astype(str) == str(lead_id)]

    if df.empty:
        print(f"[DASHBOARD] No rows in Phase 4 paths for lead_id={lead_id}")
        return jsonify({"status": "ok", "scenarios": []})

    # Create liquidity_runway alias
    if "liquidity_ratio" in df.columns:
        df["liquidity_runway"] = df["liquidity_ratio"]
    elif "liquidity_runway_months" in df.columns:
        df["liquidity_runway"] = df["liquidity_runway_months"]
    else:
        df["liquidity_runway"] = 0

    # Ensure numeric
    num_cols = ["net_assets", "bank_savings", "liquidity_runway"]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)

    grouped = (
        df.groupby(["scenario", "scenario_name", "month_index"], as_index=False)
          .agg({
              "net_assets": "median",
              "bank_savings": "median",
              "liquidity_runway": "median"
          })
    )

    scenarios = []
    for (s, sname), g in grouped.groupby(["scenario", "scenario_name"]):
        g = g.sort_values("month_index")

        scenarios.append({
            "scenario": s,
            "scenario_name": sname,
            "months": g["month_index"].tolist(),
            "net_assets": g["net_assets"].tolist(),
            "bank_savings": g["bank_savings"].tolist(),
            "liquidity_runway": g["liquidity_runway"].tolist(),
        })

    print(f"[DASHBOARD] Returning {len(scenarios)} scenarios for lead_id={lead_id}")
    return jsonify({"status": "ok", "scenarios": scenarios})

# --------------------- MAIN ----------------------

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
