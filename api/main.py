"""
FastAPI Backend for Signal Radar.
Serves the ranked company list and detailed evidence from the pipeline's CSV outputs.
"""
from pathlib import Path
import json
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_run"

app = FastAPI(
    title="Signal Radar API",
    description="API for serving GTM buying signals for manufacturing companies.",
    version="0.1.0"
)

# Allow cross-origin requests so the Streamlit frontend can fetch data
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _safe_json_parse(value) -> dict:
    """
    Safely parses a JSON string from a CSV cell. 
    Returns an empty dict if the cell is empty or corrupted.
    """
    if not isinstance(value, str) or not value.strip() or value.strip().lower() == "nan":
        return {}
    try:
        return json.loads(value)
    except Exception:
        return {}


def _load_companies() -> pd.DataFrame:
    """Loads the ranked companies CSV into a pandas DataFrame."""
    path = SAMPLE_DIR / "companies.csv"
    if not path.exists():
        raise HTTPException(status_code=500, detail="companies.csv not found. Run the pipeline first.")
    
    df = pd.read_csv(path)
    
    # Ensure the score breakdown column is a proper dictionary
    if "score_breakdown" in df.columns:
        df["score_breakdown"] = df["score_breakdown"].apply(_safe_json_parse)
    else:
        df["score_breakdown"] = pd.Series([{} for _ in range(len(df))], dtype=object)
        
    return df


def _load_evidence() -> pd.DataFrame:
    """Loads the detailed evidence CSV into a pandas DataFrame."""
    path = SAMPLE_DIR / "evidence.csv"
    if not path.exists():
        raise HTTPException(status_code=500, detail="evidence.csv not found. Run the pipeline first.")
    return pd.read_csv(path)


@app.get("/health")
def health_check():
    """Simple endpoint to verify the API is running."""
    return {"status": "ok"}


@app.get("/companies")
def list_companies(tier: str | None = None, limit: int = 50):
    """
    Returns a ranked list of companies.
    Optionally filter by tier (Hot, Warm, Watch).
    """
    df = _load_companies()
    
    if tier:
        df = df[df["tier"].astype(str).str.lower() == tier.lower()]
        
    df = df.sort_values("score", ascending=False).head(limit)

    # FastAPI's default JSON encoder chokes on pandas NaNs. 
    # We convert NaNs to None, then dump to a JSON string and replace any remaining stray NaNs.
    df = df.replace({pd.NA: None, float('nan'): None})
    records = df.to_dict(orient="records")
    payload = {"count": len(records), "companies": records}
    
    json_str = json.dumps(payload, default=str).replace("NaN", "null").replace("Infinity", "null")
    return Response(content=json_str, media_type="application/json")


@app.get("/companies/{company_name}")
def get_company_detail(company_name: str):
    """
    Returns detailed metadata and the list of evidence quotes for a specific company.
    """
    companies = _load_companies()
    match = companies[companies["company_name"].astype(str).str.lower() == company_name.lower()]
    
    if match.empty:
        raise HTTPException(status_code=404, detail=f"Company '{company_name}' not found")
    
    row = match.iloc[0]
    breakdown = row["score_breakdown"]

    evidence = _load_evidence()
    ev = evidence[evidence["company_name"].astype(str).str.lower() == company_name.lower()]
    
    # Handle NaNs before converting to dictionary
    ev = ev.replace({pd.NA: None, float('nan'): None})
    signals = ev.to_dict(orient="records")

    payload = {
        "company_name": row.get("company_name"),
        "tier": row.get("tier"),
        "score": row.get("score"),
        "location": row.get("location"),
        "signal_count": row.get("signal_count"),
        "source_count": row.get("source_count"),
        "score_breakdown": breakdown,
        "signals": signals,
    }
    
    json_str = json.dumps(payload, default=str).replace("NaN", "null").replace("Infinity", "null")
    return Response(content=json_str, media_type="application/json")