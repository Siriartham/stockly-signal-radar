import json
import requests
import pandas as pd
import streamlit as st
from urllib.parse import quote

# Point this to your FastAPI backend
API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Signal Radar | GTM", page_icon="📡", layout="wide")

# ---------- Custom CSS for a premium look ----------
st.markdown("""
<style>
    /* Make the table headers look cleaner */
    th {
        background-color: #1e1e1e !important;
        color: #ffffff !important;
        font-weight: 600 !important;
    }
    /* Subtle hover effect for table rows */
    tr:hover {
        background-color: #2a2a2a !important;
    }
    /* Style the metric cards */
    div[data-testid="metric-container"] {
        background-color: #1e1e1e;
        border: 1px solid #333;
        padding: 15px;
        border-radius: 8px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

# ---------- helpers ----------
TIER_COLOR = {"Hot": "#d62728", "Warm": "#ff7f0e", "Watch": "#7f7f7f"}

# Hardcoded outreach angles for the top demo companies
OUTREACH_ANGLES = {
    "Anduril Industries": "Saw your planners are manually escalating material shortages and expediting to protect build schedules. Stockly replaces that manual chase with live shortage alerts.",
    "RE:BUILD": "Your supply team is intervening directly on critical shortages and expedite costs. We can surface those shortages hours earlier across your ERP.",
    "Fictiv": "Your SIOP cycle already measures inventory turns. Stockly keeps safety stock and reorder points in sync so you hit those turns without stockouts.",
    "Figure": "Noticed you're hiring for material planning to support NPI builds. We help teams like yours replace spreadsheets with live clear-to-build dashboards."
}

def tier_badge(tier: str) -> str:
    color = TIER_COLOR.get(tier, "#888")
    return (
        f"<span style='background:{color};color:white;padding:4px 12px;"
        f"border-radius:16px;font-weight:600;font-size:12px;letter-spacing:0.5px'>{tier.upper()}</span>"
    )

def highlight_quote(quote: str) -> str:
    # Premium dark quote box
    return (
        f"<div style='background-color: #1e1e1e; color: #e0e0e0; "
        f"border-left: 4px solid #00b4d8; padding: 16px 20px; margin: 10px 0; "
        f"font-style: italic; border-radius: 6px; font-size: 15px; line-height: 1.5; "
        f"box-shadow: 0 2px 4px rgba(0,0,0,0.2);'>"
        f"“{quote}”</div>"
    )

@st.cache_data(ttl=60)
def fetch_companies():
    r = requests.get(f"{API}/companies?limit=50", timeout=10)
    r.raise_for_status()
    return r.json()["companies"]

@st.cache_data(ttl=60)
def fetch_detail(name: str):
    safe_name = quote(name, safe='')
    r = requests.get(f"{API}/companies/{safe_name}", timeout=10)
    r.raise_for_status()
    return r.json()

# ---------- header ----------
col_logo, col_title = st.columns([1, 10])
with col_logo:
    st.write("# 📡")
with col_title:
    st.title("Signal Radar")
    st.caption("GTM buying-signal detector for manufacturing. Evidence is quoted verbatim from public job postings.")

st.divider()

# ---------- load data ----------
try:
    companies = fetch_companies()
except Exception as e:
    st.error(f"Cannot reach API at {API}. Start it with: `uvicorn api.main:app --port 8000`\n\n{e}")
    st.stop()

# ---------- Sidebar Filters ----------
with st.sidebar:
    st.header("Filters")
    tier_filter = st.selectbox("Select Tier", ["All", "Hot", "Warm", "Watch"])
    
    st.divider()
    st.markdown("### System Status")
    st.success("API Connected 🟢")
    st.caption("Data source: Greenhouse Job Boards & SEC EDGAR")

if tier_filter != "All":
    companies = [c for c in companies if c["tier"] == tier_filter]

# ---------- Split Layout: Table on Left, Drill-down on Right ----------
left_col, right_col = st.columns([2.5, 1])

with left_col:
    st.subheader(f"Ranked Leads ({len(companies)})")

    rows = []
    for c in companies:
        rows.append({
            "Rank": c["rank"],
            "Company": c["company_name"],
            "Tier": c["tier"],
            "Score": c["score"],
            "Signals": c["signal_count"],
            "Top Signal": c["top_signals"][0] if c["top_signals"] else "",
        })
    df = pd.DataFrame(rows)

    # Color the Tier column in the table
    def color_tier(val):
        color = TIER_COLOR.get(val, "#888")
        return f'color: {color}; font-weight: bold;'
    
    # Color the Score column
    def color_score(val):
        if val > 30: return 'color: #ff4b4b; font-weight: bold;'
        if val > 15: return 'color: #ffa421; font-weight: bold;'
        return 'color: #ffffff;'

    styled_df = df.style.map(color_tier, subset=['Tier']).map(color_score, subset=['Score']).format({"Score": "{:.2f}"})

    st.dataframe(
        styled_df,
        use_container_width=True,
        hide_index=True,
        height=400,
        column_config={
            "Tier": st.column_config.TextColumn(width="small"),
            "Top Signal": st.column_config.TextColumn(width="medium"),
        }
    )

with right_col:
    st.subheader("Select a Lead")
    names = [c["company_name"] for c in companies]
    
    if not names:
        st.info("No companies match the filter.")
        st.stop()

    selected = st.selectbox("Pick a company", names, label_visibility="collapsed")

    try:
        detail = fetch_detail(selected)
    except Exception as e:
        st.error(f"Failed to load detail: {e}")
        st.stop()

    # Mini Metric Card
    st.markdown(
        f"<div style='background-color:#1e1e1e; padding:15px; border-radius:8px; border:1px solid #333; margin-bottom:15px;'>"
        f"<h3 style='margin:0;'>{detail['company_name']}</h3>"
        f"<p style='color:#888; margin:5px 0;'>{detail.get('location','')}</p>"
        f"<div style='margin-top:10px;'>{tier_badge(detail['tier'])}"
        f"<span style='margin-left:10px; font-size:20px; font-weight:bold; color:#fff;'>Score: {detail['score']:.2f}</span></div>"
        f"</div>", 
        unsafe_allow_html=True
    )

    # Score breakdown
    bd = detail.get("score_breakdown", {})
    if bd:
        with st.expander("Why this score?", expanded=False):
            st.write(f"**Base points:** {bd.get('base_contributions', 0)}")
            st.write(f"**Breadth bonus:** {bd.get('breadth_bonus', 0)}")
            st.write(f"**Source diversity:** {bd.get('source_diversity_bonus', 0)}")

st.divider()

# ---------- Bottom Section: Full Evidence & Outreach ----------
st.subheader(f"Evidence & Outreach: {detail['company_name']}")

# Outreach Angle
angle = OUTREACH_ANGLES.get(detail["company_name"])
if angle:
    st.info(f"💡 **Suggested Outreach Angle:** {angle}")

# Signal Cards
st.markdown("### Proof (Verbatim Quotes)")
for s in detail["signals"]:
    match_badge = "🟢 Direct" if s["match_type"] == "direct" else "🟡 Indirect"
    
    with st.container(border=True):
        # Top row: Signal Name, Strength, Match Type
        top = st.columns([3, 1, 1])
        top[0].markdown(f"**Signal:** `{s['signal_id']}`")
        top[1].markdown(f"**Strength:** `{s['strength']}`")
        top[2].markdown(f"**Match:** {match_badge}")
        
        # The Quote
        st.markdown(highlight_quote(s["evidence_quote"]), unsafe_allow_html=True)
        
        # Bottom row: Metadata
        meta = st.columns([1, 1, 1, 1])
        meta[0].caption(f"Confidence: {s['confidence']}")
        meta[1].caption(f"Date: {s['published_at']}")
        if s.get("source_url"):
            meta[2].markdown(f"🔗 [Source Link]({s['source_url']})")

# ---------- footer ----------
st.divider()
st.caption("Signal Radar · Evidence-first · Public data only · Built for Stockly")