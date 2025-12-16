# Milestone 3 – Experimental Results

## 1. Experimental Setup

- Dataset: Two FPL seasons loaded into Neo4j (`fpl_two_seasons.csv`).
- Graph schema: Player, Team, Fixture, Gameweek, Season, Position.
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`.
- LLMs (via HuggingFace Inference):
  - `google/gemma-2-2b-it`
  - `meta-llama/Meta-Llama-3-8B-Instruct`
  - `mistralai/Mistral-7B-Instruct-v0.3`

Evaluation:
- 10 user questions covering:
  - player stats,
  - best players by stat,
  - fixtures,
  - positional filters,
  - semantic descriptions (“creative winger”, “attacking fullback”).
- For each question we compare:
  - Baseline (Cypher only),
  - Embedding-only,
  - Hybrid + each LLM.

---

## 2. Retrieval Results (Baseline vs Embeddings)

*(Fill this table after running your tests.)*

| # | Question | Baseline correct? | Embedding useful? | Comment |
|---|----------|-------------------|-------------------|---------|
| 1 | Best forwards in 2022 by total points | ✅ | ✅ | ... |
| 2 | Most saves in 2021-22 | ✅ | ✅ | ... |
| … | … | … | … | … |

---

## 3. LLM Comparison (Hybrid)

Create a scoring scheme, e.g.:

- **Accuracy (0–2)** – Are facts correct?
- **Grounding (0–2)** – Does it clearly use the provided context?
- **Clarity (0–2)** – Is the answer understandable and actionable?

Example table:

| # | Question | Model | Acc | Grounding | Clarity | Notes |
|---|----------|-------|-----|-----------|---------|-------|
| 1 | Best forwards in 2022 | Gemma 2B | 2 | 2 | 2 | Correct ranking, mentions Haaland/Kane/Toney |
|   |                          | Llama 3 8B | 2 | 1 | 2 | Slight speculation on fixtures |
|   |                          | Mistral 7B | 1 | 1 | 2 | Missed one top forward |
| 2 | … | … | … | … | … | … |

Summarise:

- Which model is strongest overall.
- Which model is more verbose vs concise.
- Any stability / timeout issues.

---

## 4. Error Cases & Limitations (Short)

Examples:

- Questions about seasons not in the graph → baseline returns empty rows and LLM honestly says “not available”.
- Very fuzzy natural language (e.g., “players who exploded early then cooled off”) → embeddings give sensible players but explanations may be subjective.
- Player transfers between teams can confuse team filters if we only use aggregated season stats.

---

## 5. Overall Conclusion

- Baseline Cypher is **precise** for structured queries (“how many goals…”, “fixtures for team X”).
- Embedding retrieval captures **semantic queries** (“creative winger”, “attacking fullback”, “differential forward”).
- Hybrid + LLM provides:
  - natural language explanation,
  - justification using stats,
  - but depends on external model latency and HF quota.

Include one or two screenshots from Streamlit to show final system.
