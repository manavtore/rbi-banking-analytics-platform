"""
app.py — RBI Banking Analytics Platform Dashboard (Streamlit)
================================================================
A lightweight, code-first companion to the Power BI dashboard (see
/powerbi/POWERBI_GUIDE.md). Useful for local exploration, for reviewers who
don't have Power BI Desktop installed, or as a deployable web app (Streamlit
Community Cloud / any Python host).

Run:
    streamlit run dashboard/app.py

Data source: the processed CSVs produced by `python -m etl.pipeline`
(data/processed/*.csv). Run the pipeline first if these don't exist yet.
"""

from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"

st.set_page_config(page_title="RBI Banking Analytics Platform", layout="wide", page_icon="🏦")


@st.cache_data
def load_data():
    branch = pd.read_csv(DATA_DIR / "branch_master_clean.csv")
    deposits = pd.read_csv(DATA_DIR / "deposit_mart.csv", parse_dates=["report_month"])
    loans = pd.read_csv(DATA_DIR / "loan_mart.csv", parse_dates=["sanction_month"])
    npa = pd.read_csv(DATA_DIR / "npa_mart.csv")
    summary = pd.read_csv(DATA_DIR / "supervision_summary.csv")
    return branch, deposits, loans, npa, summary


if not (DATA_DIR / "deposit_mart.csv").exists():
    st.error(
        "Processed data not found. Run the ETL pipeline first:\n\n"
        "`python -m etl.pipeline`\n\n(from the project root, after generating "
        "sample data with `python data/generate_sample_data.py`)"
    )
    st.stop()

branch, deposits, loans, npa, summary = load_data()

st.title("🏦 RBI Banking Analytics Platform")
st.caption("Department of Supervision — Policy Analytics Dashboard  |  Synthetic demo data")

# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
st.sidebar.header("Filters")
states = st.sidebar.multiselect("State", sorted(branch["state"].dropna().unique()), default=None)
bank_types = st.sidebar.multiselect("Bank Type", sorted(branch["bank_type"].unique()), default=None)

dep_f = deposits.copy()
loan_f = loans.copy()
npa_f = npa.copy()
if states:
    dep_f = dep_f[dep_f["state"].isin(states)]
    loan_f = loan_f[loan_f["state"].isin(states)]
    npa_f = npa_f[npa_f["state"].isin(states)]
if bank_types:
    dep_f = dep_f[dep_f["bank_type"].isin(bank_types)]
    loan_f = loan_f[loan_f["bank_type"].isin(bank_types)]
    npa_f = npa_f[npa_f["bank_type"].isin(bank_types)]

# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------
latest_month = dep_f["report_month"].max()
latest_q = npa_f["quarter"].max() if len(npa_f) else None

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Deposits (latest month, ₹Cr)",
          f"{dep_f[dep_f['report_month'] == latest_month]['total_deposits_cr'].sum():,.0f}")
c2.metric("Total Loans Sanctioned (₹Lakh)", f"{loan_f['sanctioned_amount_lakh'].sum():,.0f}")
c3.metric("Avg Gross NPA % (latest qtr)",
          f"{npa_f[npa_f['quarter'] == latest_q]['gross_npa_pct'].mean():.2f}%" if latest_q else "N/A")
c4.metric("Branches in view", f"{dep_f['branch_id'].nunique():,}")

st.divider()

# ---------------------------------------------------------------------------
# Tabs mirroring the Power BI report pages
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs(["📈 Deposits", "💰 Loans & Priority Sector", "⚠️ Asset Quality (NPA)", "🔎 Drill-through Table"])

with tab1:
    st.subheader("Deposit Mobilisation Trend")
    trend = dep_f.groupby(["report_month", "bank_type"], as_index=False)["total_deposits_cr"].sum()
    fig = px.line(trend, x="report_month", y="total_deposits_cr", color="bank_type",
                   labels={"total_deposits_cr": "Total Deposits (₹ Cr)", "report_month": "Month"})
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("State-wise Deposits (latest month)")
    state_dep = (dep_f[dep_f["report_month"] == latest_month]
                 .groupby("state", as_index=False)["total_deposits_cr"].sum()
                 .sort_values("total_deposits_cr", ascending=False))
    fig2 = px.bar(state_dep, x="state", y="total_deposits_cr",
                   labels={"total_deposits_cr": "Total Deposits (₹ Cr)"})
    st.plotly_chart(fig2, use_container_width=True)

with tab2:
    st.subheader("Priority Sector Lending Share by Bank Type")
    psl = (loan_f.groupby("bank_type", as_index=False)
           .apply(lambda g: pd.Series({
               "priority_share_pct": 100 * g.loc[g["priority_sector_flag"], "sanctioned_amount_lakh"].sum()
               / g["sanctioned_amount_lakh"].sum()
           }), include_groups=False).reset_index())
    fig3 = px.bar(psl, x="bank_type", y="priority_share_pct",
                   labels={"priority_share_pct": "Priority Sector Share (%)"})
    fig3.add_hline(y=40, line_dash="dash", line_color="red",
                    annotation_text="RBI PSL benchmark (40%)")
    st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Sector-wise Lending Mix")
    sector_mix = loan_f.groupby("sector", as_index=False)["sanctioned_amount_lakh"].sum()
    fig4 = px.pie(sector_mix, names="sector", values="sanctioned_amount_lakh", hole=0.4)
    st.plotly_chart(fig4, use_container_width=True)

with tab3:
    st.subheader("Gross vs Net NPA % Trend by Bank Type")
    npa_trend = npa_f.groupby(["quarter", "bank_type"], as_index=False)["gross_npa_pct"].mean()
    fig5 = px.line(npa_trend, x="quarter", y="gross_npa_pct", color="bank_type", markers=True,
                    labels={"gross_npa_pct": "Avg Gross NPA %"})
    st.plotly_chart(fig5, use_container_width=True)

    st.subheader("High-Risk Branches (Gross NPA > 6%, latest quarter)")
    if latest_q:
        high_risk = npa_f[(npa_f["quarter"] == latest_q) & (npa_f["npa_risk_flag"] == "High Risk")]
        st.dataframe(
            high_risk[["branch_id", "bank_name", "bank_type", "state", "gross_npa_pct",
                       "net_npa_pct", "provision_coverage_ratio_pct"]]
            .sort_values("gross_npa_pct", ascending=False),
            use_container_width=True,
        )

with tab4:
    st.subheader("Bank Type × State Supervision Summary")
    filt_summary = summary.copy()
    if states:
        filt_summary = filt_summary[filt_summary["state"].isin(states)]
    if bank_types:
        filt_summary = filt_summary[filt_summary["bank_type"].isin(bank_types)]
    st.dataframe(filt_summary, use_container_width=True)
    st.download_button("Download filtered summary (CSV)", filt_summary.to_csv(index=False),
                        file_name="supervision_summary_filtered.csv")

st.divider()
st.caption("Synthetic demo data generated for portfolio purposes — not real RBI/bank data. "
           "See README.md for the full ETL + SQL + Power BI architecture.")
