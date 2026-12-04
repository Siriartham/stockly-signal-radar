"""
Indirect Signal Extraction (LLM Classifier).
Uses an LLM to infer signals that are implied but not explicitly stated.
Enforces the "No quote, no signal" rule by verifying that the LLM's 
returned quote exists word-for-word in the source text.
"""
import os
import json
import re
import unicodedata
from openai import OpenAI

_client = None
MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")

# System prompt designed to prevent hallucination and boilerplate matches
SYSTEM_PROMPT = """You are Signal Radar, a GTM analyst for manufacturing.
You look for business pain, not technology buzzwords.
You never report a signal without a word-for-word quote from the source.
You say whether each signal is stated or inferred.
You favor precision over recall.
Reject quotes that describe the company in general terms (marketing,
boilerplate, EEO statements, "powered by AI" taglines) unless the quote
is specifically about the work this role performs.
Return ONLY valid JSON.
Your response MUST start with `{` and end with `}`.
Do not wrap the JSON in markdown fences.
Do not include any explanation before or after the JSON."""

# Explicit rejections for common false positives
BOILERPLATE_PHRASES = [
    "Anduril's family of systems is powered by Lattice OS",
    "Lattice OS, an AI-powered operating system",
    "equal opportunity employer",
    "we do not discriminate",
    "reasonable accommodation",
    "powered by an AI-powered operating system",
]

MIN_QUOTE_CHARS = 20
MAX_QUOTE_CHARS = 400


def _client_instance():
    """
    Initializes the OpenAI client. 
    Falls back across multiple providers (Gemini, Groq, OpenAI, Local Ollama) 
    based on available environment variables.
    """
    global _client, MODEL
    if _client is not None:
        return _client

    if os.getenv("GEMINI_API_KEY"):
        _client = OpenAI(
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key=os.getenv("GEMINI_API_KEY"),
            timeout=60.0, max_retries=1,
        )
        MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
    elif os.getenv("GROQ_API_KEY"):
        _client = OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=os.getenv("GROQ_API_KEY"),
            timeout=30.0, max_retries=1,
        )
        MODEL = os.getenv("LLM_MODEL", "qwen/qwen3.8-27b")
    elif os.getenv("OPENAI_API_KEY"):
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), timeout=30.0, max_retries=2)
        MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
    else:
        # Fallback to local Ollama
        _client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama", timeout=260.0)
        MODEL = os.getenv("LLM_MODEL", "llama3.1")
        
    return _client


def _normalize_for_match(s: str) -> str:
    """Normalizes whitespace, unicode dashes, and casing for strict quote verification."""
    s = unicodedata.normalize("NFKD", s)
    s = s.replace("\u2010", "-").replace("\u2011", "-")
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def _is_boilerplate(quote: str) -> bool:
    """Checks if the quote is a known generic tagline or EEO statement."""
    q = quote.lower()
    return any(bp.lower() in q for bp in BOILERPLATE_PHRASES)


def _extract_json(raw: str) -> dict:
    """Safely extracts JSON from the LLM's raw string response."""
    raw = (raw or "").strip()
    if not raw:
        return {"matches": []}
        
    # Clean up markdown code blocks if the LLM ignored instructions
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
        
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: try to find the JSON object boundaries
        l, r = raw.find("{"), raw.rfind("}")
        if l != -1 and r != -1 and r > l:
            try:
                return json.loads(raw[l:r + 1])
            except json.JSONDecodeError:
                pass
        return {"matches": []}


def classify_indirect(text: str, signals: list[dict], model: str | None = None) -> tuple[list[dict], dict]:
    """
    Sends the text to the LLM to look for implied signals.
    Returns a list of verified matches and the token usage.
    """
    use_model = model or MODEL
    debug = bool(os.getenv("SIGNAL_RADAR_DEBUG"))

    # Build the prompt list of signals
    prompt_signals = "\n".join(
        f"- {s['id']}: {s['indirect_prompt'].strip()}"
        for s in signals if s.get("indirect_prompt")
    )

    user_prompt = f"""Text:
---
{text[:3000]}
---

Identify buying signals in this job posting. Each signal below describes
a supply-chain pain point. For each signal, answer: does the text imply
this pain?

{prompt_signals}

Return JSON: {{"matches": [{{"signal_id":"...","evidence_quote":"...","confidence":0.0,"reason":"..."}}]}}
If none, return {{"matches": []}}.

Rules for evidence_quote:
- Copy a SHORT phrase from the text, 10-40 words, that best supports the signal.
- If ANY phrase supports the signal, include it. Do not be overly conservative.
- Keep the quote EXACTLY as written in the text, including punctuation.
- Do NOT paraphrase. Do NOT join separate phrases.

Keep reason to 15 words or fewer."""

    usage = {"input": 0, "output": 0}
    client = _client_instance()

    try:
        resp = client.chat.completions.create(
            model=use_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0, # Keep output deterministic
            max_tokens=3000,
        )
    except Exception as e:
        if debug:
            print(f"[FIRST CALL FAILED] {e}")
        return [], usage

    raw = (resp.choices[0].message.content or "").strip() if resp.choices else ""
    if resp.usage:
        usage["input"] += resp.usage.prompt_tokens
        usage["output"] += resp.usage.completion_tokens

    data = _extract_json(raw)

    # --- STRICT VERIFICATION PHASE ---
    # This is the core "No quote, no signal" implementation.
    # We discard any LLM output that is not an exact substring of the source text.
    verified = []
    norm_text = _normalize_for_match(text)

    for m in data.get("matches", []):
        q = m.get("evidence_quote", "")

        if not q:
            if debug: print("  [DROP empty quote]")
            continue

        # Check if the quote actually exists in the source text
        if _normalize_for_match(q) not in norm_text:
            if debug: print(f"  [DROP not verbatim] {q[:70]!r}")
            continue

        if len(q) < MIN_QUOTE_CHARS or len(q.split()) < 3:
            if debug: print(f"  [DROP too short] {q!r}")
            continue

        if len(q) > MAX_QUOTE_CHARS:
            if debug: print(f"  [DROP too long] {len(q)} chars")
            continue

        if _is_boilerplate(q):
            if debug: print(f"  [DROP boilerplate] {q[:70]!r}")
            continue

        verified.append({
            "signal_id": m["signal_id"],
            "match_type": "indirect",
            "evidence_quote": q,
            "confidence": max(0.1, min(0.95, float(m.get("confidence", 0.5)))),
            "reason": m.get("reason", ""),
        })

    return verified, usage