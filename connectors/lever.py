"""
Lever Connector.
Fetches public job postings from Lever job boards via their public API.
"""
import json
import requests
from pathlib import Path
from datetime import datetime, timezone

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def fetch(slug: str, use_cache: bool = True) -> list:
    """
    Fetches all job postings for a given Lever company slug.
    Uses local caching to avoid redundant API calls.
    """
    cache_file = CACHE_DIR / f"lever_{slug}.json"
    
    if use_cache and cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    response = requests.get(
        url, 
        timeout=30,
        headers={"User-Agent": "SignalRadar/0.1 (research; contact@example.com)"}
    )
    
    # Lever occasionally returns an HTML redirect page instead of JSON
    if "application/json" not in response.headers.get("Content-Type", ""):
        raise ValueError(f"Lever returned non-JSON response for {slug}")
        
    response.raise_for_status()
    data = response.json()
    
    cache_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def to_documents(slug: str, data: list) -> list[dict]:
    """
    Normalizes Lever job postings into the same unified document format as Greenhouse.
    """
    docs = []
    for post in data:
        docs.append({
            "doc_id": f"lever_{slug}_{post['id']}",
            "source_type": "job_posting",
            "source_name": "lever",
            "company_name": slug,
            "title": post.get("text", ""),
            "raw_content": post.get("descriptionPlain") or post.get("description", ""),
            "url": post.get("hostedUrl", ""),
            "published_at": _epoch_to_date(post.get("createdAt")),
            "location": (post.get("categories") or {}).get("location", ""),
        })
    return docs


def _epoch_to_date(ms: int | None) -> str:
    """Helper to convert Lever's epoch millisecond timestamps to YYYY-MM-DD."""
    if not ms:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")