# FPL Graph-RAG Assistant – Architecture

## Overview

This project implements an end-to-end **Graph-RAG** system for the FPL theme.
It uses the Neo4j knowledge graph from Milestone 2 as a grounding layer for an
LLM. The assistant answers natural-language FPL questions about player
performance, teams, fixtures, and fantasy recommendations.

The pipeline has four main layers:

1. **Input preprocessing** (intent + entities + optional embedding)
2. **Graph retrieval** (baseline Cypher + embedding-based semantic search)
3. **LLM layer** (Gemma-based answer generation grounded in KG context)
4. **UI layer** (Streamlit app)

---

## 1. Data & Knowledge Graph

- Source CSV: `fpl_two_seasons.csv`
- Import script: `create_kg.py`
- Neo4j schema (simplified):

  - `(:Season {season_id})`
  - `(:Gameweek {gw, season_id})`
  - `(:Team {name, short_name})`
  - `(:Player {player_name, position, ...})`
  - `(:Fixture {fixture_id, date, ...})`

- Key relationships:

  - `(:Season)-[:HAS_GAMEWEEK]->(:Gameweek)`
  - `(:Gameweek)-[:HAS_FIXTURE]->(:Fixture)`
  - `(:Fixture)-[:HAS_HOME_TEAM]->(:Team)`
  - `(:Fixture)-[:HAS_AWAY_TEAM]->(:Team)`
  - `(:Player)-[:PLAYS_FOR]->(:Team)`
  - `(:Player)-[:PLAYS_AS]->(:Position)`
  - `(:Player)-[:PLAYED_IN {goals_scored, assists, total_points, ...}]->(:Fixture)`

This structure lets us answer questions like:
“Top midfielders in 2022”, “Best Man City striker for goals”, etc.

---

## 2. Input Preprocessing

### Intent Classification

File: `app/intents.py`

- Simple **rule-based** classifier using keywords (e.g. `"top"`, `"goals"`,
  `"assists"`, `"fixtures"`, `"team"`, `"cheap"`, `"promoted"`).
- Maps user text to a small set of intents, e.g.:

  - `PLAYER_STATS`
  - `TEAM_ANALYSIS`
  - `FIXTURE_QUERY`
  - `RECOMMENDATION`
  - `GENERIC_QA`

The intent controls which Cypher template we select.

### Entity Extraction

File: `app/entities.py`

- Regex / string-matching over the query to extract:

  - **Teams**: “Arsenal”, “Man City”, “Liverpool”, “Chelsea”, …
  - **Positions**: “midfielder”, “forward”, “defender”, “goalkeeper”
  - **Seasons**: “2021-22”, “2022-23”, “2023”
  - **Stats**: “goals”, “assists”, “points”, “saves”, “clean sheets”

- Returns a dictionary like:

  ```python
  {
      "team": "Arsenal",
      "position": "MID",
      "season": "2022-23",
      "stat": "total_points"
  }
