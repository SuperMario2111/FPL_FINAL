# milestone3/app/llm_layer.py

from __future__ import annotations

from typing import Any, Dict, List, Optional

from huggingface_hub import InferenceClient

from .config import HF_TOKEN

from enum import Enum



class LLMTask(str, Enum):
    GENERIC = "generic"
    COMPARISON = "comparison"
    CAPTAINCY = "captaincy"
    STRATEGY = "strategy"
    WHY = "why_explanation"


def detect_llm_task(
    question: str,
    baseline: Optional[Dict[str, Any]] = None,
    embedding: Optional[Dict[str, Any]] = None,
) -> LLMTask:
    """Heuristic classifier for what kind of answer we want from the LLM."""
    q = question.lower().strip()

    # 1) Comparison: "A vs B", "compare X and Y", "better than"
    if " vs " in q or "versus" in q or "compare" in q or "better than" in q:
        return LLMTask.COMPARISON

    # 2) Captaincy: captain / c pick / armband
    if any(word in q for word in ["captain", "c pick", "armband", "tc", "triple captain"]):
        return LLMTask.CAPTAINCY

    # 3) Strategy: chip usage, long-term plan, wildcard, "strategy"
    if any(
        word in q
        for word in ["strategy", "chip", "wildcard", "bench boost", "free hit", "long term", "long-term"]
    ):
        return LLMTask.STRATEGY

    # 4) Why explanation: “why did you choose…”, “why this player”
    if "why did you choose" in q or "why this player" in q or "why these players" in q:
        return LLMTask.WHY

    # Fallback: generic
    return LLMTask.GENERIC

# ─────────────────────────────────────────────
# HF client factory
# ─────────────────────────────────────────────

def _get_client(model_name: str) -> InferenceClient:
    """
    Create a Hugging Face Inference client.
    """
    if not HF_TOKEN:
        raise RuntimeError(
            "HF_TOKEN is not set in your environment. Please add it to .env."
        )

    # Don't specify provider - let it auto-detect
    return InferenceClient(
        model=model_name,
        token=HF_TOKEN,
    )


# ─────────────────────────────────────────────
# Prompt building
# ─────────────────────────────────────────────

def _format_baseline_block(baseline: Dict[str, Any]) -> str:
    """Pretty-print the baseline (Cypher) results as text context for the LLM."""
    if not baseline:
        return "No baseline (Cypher) results."

    rows = baseline.get("results", [])
    if not rows:
        return "Baseline query returned no rows."

    # Just show first ~5 rows
    lines: List[str] = []
    for row in rows[:5]:
        parts = []
        for k, v in row.items():
            parts.append(f"{k}={v}")
        lines.append(" - " + ", ".join(parts))
    return "\n".join(lines)


def _format_embedding_block(embedding: Dict[str, Any]) -> str:
    """Pretty-print the embedding retrieval results."""
    if not embedding:
        return "No embedding (semantic) results."

    players = embedding.get("players", [])
    if not players:
        return "No embedding candidates."

    lines: List[str] = []
    for p in players[:5]:
        name = p.get("name")
        team = p.get("team")
        pos = p.get("position")
        goals = p.get("goals")
        assists = p.get("assists")
        pts = p.get("total_points")
        score = p.get("score")
        lines.append(
            f" - {name} ({pos}, {team}) | goals={goals}, assists={assists}, "
            f"points={pts}, score={score:.3f}" if isinstance(score, float) else
            f" - {name} ({pos}, {team}) | goals={goals}, assists={assists}, points={pts}"
        )
    return "\n".join(lines)


def build_prompt(
    question: str,
    baseline: Optional[Dict[str, Any]] = None,
    embedding: Optional[Dict[str, Any]] = None,
    task: Optional[LLMTask] = None,
) -> str:
    """
    Build a single string prompt that we send to the HF model.

    - baseline: output from _run_baseline (Cypher query + rows)
    - embedding: output from _run_embedding (semantic players)
    - task: one of LLMTask (if None, we detect automatically)
    """
    if task is None:
        task = detect_llm_task(question, baseline, embedding)

    # Collect context summary
    baseline_text = ""
    if baseline and "results" in baseline:
        rows = baseline["results"][:10]
        baseline_text = "Baseline (Cypher) results (first 10 rows):\n"
        for r in rows:
            # Format each row properly with key=value pairs
            parts = []
            for k, v in r.items():
                parts.append(f"{k}={v}")
            baseline_text += f"- {', '.join(parts)}\n"
        
        # DEBUG: Print what we're sending to the LLM
        print(f"\n[DEBUG - LLM Layer] Baseline results being sent to LLM:")
        print(f"  Number of rows: {len(rows)}")
        if rows:
            print(f"  First row: {rows[0]}")
            print(f"  Params used: {baseline.get('params', {})}")
        print()

    embedding_text = ""
    if embedding and "players" in embedding:
        players = embedding["players"][:10]
        embedding_text = "Embedding-based candidate players (top 10):\n"
        for p in players:
            embedding_text += (
                f"- {p['name']} ({p['position']}, {p['team']}), "
                f"goals={p['goals']}, assists={p['assists']}, "
                f"total_points={p['total_points']}, score={p.get('score', None)}\n"
            )

    # Shared header: who you are and how to behave
    # Check if season filter is active in params
    season_info = ""
    if baseline and "params" in baseline:
        params = baseline.get("params", {})
        if "season_name" in params:
            season_info = f"IMPORTANT: Data is filtered for season {params['season_name']} only.\n"
    
    header = (
        "You are an expert Fantasy Premier League (FPL) assistant. "
        "You must always base your reasoning on the structured context I give you "
        "(baseline query results + embedding candidates). "
        "Use clear English, and focus on FPL-relevant insights.\n"
        + season_info + "\n"
    )

    # Task-specific instructions
    if task == LLMTask.COMPARISON:
        instructions = (
            "TASK: Compare the most relevant 2–3 players for this question.\n"
            "- Explicitly compare strengths and weaknesses.\n"
            "- Mention goals, assists, total points, team, and role.\n"
            "- State which one you prefer and why.\n"
            "- Keep it concise but tactical (about 2–4 short paragraphs).\n\n"
        )

    elif task == LLMTask.CAPTAINCY:
        instructions = (
            "TASK: Suggest the best captaincy picks.\n"
            "- Prioritise players with high total points, goals or assists.\n"
            "- Consider reliability, penalty duties, and fixture difficulty if visible.\n"
            "- Provide 2–3 options, ranked, with short justification for each.\n"
            "- End with a clear recommended captain.\n\n"
        )

    elif task == LLMTask.STRATEGY:
        instructions = (
            "TASK: Give FPL strategy advice using this context.\n"
            "- Highlight patterns (e.g., which teams/positions score most).\n"
            "- Suggest how to structure the squad (premium vs budget, balance).\n"
            "- If chips or long-term planning are mentioned, give concrete advice.\n"
            "- Keep it focused on what the data implies, not generic textbook advice.\n\n"
        )

    elif task == LLMTask.WHY:
        instructions = (
            "TASK: Explain why the suggested players are good choices.\n"
            "- Use the stats from the context (goals, assists, total points).\n"
            "- Mention their role (position, team) and how that helps FPL.\n"
            "- Be explicit: 'I chose X because…'.\n"
            "- Keep it 1–3 short paragraphs.\n\n"
        )

    else:  # GENERIC
        instructions = (
            "TASK: Answer the user's FPL question using the context.\n"
            "- Use baseline and embedding data to support your answer.\n"
            "- Refer to players by name and team.\n"
            "- If it seems like a ranking question, list top 3–5 relevant players.\n"
            "- Be concise but clear.\n\n"
        )

    prompt = (
        header
        + instructions
        + "QUESTION:\n"
        + question
        + "\n\n"
        + baseline_text
        + "\n"
        + embedding_text
        + "\n"
        + "Now provide your final answer only. Do not restate the raw tables.\n"
    )

    return prompt


# ─────────────────────────────────────────────
# Main API function
# ─────────────────────────────────────────────


def generate_answer(
    question: str,
    baseline: Optional[Dict[str, Any]] = None,
    embedding: Optional[Dict[str, Any]] = None,
    model_name: str = "meta-llama/Llama-3.2-1B-Instruct",
    max_new_tokens: int = 256,
    temperature: float = 0.25,
) -> str:
    """
    High-level function used by the retrieval pipeline and UI.
    Returns a plain text answer from the LLM.
    """
    client = _get_client(model_name)

    # Decide task type based on the question + context
    task = detect_llm_task(question, baseline, embedding)
    prompt = build_prompt(question, baseline=baseline, embedding=embedding, task=task)

    # ⬇️ Use the SAME HF call you already had (chat or text_generation)
    # If you are currently using chat_completion, keep that; example:

    response = client.chat_completion(
        messages=[
            {"role": "user", "content": prompt}
        ],
        max_tokens=max_new_tokens,
        temperature=temperature,
    )

    # Assume HF returns an object with .choices[0].message["content"]
    try:
        text = response.choices[0].message["content"]
    except Exception:
        # Fallback if it's just a string
        text = str(response)

    return text.strip()

def generate_ensemble_answer(
    question: str,
    baseline: Optional[Dict[str, Any]],
    embedding: Optional[Dict[str, Any]],
    model_names: List[str],
    max_new_tokens: int = 256,
    temperature: float = 0.25,
) -> str:
    """
    Call several models and return a combined, human-readable answer.
    We **don’t** call another LLM to summarise – we just format them.
    """
    answers = []
    for m in model_names:
        try:
            ans = generate_answer(
                question=question,
                baseline=baseline,
                embedding=embedding,
                model_name=m,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
            )
            answers.append((m, ans))
        except Exception as e:
            answers.append((m, f"[ERROR calling model {m}: {e}]"))

    # Combine as a markdown-style report
    out = "# Ensemble Answer\n\n"
    for m, ans in answers:
        out += f"## Model: `{m}`\n\n{ans}\n\n---\n\n"
    return out.strip()
