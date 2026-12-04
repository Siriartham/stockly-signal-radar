"""
Greenhouse Connector.
Fetches public job postings from Greenhouse job boards via their public API.
Implements a local cache to prevent rate-limiting and ensure reproducible runs.
"""
import json
import requests
from pathlib import Path

# Store cached API responses locally
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def fetch(board_token: str, use_cache: bool = True) -> dict:
    """
    Fetches all job postings for a given Greenhouse board token.
    If 'use_cache' is True and a cached file exists, it returns the cached data.
    """
    cache_file = CACHE_DIR / f"greenhouse_{board_token}.json"
    
    # Return from cache if available
    if use_cache and cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    # Fetch from public API
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    response = requests.get(
        url, 
        timeout=30,
        headers={"User-Agent": "SignalRadar/0.1 (research; contact@example.com)"}
    )
    response.raise_for_status()
    
    data = response.json()
    
    # Save raw response to cache for future runs
    cache_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def to_documents(board_token: str, data: dict) -> list[dict]:
    """
    Normalizes Greenhouse job postings into a unified document format.
    This ensures downstream modules (extraction, scoring) don't need to know 
    which ATS the data came from.
    """
    docs = []
    for job in data.get("jobs", []):
        docs.append({
            "doc_id": f"gh_{board_token}_{job['id']}",
            "source_type": "job_posting",
            "source_name": "greenhouse",
            "company_name": job.get("company_name") or board_token,
            "title": job.get("title", ""),
            "raw_content": job.get("content", ""), # HTML content of the job description
            "url": job.get("absolute_url", ""),
            "published_at": (job.get("first_published") or "")[:10], # Extract YYYY-MM-DD
            "location": (job.get("location") or {}).get("name", ""),
        })
    return docs