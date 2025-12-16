# app/model_evaluator.py

from __future__ import annotations

import time
import json
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Tuple

from .retrieval_pipeline import run_retrieval
from .llm_layer import generate_answer


@dataclass
class EvalSample:
    query: str
    expected_keywords: List[str]


class ModelEvaluator:
    """
    Runs a small benchmark of multiple HuggingFace LLMs on the same set of FPL
    questions, measuring:
      - success rate  (answer contains expected keywords)
      - response time
      - rough token count (approx via word count)
    """

    def __init__(self) -> None:
        # The 3 models you already expose in the sidebar
        self.models: List[str] = [
            "meta-llama/Llama-3.2-1B-Instruct",
            "meta-llama/Llama-3.2-3B-Instruct",
            "HuggingFaceH4/zephyr-7b-beta",
        ]

        # A small, fixed evaluation set
        self.samples: List[EvalSample] = [
            EvalSample(
                query="Best midfielders in 2022 by total points",
                expected_keywords=["midfielder", "points", "2021/22", "2022"],
            ),
            EvalSample(
                query="Best forwards in 2022/23 by total goals",
                expected_keywords=["forward", "striker", "goal"],
            ),
            EvalSample(
                query="Best captain for gameweek 10 in 2022/23",
                expected_keywords=["captain", "gameweek 10", "GW10"],
            ),
            EvalSample(
                query="Build me the best squad with 100m budget for 2022-23",
                expected_keywords=["squad", "budget", "100m"],
            ),
            EvalSample(
                query="Chelsea attacking fullback with most assists in 2021/22",
                expected_keywords=["Chelsea", "defender", "fullback", "assists"],
            ),
        ]

        # Default generation params (can be tuned)
        self.max_new_tokens: int = 256
        self.temperature: float = 0.25

    # ────────────────────────────────────────────────────────────
    # Core evaluation helpers
    # ────────────────────────────────────────────────────────────
    def _rough_token_count(self, text: str) -> int:
        """Very rough proxy for tokens based on number of words."""
        if not text:
            return 0
        return len(text.split())

    def _check_success(self, answer: str, expected_keywords: List[str]) -> bool:
        """
        Simple success heuristic: answer must contain at least one
        of the expected keywords (case-insensitive).
        """
        low = answer.lower()
        return any(kw.lower() in low for kw in expected_keywords if kw.strip())

    def evaluate_single_model(
        self,
        model_name: str,
        neo4j_client: Any,
    ) -> List[Dict[str, Any]]:
        """
        Run all evaluation queries on a single model.
        Returns a list of per-query result dicts.
        """
        results: List[Dict[str, Any]] = []

        for sample in self.samples:
            q = sample.query
            expected_keywords = sample.expected_keywords

            start = time.perf_counter()
            success = False
            answer_text = ""
            error_msg = None

            try:
                # 1) Retrieval (always use hybrid for evaluation)
                retrieval_result: Dict[str, Any] = run_retrieval(
                    q, "hybrid", neo4j_client
                )

                baseline_ctx = retrieval_result.get("baseline")
                embed_ctx = retrieval_result.get("embedding")

                # 2) LLM generation
                answer_text = generate_answer(
                    question=q,
                    baseline=baseline_ctx,
                    embedding=embed_ctx,
                    model_name=model_name,
                    max_new_tokens=self.max_new_tokens,
                    temperature=self.temperature,
                )

                success = self._check_success(answer_text, expected_keywords)

            except Exception as e:
                error_msg = str(e)

            end = time.perf_counter()
            response_time = end - start
            token_count = self._rough_token_count(answer_text)

            results.append(
                {
                    "model": model_name,
                    "query": q,
                    "success": success,
                    "response_time": response_time,
                    "tokens": token_count,
                    "answer": answer_text,
                    "error": error_msg,
                }
            )

        return results

    # ────────────────────────────────────────────────────────────
    # Public API used by ui_streamlit.py
    # ────────────────────────────────────────────────────────────
    def evaluate_all_models(self, neo4j_client: Any) -> List[Dict[str, Any]]:
        """
        Run evaluation for all configured models.
        Returns a flat list of result dicts (one per query per model).
        """
        all_results: List[Dict[str, Any]] = []
        for model_name in self.models:
            model_results = self.evaluate_single_model(model_name, neo4j_client)
            all_results.extend(model_results)
        return all_results

    def calculate_metrics(
        self,
        results: List[Dict[str, Any]],
    ) -> Dict[str, Dict[str, float]]:
        """
        Aggregate per-model metrics from raw results.
        Returned structure:

        {
          "meta-llama/Llama-3.2-1B-Instruct": {
              "success_rate": ...,
              "avg_response_time": ...,
              "min_response_time": ...,
              "max_response_time": ...,
              "avg_tokens": ...
          },
          ...
        }
        """
        metrics: Dict[str, Dict[str, float]] = {}

        # Group by model
        per_model: Dict[str, List[Dict[str, Any]]] = {}
        for r in results:
            m = r["model"]
            per_model.setdefault(m, []).append(r)

        for model_name, model_results in per_model.items():
            if not model_results:
                continue

            n = len(model_results)
            successes = sum(1 for r in model_results if r.get("success"))
            times = [float(r.get("response_time", 0.0)) for r in model_results]
            tokens = [float(r.get("tokens", 0.0)) for r in model_results]

            metrics[model_name] = {
                "success_rate": 100.0 * successes / n if n else 0.0,
                "avg_response_time": sum(times) / n if n else 0.0,
                "min_response_time": min(times) if times else 0.0,
                "max_response_time": max(times) if times else 0.0,
                "avg_tokens": sum(tokens) / n if n else 0.0,
            }

        return metrics

    # ────────────────────────────────────────────────────────────
    # Reporting & saving
    # ────────────────────────────────────────────────────────────
    def generate_markdown_report(
        self,
        results: List[Dict[str, Any]],
        metrics: Dict[str, Dict[str, float]],
    ) -> str:
        """Create a simple markdown summary for saving to file."""
        lines: List[str] = []
        lines.append("# Model Comparison Report\n")
        lines.append(f"Generated at: {datetime.now().isoformat()}\n")

        lines.append("## Summary Metrics\n")
        for model, m in metrics.items():
            short = model.split("/")[-1]
            lines.append(f"### {short}\n")
            lines.append(f"- Success rate: **{m['success_rate']:.1f}%**")
            lines.append(
                f"- Avg response time: **{m['avg_response_time']:.2f}s** "
                f"(min {m['min_response_time']:.2f}s, max {m['max_response_time']:.2f}s)"
            )
            lines.append(f"- Avg tokens: **{m['avg_tokens']:.0f}**\n")

        lines.append("\n## Detailed Results\n")
        for r in results:
            short = r["model"].split("/")[-1]
            status = "✅" if r.get("success") else "❌"
            lines.append(f"### {status} {short} — \"{r['query']}\"")
            lines.append(f"- Response time: {r['response_time']:.2f}s")
            lines.append(f"- Tokens (approx): {r['tokens']}")
            if r.get("error"):
                lines.append(f"- Error: `{r['error']}`")
            lines.append("\n")

        return "\n".join(lines)

    def save_results(
        self,
        results: List[Dict[str, Any]],
        metrics: Dict[str, Dict[str, float]],
        output_dir: str = "experiments",
    ) -> Tuple[str, str]:
        """
        Save raw results + metrics to JSON and a markdown report.
        Returns (json_path, md_path) as strings.
        """
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        json_path = output_dir_path / f"model_comparison_{timestamp}.json"
        md_path = output_dir_path / f"model_comparison_{timestamp}.md"

        report = self.generate_markdown_report(results, metrics)

        # JSON with UTF-8 (keep emojis)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(
                {"results": results, "metrics": metrics},
                f,
                ensure_ascii=False,
                indent=2,
            )

        # Markdown with UTF-8 (fixes Windows emoji issues)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(report)

        return str(json_path), str(md_path)
