import json
import math
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
import numpy as np
import streamlit as st

st.set_page_config(page_title="Team Lucas | MKT-2 Stage 2 Business Dashboard", layout="wide")

TEAM_ID = "Team Lucas"
COURSE = "Precalculus"
PATHWAY_ID = "MKT-2"
DEFAULT_LEVEL = "Advanced"

def d_money(val) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def init_state():
    if "state" not in st.session_state:
        st.session_state.state = {
            "team_id": TEAM_ID,
            "course": COURSE,
            "pathway_id": PATHWAY_ID,
            "selected_level": DEFAULT_LEVEL,
            "snapshot_id": "SNAP-001",
            "state_version": 1,
            "simulation_date": "2027-01-31",
            "base_period": "monthly",
            "working_days": 20,
            "currency": "USD",
            "inputs": {
                "base_price": 250.0,
                "D0": 12,
                "staff_hours": 80.0,
                "hours_per_unit": 8.0,
                "opening_cash": 4000.0,
                "owner_contribution": 6500.0,
                "equipment_assets": 1500.0,
                "pre_opening_expense": 1000.0,
                "client_media_budget": 0.0,
                "revision_hours_per_package": 0.0,
                "extra_revision_hourly_cost": 5.0,
                "variable_lines": {
                    "designer_labor": 40.0,
                    "licensed_assets": 10.0,
                    "printing_delivery": 20.0,
                    "quality_revision_allowance": 10.0,
                },
                "fixed_lines": {
                    "software": 250.0,
                    "workspace": 300.0,
                    "admin": 200.0,
                    "hosting": 150.0,
                },
            },
            "cash": 4000.0,
            "ledger": [],
            "processed_run_ids": [],
            "campaigns": [],
            "processed_campaign_ids": [],
            "decisions": [],
        }

def compute_derived_capacity(staff_hours: float, hours_per_unit: float, rev_hours: float) -> int:
    denom = hours_per_unit + rev_hours
    if denom <= 0:
        return 0
    return math.floor(staff_hours / denom)

def compute_variable_per_unit(vlines: dict, rev_hours: float, extra_rev_cost: float) -> Decimal:
    base_v = sum(d_money(v) for v in vlines.values())
    extra_v = d_money(Decimal(str(rev_hours)) * Decimal(str(extra_rev_cost)))
    return base_v + extra_v

def compute_fixed_monthly(flines: dict) -> Decimal:
    return sum(d_money(v) for v in flines.values())

def run_month_step(state: dict, run_id: str, month_str: str, requested: int, ad_cost: float, capacity_override=None):
    if run_id in state["processed_run_ids"]:
        return False, f"Duplicate run_id '{run_id}' rejected; no duplicate transaction created."

    inp = state["inputs"]
    price = d_money(inp["base_price"])
    v_unit = compute_variable_per_unit(inp["variable_lines"], inp["revision_hours_per_package"], inp["extra_revision_hourly_cost"])
    f_month = compute_fixed_monthly(inp["fixed_lines"])
    ad = d_money(ad_cost)

    if capacity_override is not None:
        cap = int(capacity_override)
        mode_label = "fixture_override"
    else:
        cap = compute_derived_capacity(inp["staff_hours"], inp["hours_per_unit"], inp["revision_hours_per_package"])
        mode_label = "normal_derived"

    sold = min(int(requested), cap)
    lost_demand = max(0, int(requested) - sold)

    revenue = d_money(price * Decimal(sold))
    var_expense = d_money(v_unit * Decimal(sold))
    total_expense = d_money(var_expense + f_month + ad)
    profit = d_money(revenue - total_expense)

    opening_cash = d_money(state["cash"])
    closing_cash = d_money(opening_cash + profit)

    entry = {
        "run_id": run_id,
        "date": f"{month_str}-28" if month_str.endswith("-02") else f"{month_str}-30",
        "month": month_str,
        "mode": mode_label,
        "requested": int(requested),
        "capacity": cap,
        "sold": sold,
        "lost_demand": lost_demand,
        "unit_price": float(price),
        "variable_per_unit": float(v_unit),
        "revenue": float(revenue),
        "variable_expense": float(var_expense),
        "fixed_expense": float(f_month),
        "marketing_expense": float(ad),
        "total_expense": float(total_expense),
        "profit": float(profit),
        "opening_cash": float(opening_cash),
        "closing_cash": float(closing_cash),
        "state_version": state["state_version"],
    }

    state["ledger"].append(entry)
    state["processed_run_ids"].append(run_id)
    state["cash"] = float(closing_cash)
    state["state_version"] += 1
    state["snapshot_id"] = f"SNAP-{state['state_version']:03d}"
    return True, f"Recorded {month_str} (sold={sold}, profit=${profit}, closing_cash=${closing_cash})."

def launch_campaign(state: dict, campaign: dict):
    cid = campaign["campaign_id"]
    if cid in state["processed_campaign_ids"]:
        return False, f"Duplicate campaign_id '{cid}' rejected; campaign expense already logged once."
    cost = d_money(campaign["total_cost"])
    if d_money(state["cash"]) < cost:
        return False, f"Insufficient cash (${state['cash']:.2f}) to approve ${cost} campaign."

    opening_cash = d_money(state["cash"])
    closing_cash = d_money(opening_cash - cost)
    campaign["status"] = "approved_launched_simulated"
    campaign["state_version"] = state["state_version"]
    state["campaigns"].append(campaign)
    state["processed_campaign_ids"].append(cid)

    # Record standalone marketing expense in ledger without inventing sales
    entry = {
        "run_id": f"MKT-{cid}",
        "date": campaign["campaign_date"],
        "month": campaign["campaign_date"][:7],
        "mode": "marketing_campaign",
        "requested": 0,
        "capacity": compute_derived_capacity(state["inputs"]["staff_hours"], state["inputs"]["hours_per_unit"], state["inputs"]["revision_hours_per_package"]),
        "sold": 0,
        "lost_demand": 0,
        "unit_price": float(state["inputs"]["base_price"]),
        "variable_per_unit": 0.0,
        "revenue": 0.0,
        "variable_expense": 0.0,
        "fixed_expense": 0.0,
        "marketing_expense": float(cost),
        "total_expense": float(cost),
        "profit": float(-cost),
        "opening_cash": float(opening_cash),
        "closing_cash": float(closing_cash),
        "state_version": state["state_version"],
    }
    state["ledger"].append(entry)
    state["cash"] = float(closing_cash)
    state["state_version"] += 1
    state["snapshot_id"] = f"SNAP-{state['state_version']:03d}"
    return True, f"Campaign '{cid}' approved and ${cost} expense recorded once."

def validate_import_snapshot(payload: dict, expected_team: str, current_version: int):
    required = ["team_id", "course", "pathway_id", "snapshot_id", "state_version", "inputs", "cash", "ledger"]
    for k in required:
        if k not in payload:
            return False, f"Missing required field: {k}"
    if payload["team_id"] != expected_team:
        return False, f"Team mismatch: expected '{expected_team}', got '{payload['team_id']}'."
    if int(payload["state_version"]) < current_version:
        return False, f"Stale snapshot rejected: imported v{payload['state_version']} < current v{current_version}."
    if float(payload["cash"]) < 0:
        return False, "Invalid negative cash balance."
    return True, "Snapshot validated and loaded."

init_state()
S = st.session_state.state

st.title("Career Venture Lab — Stage 2 Business Dashboard")
st.caption(f"Team: **{S['team_id']}** | Course: **{S['course']}** | Pathway: **{S['pathway_id']} (Local-Business Marketing Agency)** | Version: **v{S['state_version']}** | Snapshot: **{S['snapshot_id']}**")

tabs = st.tabs([
    "Overview & Simulation",
    "Inputs & Cost Lines",
    "Precalculus Math Panel",
    "Report Center",
    "Marketing Studio",
    "Decision Memos",
    "Ledger & Save/Load"
])

with tabs[0]:
    inp = S["inputs"]
    cap = compute_derived_capacity(inp["staff_hours"], inp["hours_per_unit"], inp["revision_hours_per_package"])
    v_unit = compute_variable_per_unit(inp["variable_lines"], inp["revision_hours_per_package"], inp["extra_revision_hourly_cost"])
    f_month = compute_fixed_monthly(inp["fixed_lines"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Current Cash", f"${S['cash']:,.2f}")
    c2.metric("Derived Monthly Capacity", f"{cap} packages")
    c3.metric("Unit Price / Variable Cost", f"${inp['base_price']:.0f} / ${float(v_unit):.0f}")
    c4.metric("Monthly Fixed Cost", f"${float(f_month):,.2f}")

    st.subheader("Run Single Monthly Simulation Step (Normal Derived Mode)")
    with st.form("sim_step_form"):
        col1, col2, col3, col4 = st.columns(4)
        run_id = col1.text_input("Unique Run ID", value=f"RUN-{S['state_version']:03d}")
        month_str = col2.text_input("Month (YYYY-MM)", value="2027-01")
        req_units = col3.number_input("Requested Packages", min_value=0, value=int(inp["D0"]), step=1)
        ad_spend = col4.number_input("Approved Agency Ad Spend ($)", min_value=0.0, value=0.0, step=10.0)
        submitted = st.form_submit_button("Approve & Advance Simulation")
        if submitted:
            ok, msg = run_month_step(S, run_id.strip(), month_str.strip(), int(req_units), float(ad_spend), capacity_override=None)
            (st.success if ok else st.error)(msg)
            st.rerun()

with tabs[1]:
    st.subheader("Editable Business & Cost Assumptions (Teaching Defaults)")
    inp = S["inputs"]
    colA, colB = st.columns(2)
    with colA:
        inp["base_price"] = st.number_input("Base Price per Campaign Package ($)", min_value=1.0, value=float(inp["base_price"]), step=5.0)
        inp["D0"] = st.number_input("Baseline Monthly Demand D0 (packages)", min_value=0, value=int(inp["D0"]), step=1)
        inp["staff_hours"] = st.number_input("Staff Hours / Month", min_value=0.0, value=float(inp["staff_hours"]), step=5.0)
        inp["hours_per_unit"] = st.number_input("Base Hours / Package", min_value=0.5, value=float(inp["hours_per_unit"]), step=0.5)
        inp["revision_hours_per_package"] = st.number_input("Extra Revision Hours / Package", min_value=0.0, value=float(inp["revision_hours_per_package"]), step=0.5)
        inp["extra_revision_hourly_cost"] = st.number_input("Extra Revision Hourly Cost ($/hr)", min_value=0.0, value=float(inp["extra_revision_hourly_cost"]), step=1.0)
    with colB:
        st.markdown("**Variable Cost Lines ($ / delivered package)**")
        for k in inp["variable_lines"]:
            inp["variable_lines"][k] = st.number_input(f"Variable: {k}", min_value=0.0, value=float(inp["variable_lines"][k]), step=1.0)
        st.markdown("**Fixed Monthly Cost Lines ($ / month)**")
        for k in inp["fixed_lines"]:
            inp["fixed_lines"][k] = st.number_input(f"Fixed: {k}", min_value=0.0, value=float(inp["fixed_lines"][k]), step=10.0)

with tabs[2]:
    st.subheader("Precalculus Math Skills & Challenge Level Panel")
    S["selected_level"] = st.selectbox("Teacher-Approved Challenge Level", ["Foundation", "Applied", "Advanced"], index=["Foundation", "Applied", "Advanced"].index(S["selected_level"]))
    inp = S["inputs"]
    p0 = float(inp["base_price"])
    D0 = float(inp["D0"])
    cap = compute_derived_capacity(inp["staff_hours"], inp["hours_per_unit"], inp["revision_hours_per_package"])
    v = float(compute_variable_per_unit(inp["variable_lines"], inp["revision_hours_per_package"], inp["extra_revision_hourly_cost"]))
    F = float(compute_fixed_monthly(inp["fixed_lines"]))

    st.info(f"**Course:** Precalculus | **Pathway:** MKT-2 | **Active Level:** {S['selected_level']} | **Capacity:** {cap} packages/month")

    if S["selected_level"] == "Foundation":
        st.markdown("**Skill:** Average Cost as a Rational Function $A(s) = \frac{F}{s} + v$ on practical domain $0 < s \le \text{capacity}$.")
        st.markdown(f"- **Equation:** $A(s) = \frac{{{F:.0f}}}{{s}} + {v:.0f}$ for $0 < s \le {cap}$ (at $s=0$, $A(0)$ is **undefined**; vertical asymptote at $s=0$, horizontal asymptote at $y = {v:.0f}$).")
        if cap > 0:
            s_vals = np.arange(1, cap + 1)
            df_avg = pd.DataFrame({"Completed Packages (s)": s_vals, "Total Cost C(s) ($)": F + v * s_vals, "Average Cost A(s) ($/pkg)": np.round(F / s_vals + v, 2)})
            st.line_chart(df_avg.set_index("Completed Packages (s)")["Average Cost A(s) ($/pkg)"])
            st.dataframe(df_avg, use_container_width=True)

    elif S["selected_level"] == "Applied":
        st.markdown("**Skill:** Function Composition with Capacity Constraint on $0 \le p \le 2p_0$.")
        st.markdown(f"- **Demand:** $q(p) = \max(0, 2D_0 - \frac{{D_0}}{{p_0}}p) = \max(0, {2*D0:.0f} - {D0/p0:.4f}p)$")
        st.markdown(f"- **Completed Sales:** $s(p) = \min({cap}, q(p))$ | **Composed Profit:** $P(p) = p \cdot s(p) - ({F:.0f} + {v:.0f} \cdot s(p))$")
        bp = p0 * (2.0 - cap / D0) if D0 > 0 else 0
        st.markdown(f"- **Capacity Breakpoint Price:** $p = {bp:.2f}$ (for $p < {bp:.2f}$, sales are capped at {cap} packages).")
        prices = np.linspace(0, 2 * p0, 50)
        q_raw = np.maximum(0, 2 * D0 - (D0 / p0) * prices)
        s_cont = np.minimum(cap, q_raw)
        prof_cont = prices * s_cont - (F + v * s_cont)
        df_comp = pd.DataFrame({"Price ($)": np.round(prices, 2), "Raw Demand q(p)": np.round(q_raw, 2), "Continuous Sales s(p)": np.round(s_cont, 2), "Continuous Profit ($)": np.round(prof_cont, 2)})
        st.line_chart(df_comp.set_index("Price ($)")["Continuous Profit ($)"])
        st.dataframe(df_comp.iloc[::5], use_container_width=True)

    else:
        st.markdown("**Skill (Advanced):** Periodic Trigonometric Seasonal Demand Model + Capacity Clipping.")
        st.markdown(f"- **Seasonal Demand Equation:** $D(t) = D_0 \left(1 + 0.20 \sin\left(\frac{{2\pi(t-1)}}{{12}}\right)\right)$ for month index $t = 1 \dots 12$ (period 12 months, peak at $t=4$ where $D(4) = 1.2 D_0 = {1.2*D0:.1f}$, trough at $t=10$ where $D(10) = 0.8 D_0 = {0.8*D0:.1f}$).")
        st.markdown(f"- **Realized Sales:** $s(t) = \min(\text{{capacity}}, \lfloor D(t) \rfloor)$ with capacity $= {cap}$ packages/month.")
        months = np.arange(1, 13)
        d_t = D0 * (1.0 + 0.20 * np.sin(2 * np.pi * (months - 1) / 12.0))
        s_realized = np.minimum(cap, np.floor(d_t))
        df_seas = pd.DataFrame({
            "Month Index (t)": months,
            "Modeled Seasonal Demand D(t)": np.round(d_t, 2),
            "Capacity Limit": cap,
            "Realized Integer Sales s(t)": s_realized.astype(int),
            "Projected Profit ($)": np.round(s_realized * p0 - (F + v * s_realized), 2),
        })
        st.line_chart(df_seas.set_index("Month Index (t)")[["Modeled Seasonal Demand D(t)", "Realized Integer Sales s(t)"]])
        st.dataframe(df_seas, use_container_width=True)
        st.caption("Assumed fictional seasonality; projection rows are kept strictly separate from the actual ledger.")

with tabs[3]:
    st.subheader("Report Center (Read-Only From Approved Ledger)")
    st.caption(f"Team: {S['team_id']} | Version: v{S['state_version']} | Snapshot: {S['snapshot_id']} | Reopening reports never creates transactions.")
    df_led = pd.DataFrame(S["ledger"]) if S["ledger"] else pd.DataFrame(columns=["month", "requested", "capacity", "sold", "lost_demand", "revenue", "variable_expense", "fixed_expense", "marketing_expense", "total_expense", "profit", "opening_cash", "closing_cash"])

    rep_choice = st.selectbox("Select Financial / Operational Report", [
        "1. Income Statement (Actual Ledger)",
        "2. Cash-Flow Report",
        "3. Sales & Operations Report (Capacity & Lost Demand)",
        "4. Simplified Balance Sheet (Reconciled)",
        "5. Forecast Scenarios (Downside 0.90x / Baseline 1.00x / Upside 1.10x)"
    ])

    inp = S["inputs"]
    tot_rev = float(df_led["revenue"].sum()) if len(df_led) else 0.0
    tot_var = float(df_led["variable_expense"].sum()) if len(df_led) else 0.0
    tot_fix = float(df_led["fixed_expense"].sum()) if len(df_led) else 0.0
    tot_mkt = float(df_led["marketing_expense"].sum()) if len(df_led) else 0.0
    net_prof = tot_rev - tot_var - tot_fix - tot_mkt

    if rep_choice.startswith("1."):
        margin_str = f"{(net_prof / tot_rev * 100):.1f}%" if tot_rev > 0 else "N/A (Zero Revenue)"
        inc_df = pd.DataFrame([
            {"Line Item": "Sales Revenue (Actual)", "Amount ($)": tot_rev},
            {"Line Item": "Less: Variable Cost of Services", "Amount ($)": -tot_var},
            {"Line Item": "Gross Profit", "Amount ($)": tot_rev - tot_var},
            {"Line Item": "Less: Monthly Fixed Operating Expenses", "Amount ($)": -tot_fix},
            {"Line Item": "Less: Own-Agency Marketing Expenses", "Amount ($)": -tot_mkt},
            {"Line Item": "Net Operating Result (Pre-Tax/Depr)", "Amount ($)": net_prof},
        ])
        st.dataframe(inc_df, use_container_width=True)
        st.write(f"**Net Operating Margin:** {margin_str} | *Excludes taxes, depreciation, and optional loans unless enabled.*")
        st.download_button("Export Income Statement CSV", inc_df.to_csv(index=False), file_name="income_statement.csv", mime="text/csv")

    elif rep_choice.startswith("2."):
        cf_df = pd.DataFrame([
            {"Cash Flow Line": "Post-Startup Opening Cash", "Amount ($)": inp["opening_cash"]},
            {"Cash Flow Line": "Operating Cash Inflows (Customer Sales)", "Amount ($)": tot_rev},
            {"Cash Flow Line": "Operating Cash Outflows (Variable + Fixed + Marketing)", "Amount ($)": -(tot_var + tot_fix + tot_mkt)},
            {"Cash Flow Line": "Closing Spendable Cash", "Amount ($)": S["cash"]},
        ])
        st.dataframe(cf_df, use_container_width=True)
        if S["cash"] < 800:
            st.warning("Finance Alert: Closing cash is below the $800 reserve threshold!")
        st.download_button("Export Cash Flow CSV", cf_df.to_csv(index=False), file_name="cash_flow_report.csv", mime="text/csv")

    elif rep_choice.startswith("3."):
        if len(df_led):
            ops_df = df_led[["month", "mode", "requested", "capacity", "sold", "lost_demand", "profit"]].copy()
            ops_df["utilization_pct"] = np.where(ops_df["capacity"] > 0, np.round(ops_df["sold"] / ops_df["capacity"] * 100, 1), 0.0)
            st.dataframe(ops_df, use_container_width=True)
            st.download_button("Export Sales & Operations CSV", ops_df.to_csv(index=False), file_name="sales_operations_report.csv", mime="text/csv")
        else:
            st.info("No completed simulation steps in the ledger yet.")

    elif rep_choice.startswith("4."):
        equip = float(inp["equipment_assets"])
        pre_open = float(inp["pre_opening_expense"])
        owner_eq = float(inp["owner_contribution"])
        ret_earn = -pre_open + net_prof
        bs_df = pd.DataFrame([
            {"Category": "Asset", "Account": "Cash", "Amount ($)": S["cash"]},
            {"Category": "Asset", "Account": "Equipment Assets (Gross)", "Amount ($)": equip},
            {"Category": "Total Assets", "Account": "Assets = Cash + Equipment", "Amount ($)": S["cash"] + equip},
            {"Category": "Liability", "Account": "Simulated Loans / Client Pass-Through", "Amount ($)": 0.0},
            {"Category": "Equity", "Account": "Owner Contribution", "Amount ($)": owner_eq},
            {"Category": "Equity", "Account": "Retained Earnings (-Pre-Opening + Net Profit)", "Amount ($)": ret_earn},
            {"Category": "Total Liab + Equity", "Account": "Liabilities + Equity", "Amount ($)": owner_eq + ret_earn},
        ])
        st.dataframe(bs_df, use_container_width=True)
        st.download_button("Export Balance Sheet CSV", bs_df.to_csv(index=False), file_name="balance_sheet.csv", mime="text/csv")

    else:
        cap = compute_derived_capacity(inp["staff_hours"], inp["hours_per_unit"], inp["revision_hours_per_package"])
        v = float(compute_variable_per_unit(inp["variable_lines"], inp["revision_hours_per_package"], inp["extra_revision_hourly_cost"]))
        F = float(compute_fixed_monthly(inp["fixed_lines"]))
        p0 = float(inp["base_price"])
        D0 = float(inp["D0"])
        rows = []
        for label, mult in [("Downside (0.90x)", 0.90), ("Baseline (1.00x)", 1.00), ("Upside (1.10x)", 1.10)]:
            req_m = math.floor(D0 * mult)
            sold_m = min(req_m, cap)
            rev_m = sold_m * p0
            prof_m = rev_m - (sold_m * v + F)
            rows.append({"Scenario (Projected)": label, "Multiplier": mult, "Modeled Demand": req_m, "Capacity": cap, "Projected Sold": sold_m, "Projected Revenue ($)": rev_m, "Projected Profit ($)": prof_m})
        scen_df = pd.DataFrame(rows)
        st.dataframe(scen_df, use_container_width=True)
        st.caption("Projected scenarios only; kept separate from the actual ledger.")

with tabs[4]:
    st.subheader("Costed Marketing Studio (Own-Agency Promotion)")
    st.caption("Offerings: Flyer design package | Social campaign package | Event promotion package. No automatic sales lift; no external publishing.")
    with st.form("marketing_form"):
        c1, c2, c3 = st.columns(3)
        cid = c1.text_input("Unique Campaign ID", value=f"CAMP-{len(S['campaigns'])+1:03d}")
        offering = c2.selectbox("Target Offering", ["Flyer design package", "Social campaign package", "Event promotion package"])
        channel = c3.selectbox("Channel", ["Printed Local Flyer", "Local Business Email", "Social Post", "Community Event"])

        c4, c5, c6 = st.columns(3)
        cdate = c4.text_input("Campaign Date (YYYY-MM-DD)", value="2027-02-15")
        audience = c5.text_input("Target Audience", value="Local independent cafes and retail shops")
        approved_claim = c6.text_input("Truthful Approved Claim", value="Custom local flyer & social launch package starting at $250")

        st.markdown("**Itemized Campaign Cost Breakdown ($)**")
        b1, b2, b3, b4, b5 = st.columns(5)
        d_hrs = b1.number_input("Design Hours", min_value=0.0, value=2.0, step=0.5)
        d_rate = b2.number_input("Hourly Rate ($)", min_value=0.0, value=20.0, step=5.0)
        assets_cost = b3.number_input("Licensed Assets ($)", min_value=0.0, value=10.0, step=5.0)
        print_qty = b4.number_input("Print Qty", min_value=0, value=100, step=25)
        print_unit = b5.number_input("Print Unit Cost ($)", min_value=0.0, value=0.25, step=0.05)

        b6, b7, b8 = st.columns(3)
        dist_cost = b6.number_input("Distribution ($)", min_value=0.0, value=10.0, step=5.0)
        place_cost = b7.number_input("Ad Placement ($)", min_value=0.0, value=15.0, step=5.0)
        est_conv = b8.number_input("Observed Conversions (0 until measured)", min_value=0, value=0, step=1)

        ad_copy = st.text_area("Draft Copy (Human Review Required Before Approval)", value=f"Grow your neighborhood foot traffic with Team Lucas Marketing! {approved_claim}. Contact: teamlucas@example.edu (Fictional Simulation).")
        approve_camp = st.form_submit_button("Approve & Record Single Campaign Expense")
        if approve_camp:
            tot_cost = float(d_money(d_hrs * d_rate + assets_cost + print_qty * print_unit + dist_cost + place_cost))
            cac = f"${tot_cost / est_conv:.2f}" if est_conv > 0 else "N/A"
            camp_record = {
                "campaign_id": cid.strip(),
                "offering": offering,
                "channel": channel,
                "campaign_date": cdate.strip(),
                "audience": audience,
                "approved_claim": approved_claim,
                "total_cost": tot_cost,
                "conversions": int(est_conv),
                "cac": cac,
                "copy": ad_copy,
            }
            ok, msg = launch_campaign(S, camp_record)
            (st.success if ok else st.error)(msg)
            st.rerun()

    if S["campaigns"]:
        st.markdown("**Approved Campaigns (CAC shows N/A when conversions = 0)**")
        st.dataframe(pd.DataFrame(S["campaigns"])[["campaign_id", "offering", "channel", "campaign_date", "total_cost", "conversions", "cac", "status"]], use_container_width=True)

with tabs[5]:
    st.subheader("Decision Memo Log (Required After Every Business Round)")
    with st.form("memo_form"):
        m1, m2 = st.columns(2)
        round_lbl = m1.text_input("Decision Round", value=f"Round {len(S['decisions'])+1}")
        reports_cited = m2.multiselect("Cited Reports (Minimum 2)", ["Income Statement", "Cash-Flow Report", "Sales & Operations Report", "Simplified Balance Sheet", "Forecast Scenarios"], default=["Income Statement", "Cash-Flow Report"])
        question = st.text_input("Decision Question", value="Should we maintain $250/package or raise price to $275 under our 10-package capacity limit?")
        alternatives = st.text_area("Baseline vs. Two Alternatives", value="Baseline: Keep $250 (10 sold, $800 profit). Alt A: Raise price to $275 (q(275)=10.8 -> 10 sold, $1,050 profit). Alt B: Add 16 staff hours for 12 capacity at $250.")
        chosen = st.text_input("Chosen Action & Measurable Prediction", value="Approve Alt A ($275) for next month; predict 10 completed packages and $1,050 operating profit.")
        save_memo = st.form_submit_button("Save Decision Memo")
        if save_memo:
            if len(reports_cited) < 2:
                st.error("Handbook rule: cite at least TWO reports in your decision memo.")
            else:
                S["decisions"].append({
                    "round": round_lbl,
                    "snapshot_id": S["snapshot_id"],
                    "state_version": S["state_version"],
                    "reports_cited": ", ".join(reports_cited),
                    "question": question,
                    "alternatives": alternatives,
                    "chosen_action": chosen,
                })
                st.success("Decision memo saved to team record!")
                st.rerun()
    if S["decisions"]:
        st.dataframe(pd.DataFrame(S["decisions"]), use_container_width=True)

with tabs[6]:
    st.subheader("Persistent Event Ledger & Save / Load JSON")
    col_f1, col_f2 = st.columns(2)
    if col_f1.button("Reset to Post-Startup State ($4,000 Cash, v1)"):
        del st.session_state["state"]
        init_state()
        st.rerun()

    if col_f2.button("Replay MKT-2 Three-Month Fixture (Warning: Fixture Override Mode)"):
        del st.session_state["state"]
        init_state()
        S = st.session_state.state
        fixtures = [
            ("FIX-2027-01", "2027-01", 12, 10, 0.0),
            ("FIX-2027-02", "2027-02", 13, 10, 100.0),
            ("FIX-2027-03", "2027-03", 11, 7, 0.0),
        ]
        for rid, m, req, cap_ov, ad in fixtures:
            run_month_step(S, rid, m, req, ad, capacity_override=cap_ov)
        st.rerun()

    if S["ledger"]:
        df_led = pd.DataFrame(S["ledger"])
        st.dataframe(df_led, use_container_width=True)
        st.download_button("Export Ledger CSV", df_led.to_csv(index=False), file_name="team_lucas_mkt2_ledger.csv", mime="text/csv")

    snap_json = json.dumps(S, indent=2)
    st.download_button("Download Current Snapshot JSON", snap_json, file_name=f"team_lucas_{S['snapshot_id']}.json", mime="application/json")
    uploaded = st.file_uploader("Restore Snapshot JSON", type=["json"])
    if uploaded is not None:
        try:
            payload = json.load(uploaded)
            ok, msg = validate_import_snapshot(payload, S["team_id"], S["state_version"])
            if ok:
                st.session_state.state = payload
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
        except Exception as e:
            st.error(f"Invalid JSON file: {e}")
