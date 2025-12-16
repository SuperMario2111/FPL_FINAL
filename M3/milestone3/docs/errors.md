# Milestone 3 – Error Analysis

## 1. Types of Errors

1. **Retrieval Errors (KG / Cypher)**
   - Wrong or missing constraints in Cypher.
   - Season / team filters not applied correctly.

2. **Embedding Retrieval Errors**
   - Relevant players not in top-k.
   - Team / position filters too strict or too loose.

3. **LLM Errors**
   - Hallucinated statistics not present in context.
   - Over-confident recommendations.

---

## 2. Concrete Error Examples

### 2.1 Retrieval Error – Team Fixtures

- **Query**: “Show me the fixtures for Tottenham in 2022-23”
- **Issue (earlier)**: Returned empty list.
- **Cause**: The CSV used `"Spurs"` while the user typed `"Tottenham"`.
- **Fix**:
  - Add synonyms in entity extraction and/or in embedding layer.
  - Example: map `["Spurs", "Tottenham"]` → `"Spurs"` as canonical team.

### 2.2 Embedding Error – Man City Forward

- **Query**: “best Man City striker for goals”
- **Issue (earlier)**: Haaland did not appear; only youth players were returned.
- **Cause**:
  - Player team was inferred from first fixture (away vs West Ham), so Haaland was wrongly attached to West Ham.
- **Fix**:
  - In `create_kg.py`, collect *all* teams and choose a better rule (e.g. most frequent team).
  - Rebuild the player index so Haaland is correctly mapped to Man City.

### 2.3 LLM Hallucination

*(Fill with a real example once you see it.)*

- **Query**: …
- **Issue**: Model invented a stat / fixture not present in context.
- **Fix**:
  - Strengthen system prompt: do not answer if context is missing.
  - Consider post-processing to check numbers against KG.

---

## 3. Mitigation Strategies

- Use stricter canonical names for teams and positions.
- Truncate context to the most relevant rows to avoid noise.
- Add simple validation rules before trusting the LLM output (e.g., check that mentioned players exist in retrieved context).
