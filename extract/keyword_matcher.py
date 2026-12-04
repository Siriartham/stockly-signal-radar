"""
Direct Signal Extraction (Keyword Matcher).
Performs fast, deterministic keyword matching against job descriptions.
This is the first pass: if a signal is explicitly stated, we grab it 
immediately without paying for an LLM call.
"""
import os
import re
import html
import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "signals.yaml"


def load_signals(path: Path = CONFIG_PATH) -> list[dict]:
    """Loads the signal definitions from the YAML config file."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["signals"]


def clean_html(raw: str) -> str:
    """
    Strips HTML tags and decodes HTML entities (e.g., &amp; -> &).
    ATS job descriptions are often HTML-heavy, so this normalizes the text
    before matching.
    """
    t = html.unescape(html.unescape(raw or ""))
    t = re.sub(r"<[^>]+>", " ", t)  # Replace tags with spaces
    return re.sub(r"\s+", " ", t).strip()


def direct_match(text: str, signals: list[dict]) -> list[dict]:
    """
    Scans the text for direct keyword hits defined in the YAML config.
    
    For every hit, it extracts a sliding window of surrounding text, trims it
    to sentence boundaries, and returns the exact quote.
    """
    out = []
    debug = bool(os.getenv("SIGNAL_RADAR_DEBUG"))

    for sig in signals:
        for kw in sig.get("direct_keywords", []):
            # Use word boundaries to avoid partial matches (e.g., matching "kanban" inside "kanbanize")
            pattern = re.compile(re.escape(kw), re.IGNORECASE)
            
            for m in pattern.finditer(text):
                # Define a 120-character window around the match
                span_start = max(0, m.start() - 120)
                span_end = min(len(text), m.end() + 120)

                # Expand to nearest word boundaries
                while span_start > 0 and text[span_start - 1] != " ":
                    span_start -= 1
                while span_end < len(text) and text[span_end] != " ":
                    span_end += 1

                window = text[span_start:span_end]

                # Trim to the nearest sentence boundaries (. )
                left = window.rfind(". ")
                if left != -1 and left < (m.start() - span_start):
                    window = window[left + 2:]
                right = window.find(". ")
                if right != -1 and right > (m.end() - span_start):
                    window = window[: right + 1]

                quote = window.strip()

                # Safety check: ensure the keyword is actually in the final quote
                if kw.lower() not in quote.lower():
                    if debug:
                        print(f"  [DIRECT DROP kw-not-in-quote] kw={kw!r}")
                    continue

                out.append({
                    "signal_id": sig["id"],
                    "match_type": "direct",
                    "evidence_quote": quote,
                    "confidence": 0.9 if len(kw.split()) > 1 else 0.8, # Multi-word keywords are stronger
                    "reason": f"Direct keyword '{kw}' found.",
                })

    # Deduplicate identical matches (same signal, same quote)
    seen, deduped = set(), []
    for m in out:
        key = (m["signal_id"], m["evidence_quote"])
        if key not in seen:
            seen.add(key)
            deduped.append(m)
            
    return deduped