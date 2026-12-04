"""
Data Exporter Module.
Handles writing the final scored companies and their associated evidence to CSV and JSON files.
Formats nested dictionaries (like the score breakdown) into JSON strings so they fit cleanly into CSV cells.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "sample_run"


def export_companies_csv(ranked_companies: list[dict], path: Path | str | None = None) -> Path:
    """
    Exports the ranked company list to a CSV file.
    Flattens the 'top_signals' list into a comma-separated string and serializes
    the 'score_breakdown' dictionary into a JSON string for the CSV cell.
    """
    out_path = Path(path) if path else (OUT_DIR / "companies.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "rank", "company_name", "domain", "location", "tier", "score",
        "signal_count", "source_count", "top_signals", "last_seen",
        "score_breakdown",
    ]
    
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        
        for company in ranked_companies:
            top_signals = company.get("top_signals", [])
            writer.writerow({
                "rank": company.get("rank", ""),
                "company_name": company.get("company_name", ""),
                "domain": company.get("domain", ""),
                "location": company.get("location", ""),
                "tier": company.get("tier", ""),
                "score": company.get("score", 0),
                "signal_count": company.get("signal_count", 0),
                "source_count": company.get("source_count", 0),
                # Convert list to comma-separated string for CSV compatibility
                "top_signals": ",".join(top_signals) if isinstance(top_signals, list) else top_signals,
                "last_seen": company.get("last_seen", ""),
                # Serialize nested dict to string
                "score_breakdown": json.dumps(company.get("score_breakdown", {}), default=str),
            })
    return out_path


def export_evidence_csv(ranked_companies: list[dict], path: Path | str | None = None) -> Path:
    """
    Exports the detailed evidence (one row per signal per company) to a CSV file.
    This provides the drill-down granularity required for sales reps to verify the quotes.
    """
    out_path = Path(path) if path else (OUT_DIR / "evidence.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "rank", "company_name", "signal_id", "strength", "match_type",
        "confidence", "recency_factor", "weight", "evidence_quote",
        "source_url", "published_at", "source_type", "doc_id",
    ]
    
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        
        for company in ranked_companies:
            for evidence in company.get("evidence", []):
                writer.writerow({
                    "rank": company.get("rank", ""),
                    "company_name": company.get("company_name", ""),
                    "signal_id": evidence.get("signal_id", ""),
                    "strength": evidence.get("strength", ""),
                    "match_type": evidence.get("match_type", ""),
                    "confidence": evidence.get("confidence", ""),
                    "recency_factor": evidence.get("recency_factor", ""),
                    "weight": evidence.get("weight", ""),
                    "evidence_quote": evidence.get("evidence_quote", ""),
                    "source_url": evidence.get("source_url", ""),
                    "published_at": evidence.get("published_at", ""),
                    "source_type": evidence.get("source_type", ""),
                    "doc_id": evidence.get("doc_id", ""),
                })
    return out_path


def export_json(ranked_companies: list[dict], path: Path | str | None = None) -> Path:
    """
    Exports the full ranked data structure as a formatted JSON file.
    Useful for API consumption or debugging.
    """
    out_path = Path(path) if path else (OUT_DIR / "companies.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    out_path.write_text(json.dumps(ranked_companies, indent=2, default=str), encoding="utf-8")
    return out_path