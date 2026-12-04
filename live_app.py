import streamlit as st
import pandas as pd
from pathlib import Path

st.set_page_config(page_title="Signal Radar | GTM", page_icon="📡", layout="wide")

ROOT = Path(__file__).resolve().parent
SAMPLE_DIR = ROOT / "sample_run"

# ---------- Custom CSS ----------
st.markdown("""
<style>
    th { background-color: #1e1e1e !important; color: #ffffff !important; font-weight: 600 !important; }
    tr:hover { background-color: #2a2a2a !important; }
    div[data-testid="metric-container"] { background-color: #1e1e1e; border: 1px solid #333; padding: 15px; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

TIER_COLOR = {"Hot": "#d62728", "Warm": "#ff7f0e", "Watch": "#7f7f7f"}
OUTREACH_ANGLES = {
    "Anduril Industries": "Saw your planners are manually escalating material shortages and expediting to protect build schedules. Stockly replaces that manual chase with live shortage alerts.",
    "RE:BUILD": "Your supply team is intervening directly on critical shortages and expedite costs. We can surface those shortages hours earlier across your ERP.",
    "Fictiv": "Your SIOP cycle already measures inventory turns. Stockly keeps safety stock and reorder points in sync so you hit those turns without stockouts.",
    "Figure": "Noticed you're hiring for material planning to support NPI builds. We help teams like yours replace spreadsheets with live clear-to-build dashboards."
}

def tier_badge(tier: str) -> str:
    color = TIER_COLOR.get(tier, "#888")
    return f"<span style='background:{color};color:white;padding:4px 12px;border-radius:16px;font-weight:600;font-size:12px'>{tier.upper()}</span>"

def highlight_quote(quote: str) -> str:
    return f"<div style='background-color: #1e1e1e; color: #e0e0e0; border-left: 4px solid #00b4d8; padding: 16px 20px; margin: 10px 0; font-style: italic; border-radius: 6px; font-size: 15px;'>“{quote}”</div>"

@st.cache_data
def load_data():
    df = pd.read_csv(SAMPLE_DIR / "companies.csv")
    ev = pd.read_csv(SAMPLE_DIR / "evidence.csv")
    return df, ev

# ---------- Header ----------
st.title("📡 Signal Radar")
st.caption("GTM buying-signal detector for manufacturing. Evidence is quoted verbatim.")
st.divider()

try:
    df, evidence = load_data()
except Exception as e:
    st.error(f"Data not found. Make sure sample_run/companies.csv exists. ({e})")
    st.stop()

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Filters")
    tier_filter = st.selectbox("Select Tier", ["All", "Hot", "Warm", "Watch"])
    st.divider()
    st.markdown("### System Status")
    st.success("Data Loaded 🟢")

if tier_filter != "All":
    df = df[df["tier"] == tier_filter]

# ---------- Main Layout ----------
left_col, right_col = st.columns([2.5, 1])

with left_col:
    st.subheader(f"Ranked Leads ({len(df)})")
    
    # Display Table with color formatting
    def color_tier(val):
        color = TIER_COLOR.get(val, "#888")
        return f'color: {color}; font-weight: bold;'
    
    styled_df = df[["rank", "company_name", "tier", "score", "signal_count"]].style.map(color_tier, subset=['tier'])
    
    st.dataframe(styled_df, use_container_width=True, hide_index=True, height=400)

with right_col:
    st.subheader("Select a Lead")
    names = df["company_name"].tolist()
    if not names:
        st.info("No companies match the filter.")
        st.stop()
        
    selected = st.selectbox("Pick a company", names, label_visibility="collapsed")
    row = df[df["company_name"] == selected].iloc[0]
    
    st.markdown(
        f"<div style='background-color:#1e1e1e; padding:15px; border-radius:8px; border:1px solid #333; margin-bottom:15px;'>"
        f"<h3 style='margin:0;'>{row['company_name']}</h3>"
        f"<p style='color:#888; margin:5px 0;'>{row.get('location', '')}</p>"
        f"<div style='margin-top:10px;'>{tier_badge(row['tier'])}"
        f"<span style='margin-left:10px; font-size:20px; font-weight:bold; color:#fff;'>Score: {row['score']:.2f}</span></div>"
        f"</div>", 
        unsafe_allow_html=True
    )

# ---------- Bottom Section ----------
st.divider()
st.subheader(f"Evidence & Outreach: {selected}")

angle = OUTREACH_ANGLES.get(selected)
if angle:
    st.info(f"💡 **Suggested Outreach Angle:** {angle}")

company_ev = evidence[evidence["company_name"] == selected]
st.markdown("### Proof (Verbatim Quotes)")

for _, e in company_ev.iterrows():
    match_badge = "🟢 Direct" if e['match_type'] == "direct" else "🟡 Indirect"
    with st.container(border=True):
        top = st.columns([3, 1, 1])
        top[0].markdown(f"**Signal:** `{e['signal_id']}`")
        top[1].markdown(f"**Strength:** `{e['strength']}`")
        top[2].markdown(f"**Match:** {match_badge}")
        
        st.markdown(highlight_quote(e['evidence_quote']), unsafe_allow_html=True)
        
        meta = st.columns([1, 1, 1])
        meta[0].caption(f"Confidence: {e['confidence']}")
        meta[1].caption(f"Date: {e['published_at']}")
        if pd.notna(e.get('source_url')):
            meta[2].markdown(f"🔗 [Source Link]({e['source_url']})")
