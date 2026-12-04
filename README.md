# Signal Radar

**Goal:** Find manufacturing companies showing signs of supply-chain pain (material shortages, manual expediting, Kanban spreadsheets) so sales reps can reach out with context.

*The goal is not to find the most companies, but to let a rep look at the Top 10 Hot leads and not need to verify a single one before sending an email.*

## Architecture
1. **Ingest:** Public ATS boards (Greenhouse) and SEC EDGAR via their APIs. No scraping. Cached locally.
2. **Extract:** Direct keyword matching for explicit signals + LLM (Gemini) for indirect signals.
3. **Resolve:** Deduplicate by company domain/name. Drops staffing agencies and non-US locations.
4. **Score:** Weighted signals + recency + breadth bonus.
5. **Output:** Ranked CSV, JSON, and a Streamlit dashboard.

## Scoring Logic
- **Base:** Sum of signal weights (Very High = 5.0, High = 4.0, Medium = 3.0).
- **Recency:** ≤30 days (×1.0), ≤90 days (×0.7), >90 days (×0.4).
- **Breadth Bonus:** +0.5 for every additional distinct signal.
- **Source Diversity:** +1.0 if a signal is found in both a job posting and an SEC filing.
- **Hard Cap:** A company cannot be "Hot" unless it has at least one "High" or "Very High" signal.

## How to add a Signal
Open `config/signals.yaml`, add a new block with `direct_keywords` and an `indirect_prompt`, and assign a `strength` and `weight`. No code changes required.

## How to add a Source
Create a new connector in `connectors/` inheriting from the base class. Implement `fetch()` and `to_documents()`.

## Cost & Limitations
- **Cost:** ~$0.03 per 100 documents (using Gemini Flash).
- **NAICS codes:** Job postings don't include NAICS codes. We filter using keyword whitelists ("manufacturing", "plant", "production").
- **LLM Limits:** We only pass the first 3,000 characters of a job description to the LLM to keep costs low. Recall is limited by the `MAX_LLM_DOCS` variable.