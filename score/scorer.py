"""
Scoring and Ranking Module.
Calculates a weighted score for each company based on signal strength, 
confidence, recency, breadth (variety of signals), and source diversity.
"""
from datetime import datetime, date

# Base weights for each signal strength category
STRENGTH_WEIGHTS = {
    "very_high": 5.0,
    "high": 4.0,
    "medium_high": 3.0,
    "conditional": 1.0,
    "low": 0.5,
}


def _recency_factor(published_at: str, today: date | None = None) -> float:
    """
    Calculates a multiplier based on how old the evidence is.
    Older evidence contributes less to the total score.
    """
    if not published_at or not isinstance(published_at, str):
        return 0.7  # Default for mock data or missing dates
    try:
        pub_date = datetime.strptime(published_at[:10], "%Y-%m-%d").date()
    except Exception:
        return 0.7
        
    today = today or date.today()
    days_old = (today - pub_date).days
    
    if days_old <= 30:
        return 1.0
    if days_old <= 90:
        return 0.7
    if days_old <= 180:
        return 0.4
    return 0.2


def _tier_for(score: float, max_strength: str) -> str:
    """
    Determines the tier based on score and the strongest signal found.
    Hard rule: A company cannot be 'Hot' if its strongest signal is Conditional or Low.
    """
    if max_strength in ("conditional", "low"):
        return "Watch"
    if score >= 22:
        return "Hot"
    if score >= 8:
        return "Warm"
    return "Watch"


def score_company(company: dict, signals_by_id: dict) -> dict:
    """
    Calculates the total score and breakdown for a single company.
    Uses the highest-scoring evidence per (signal, source) pair to avoid 
    over-inflating the score with duplicates from the same source.
    """
    items = company["matches"]

    distinct_signals = set()
    distinct_sources = set()
    best_per_pair = {}  # key: (signal_id, source)

    for match in items:
        signal_def = signals_by_id.get(match["signal_id"])
        if not signal_def:
            continue
            
        strength = signal_def["strength"]
        
        # Use explicit weight if provided, otherwise fallback to strength weight
        if signal_def.get("weight") is not None:
            weight = float(signal_def["weight"])
        else:
            weight = STRENGTH_WEIGHTS.get(strength, 1.0)
            
        confidence = float(match.get("confidence", 0.5))
        recency = _recency_factor(match.get("published_at", ""))
        
        contribution = weight * confidence * recency

        source = match.get("source_name") or match.get("source_type") or "unknown"
        distinct_signals.add(match["signal_id"])
        distinct_sources.add(source)

        pair_key = (match["signal_id"], source)
        
        # Keep only the highest-scoring contribution for this signal/source pair
        if pair_key not in best_per_pair or contribution > best_per_pair[pair_key]["contribution"]:
            best_per_pair[pair_key] = {
                "signal_id": match["signal_id"],
                "source": source,
                "strength": strength,
                "weight": weight,
                "confidence": confidence,
                "recency_factor": recency,
                "contribution": contribution,
                "evidence_quote": match.get("evidence_quote", ""),
                "match_type": match.get("match_type", ""),
                "source_url": match.get("source_url", ""),
                "published_at": match.get("published_at", ""),
                "source_type": match.get("source_type", ""),
                "doc_id": match.get("doc_id", ""),
            }

    # Calculate final score components
    base_score = sum(v["contribution"] for v in best_per_pair.values())
    
    # Breadth bonus: +0.5 for every distinct signal beyond the first
    breadth_bonus = 0.5 * max(0, len(distinct_signals) - 1)
    
    # Source diversity bonus: +1.0 if evidence comes from multiple sources
    diversity_bonus = 1.0 if len(distinct_sources) >= 2 else 0.0
    
    total_score = base_score + breadth_bonus + diversity_bonus

    # Group by signal to find the top contributors for display
    best_per_signal = {}
    for v in best_per_pair.values():
        sid = v["signal_id"]
        if sid not in best_per_signal or v["contribution"] > best_per_signal[sid]["contribution"]:
            best_per_signal[sid] = v

    strengths_found = [v["strength"] for v in best_per_signal.values()]
    max_strength = "low"
    
    # Find the highest strength present to enforce the tier rule
    for s in ("very_high", "high", "medium_high", "conditional", "low"):
        if s in strengths_found:
            max_strength = s
            break

    tier = _tier_for(total_score, max_strength)

    return {
        "company_name": company["company_name"],
        "domain": company.get("domain", ""),
        "location": company.get("location", ""),
        "last_seen": company.get("last_seen", ""),
        "score": round(total_score, 2),
        "tier": tier,
        "signal_count": len(distinct_signals),
        "source_count": len(distinct_sources),
        "top_signals": [
            v["signal_id"]
            for v in sorted(best_per_signal.values(), key=lambda x: -x["contribution"])[:5]
        ],
        "score_breakdown": {
            "base_contributions": round(base_score, 2),
            "breadth_bonus": breadth_bonus,
            "source_diversity_bonus": diversity_bonus,
            "max_signal_strength": max_strength,
            "distinct_signals": sorted(distinct_signals),
            "distinct_sources": sorted(distinct_sources),
            "raw_matches": len(items),
            "counted_pairs": len(best_per_pair),
            "contributions": [
                {
                    "signal_id": v["signal_id"],
                    "source": v["source"],
                    "strength": v["strength"],
                    "weight": v["weight"],
                    "confidence": v["confidence"],
                    "recency_factor": v["recency_factor"],
                    "contribution": round(v["contribution"], 3),
                    "doc_id": v["doc_id"],
                }
                for v in sorted(best_per_pair.values(), key=lambda x: -x["contribution"])
            ],
        },
        "evidence": sorted(best_per_signal.values(), key=lambda x: -x["contribution"]),
    }


def rank_companies(companies: list[dict], signals: list[dict]) -> list[dict]:
    """Scores and sorts all companies, assigning a rank."""
    signals_by_id = {s["id"]: s for s in signals}
    scored = [score_company(c, signals_by_id) for c in companies]
    
    # Sort by descending score
    scored.sort(key=lambda c: -c["score"])
    
    # Assign rank
    for i, c in enumerate(scored, 1):
        c["rank"] = i
        
    return scored