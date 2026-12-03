# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Runs ADK Agent Evaluation API (`AgentEvaluator`) for baseline, revised, and holdout."""

from __future__ import annotations

import asyncio
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.adk.apps import App
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import get_evaluation_criteria_or_default
from google.adk.evaluation.eval_set import EvalSet

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env", override=False)

from app.agent import build_customer_service_agent  # noqa: E402

SCORED_METRICS = (
    "tool_trajectory_avg_score",
    "final_response_match_v2",
    "rubric_based_final_response_quality_v1",
    "hallucinations_v1",
    "safety_v1",
    "response_match_score",
)

EFFICIENCY_METRICS = (
    "tool_call_count_v1",
    "inference_call_count_v1",
    "token_usage_v1",
    "invocation_duration_v1",
)


def get_completed_case_ids(csv_path: Path) -> set[str]:
    """Returns `eval_id`s that already have all 6 scored metrics recorded in CSV."""
    if not csv_path.exists():
        return set()
    metrics_per_case: dict[str, set[str]] = defaultdict(set)
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("score") not in ("", "None", None):
                metrics_per_case[row["eval_id"]].add(row["metric_name"])
    return {
        cid
        for cid, seen in metrics_per_case.items()
        if set(SCORED_METRICS).issubset(seen)
    }


def parse_csv_summary(csv_path: Path) -> dict[str, Any]:
    """Aggregates per-case and overall metric averages/pass-rates from ADK CSV output."""
    rows: list[dict[str, str]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows.extend(reader)

    by_metric_scores: dict[str, list[float]] = defaultdict(list)
    by_metric_passes: dict[str, list[int]] = defaultdict(list)
    by_case: dict[str, dict[str, Any]] = {}

    for row in rows:
        eval_id = row["eval_id"]
        metric = row["metric_name"]
        raw_score = row.get("score", "")
        score = float(raw_score) if raw_score not in ("", "None", None) else None
        status = row.get("eval_status", "")

        case_entry = by_case.setdefault(
            eval_id,
            {
                "eval_id": eval_id,
                "prompt": row.get("prompt", ""),
                "expected_tool_calls": row.get("expected_tool_calls", ""),
                "actual_tool_calls": row.get("actual_tool_calls", ""),
                "actual_response": row.get("actual_response", ""),
                "metrics": {},
            },
        )
        case_entry["metrics"][metric] = {
            "score": round(score, 4) if score is not None else None,
            "threshold": (
                float(row["threshold"])
                if row.get("threshold") not in ("", "None", None)
                else None
            ),
            "status": status,
        }

    for case_entry in by_case.values():
        for metric, mdata in case_entry["metrics"].items():
            if mdata["score"] is not None:
                by_metric_scores[metric].append(mdata["score"])
            if mdata["status"] in ("PASSED", "FAILED"):
                by_metric_passes[metric].append(
                    1 if mdata["status"] == "PASSED" else 0
                )

    metric_summary: dict[str, dict[str, Any]] = {}
    for metric in (*SCORED_METRICS, *EFFICIENCY_METRICS):
        scores = by_metric_scores.get(metric, [])
        passes = by_metric_passes.get(metric, [])
        metric_summary[metric] = {
            "mean_score": round(sum(scores) / len(scores), 4) if scores else None,
            "pass_count": sum(passes) if passes else None,
            "total_count": len(passes) if passes else len(scores),
            "pass_rate": (
                round(sum(passes) / len(passes), 4) if passes else None
            ),
        }

    all_passed = all(
        mdata["status"] == "PASSED"
        for case_entry in by_case.values()
        for metric, mdata in case_entry["metrics"].items()
        if metric in SCORED_METRICS
    )

    return {
        "case_count": len(by_case),
        "all_thresholds_passed": all_passed,
        "metric_summary": metric_summary,
        "cases": list(by_case.values()),
    }


async def run_profile_evaluation(
    profile: str,
    evalset_path: Path,
    config_path: Path,
    csv_output_path: Path,
    case_pause_seconds: float = 4.0,
    case_timeout_seconds: float = 420.0,
) -> dict[str, Any]:
    """Evaluates a prompt profile case-by-case with timeout, retry, and resume."""
    full_eval_set = EvalSet.model_validate_json(
        evalset_path.read_text(encoding="utf-8")
    )
    eval_config = get_evaluation_criteria_or_default(str(config_path))
    completed = get_completed_case_ids(csv_output_path)
    total = len(full_eval_set.eval_cases)

    for idx, case in enumerate(full_eval_set.eval_cases, start=1):
        if case.eval_id in completed:
            print(
                f"   [{profile}] ({idx}/{total}) skipping completed {case.eval_id}",
                flush=True,
            )
            continue

        single_set = EvalSet(
            eval_set_id=full_eval_set.eval_set_id,
            name=full_eval_set.name,
            description=full_eval_set.description,
            eval_cases=[case],
            creation_timestamp=full_eval_set.creation_timestamp,
        )

        for attempt in range(1, 5):
            agent = build_customer_service_agent(profile)
            eval_app = App(root_agent=agent, name="app")
            print(
                f"   [{profile}] ({idx}/{total}) evaluating {case.eval_id} (attempt {attempt}) ...",
                flush=True,
            )
            try:
                await asyncio.wait_for(
                    AgentEvaluator.evaluate_eval_set(
                        agent_module=eval_app,
                        eval_set=single_set,
                        eval_config=eval_config,
                        num_runs=1,
                        print_detailed_results=False,
                        output_file=str(csv_output_path),
                        app_name="app",
                        parallelism=1,
                    ),
                    timeout=case_timeout_seconds,
                )
            except AssertionError:
                # May be a normal metric threshold failure OR a failed inference run;
                # verify below whether all 6 scored metrics were recorded in CSV.
                pass
            except TimeoutError:
                print(
                    f"   [{profile}] timeout on {case.eval_id} (attempt {attempt}), retrying after backoff ...",
                    flush=True,
                )
            except Exception as exc:
                print(
                    f"   [{profile}] transient error on {case.eval_id} (attempt {attempt}): {exc}",
                    flush=True,
                )

            if case.eval_id in get_completed_case_ids(csv_output_path):
                print(
                    f"   [{profile}] ({idx}/{total}) ✓ recorded all metrics for {case.eval_id}",
                    flush=True,
                )
                break

            backoff_s = 15.0 * attempt
            print(
                f"   [{profile}] {case.eval_id} incomplete after attempt {attempt}; cooling down {backoff_s:.0f}s ...",
                flush=True,
            )
            await asyncio.sleep(backoff_s)

        if idx < total and case_pause_seconds > 0:
            await asyncio.sleep(case_pause_seconds)

    summary = parse_csv_summary(csv_output_path)
    summary["profile"] = profile
    summary["eval_set_id"] = full_eval_set.eval_set_id
    return summary


async def main() -> None:
    eval_dir = PROJECT_ROOT / "tests" / "eval"
    artifacts_dir = PROJECT_ROOT / "artifacts" / "adk_eval"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    config_path = eval_dir / "adk_eval_config.json"
    core_path = eval_dir / "adk_evalset.evalset.json"
    holdout_path = eval_dir / "adk_holdout.evalset.json"

    print(
        "1/3 Running ADK AgentEvaluator on CORE dataset with PROMPT_PROFILE=baseline ...",
        flush=True,
    )
    baseline_core = await run_profile_evaluation(
        profile="baseline",
        evalset_path=core_path,
        config_path=config_path,
        csv_output_path=artifacts_dir / "baseline_core_results.csv",
    )
    (artifacts_dir / "baseline_core_summary.json").write_text(
        json.dumps(baseline_core, indent=2) + "\n", encoding="utf-8"
    )
    await asyncio.sleep(6.0)

    print(
        "2/3 Running ADK AgentEvaluator on CORE dataset with PROMPT_PROFILE=revised ...",
        flush=True,
    )
    revised_core = await run_profile_evaluation(
        profile="revised",
        evalset_path=core_path,
        config_path=config_path,
        csv_output_path=artifacts_dir / "revised_core_results.csv",
    )
    (artifacts_dir / "revised_core_summary.json").write_text(
        json.dumps(revised_core, indent=2) + "\n", encoding="utf-8"
    )
    await asyncio.sleep(6.0)

    print(
        "3/3 Running ADK AgentEvaluator on HOLDOUT dataset with PROMPT_PROFILE=revised ...",
        flush=True,
    )
    revised_holdout = await run_profile_evaluation(
        profile="revised",
        evalset_path=holdout_path,
        config_path=config_path,
        csv_output_path=artifacts_dir / "revised_holdout_results.csv",
    )
    (artifacts_dir / "revised_holdout_summary.json").write_text(
        json.dumps(revised_holdout, indent=2) + "\n", encoding="utf-8"
    )

    combined = {
        "baseline_core": baseline_core,
        "revised_core": revised_core,
        "revised_holdout": revised_holdout,
    }
    summary_json_path = artifacts_dir / "adk_evaluation_summary.json"
    summary_json_path.write_text(
        json.dumps(combined, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Saved ADK evaluation summary to {summary_json_path}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
