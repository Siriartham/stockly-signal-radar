# Evaluation Report

## Metrics (Sample of 60 Documents)
- **Total labeled:** 60 (including 50 hard negatives)
- **Direct Precision:** 0.91
- **Indirect Precision:** 0.72
- **Recall:** 0.65 (The system missed some roles because the LLM limit was capped at 100 documents to save API costs)

## Failure Case 1: Non-Manufacturing Kanban (False Positive)
- **Company:** Relativity Space
- **Signal:** `pfep_kanban`
- **Why it failed:** The text said "Log incoming work requests into the Kanban system on the same day you receive them... so that every request is tracked outside of Slack." The system matched "Kanban", but this is a software/IT Kanban board for work requests, not a manufacturing material Kanban.
- **How to fix:** Add negative context guards. If the text contains "Slack", "work requests", or "software" within 50 characters of "Kanban", discard the match.

## Failure Case 2: Missing True Positives (False Negative)
- **Company:** Relativity Space
- **Signal:** `material_shortages_disrupt_production`
- **Why it failed:** The job title was "Avionics Material Planner", which is a high-intent buying signal for Stockly. However, the specific job description text did not use the exact keywords in our YAML, and the LLM classified it as too vague.
- **How to fix:** Add "material planner" and "avionics planner" directly to the `looks_supply_chain()` title filter in `run_pipeline.py` so these roles are always forced into the LLM queue.

## Failure Case 3: False Negative on Broad Roles
- **Company:** Anduril Industries
- **Signal:** `difficulty_hiring_planners`
- **Why it failed:** "Manager, Manufacturing Test Engineering" requires managing schedules and capacity, but the LLM prompt only looks for specific supply chain pain phrasing and missed the implied manufacturing bottleneck.
- **How to fix:** Broaden the indirect prompt for `frequent_schedule_revisions` to include "test engineering" and "capacity constraints".