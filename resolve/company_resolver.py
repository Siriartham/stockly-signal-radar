"""
Company Resolution Module.
Merges duplicate company records (e.g., "ACME Mfg. Inc." and "Acme Manufacturing") 
into a single entity and filters out irrelevant sources like staffing agencies.
"""
import re
from collections import defaultdict

# Minimal staffing-agency blocklist — extend as needed
STAFFING_AGENCIES = {
    "robert half", "aerotek", "randstad", "kforce", "insight global",
    "teksystems", "adecco", "manpower", "hays", "michael page",
    "jobot", "cybercoders", "dice", "motion recruitment",
}

def _normalize_name(name: str) -> str:
    """Normalizes a company name by removing punctuation, suffixes, and casing."""
    n = name.lower().strip()
    n = re.sub(r"[.,]", "", n)
    # Remove common corporate suffixes for better matching
    n = re.sub(r"\b(inc|llc|corp|corporation|ltd|co|company|group|holdings|the)\b", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    return n

def _is_staffing_agency(name: str) -> bool:
    """Checks if the company name matches a known staffing agency."""
    n = name.lower()
    return any(agency in n for agency in STAFFING_AGENCIES)

def resolve(matches: list[dict]) -> list[dict]:
    """
    Input: Flat list of match dictionaries.
    Output: List of unique companies with merged evidence.
    
    Resolution Strategy:
    1. If a domain is present, use the domain as the primary key (most reliable).
    2. Otherwise, use the normalized company name.
    3. Drop matches from staffing agencies.
    """
    print(f"[resolve] input matches: {len(matches)}")
    
    groups = defaultdict(list)
    
    for match in matches:
        company_name = (match.get("company_name") or "").strip()
        
        # Filter out missing names and staffing agencies
        if not company_name or _is_staffing_agency(company_name):
            continue
            
        domain = (match.get("domain") or "").strip().lower()
        
        # Determine grouping key
        key = domain if domain else _normalize_name(company_name)
        if not key:
            continue
            
        groups[key].append(match)

    companies = []
    for key, items in groups.items():
        # Prefer the longest human-readable name for the display name
        names = [i["company_name"] for i in items if i.get("company_name")]
        display_name = max(names, key=len) if names else key

        domains = [i["domain"] for i in items if i.get("domain")]
        domain = domains[0] if domains else ""
        
        locations = [i.get("location") for i in items if i.get("location")]
        location = locations[0] if locations else ""

        dates = [i.get("published_at") for i in items if i.get("published_at")]
        last_seen = max(dates) if dates else ""

        companies.append({
            "company_key": key,
            "company_name": display_name,
            "domain": domain,
            "location": location,
            "last_seen": last_seen,
            "matches": items,
        })

    return companies