"""Produce CPU grounding evidence using historical gold cards and fixed source annotations."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from pilot0.stage2.exp02_dispatch import dispatch_sandbox as structured_sandbox
from pilot0.stage2.exp02_generate import git, now, read_rows, sha
from pilot0.stage2.exp02_score import execution_checks
from pilot0.stage2.exp021_dispatch import dispatch_sandbox
from pilot0.stage2.exp021_grounding import assess_grounded, ground

ROOT = Path("results/EXP_002.02_semantic_scenario_compilation")
OLD = Path("results/EXP-002_interpretation_optimization/datasets")
PREVIOUS = Path("results/EXP_002.01_grounded_interpretation/datasets")
HISTORICAL = (
    (OLD / "regression_v1.jsonl", OLD / "references_v1.json"),
    (OLD / "heldout_v1.jsonl", OLD / "references_v1.json"),
    (PREVIOUS / "heldout_v2.jsonl", PREVIOUS / "references_v2.json"),
)
TESTS = ROOT / "preflight/test_results.txt"
CONTROLS = ROOT / "preflight/semantic_controls.jsonl"


def ready_proposal(card):
    return json.dumps({"status": "ready", "card": card}, ensure_ascii=False)


def historical_controls():
    evidence = {}
    with structured_sandbox() as sandbox:
        for path, refs_path in HISTORICAL:
            name = path.stem
            references = json.loads(refs_path.read_text())[name]
            results = []
            for item in read_rows(path):
                if item["status"] != "ready":
                    continue
                case_id, prompt, card = (item[key] for key in ("case_id", "prompt", "card"))
                quantities = ground(prompt, card)
                full_gate = assess_grounded(prompt, ready_proposal(card))
                checks = execution_checks(sandbox.execute(card), references[case_id])
                results.append({
                    "case_id": case_id, "quantity_audit": quantities, "full_status": full_gate["status"],
                    "full_reason": full_gate["reason"], "scientific_checks": checks,
                })
            field_errors = Counter(field for row in results for field in row["quantity_audit"]["errors"])
            fields = sum(len(row["quantity_audit"]["evidence"]) + len(row["quantity_audit"]["errors"])
                         for row in results)
            evidence[name] = {
                "inputs": {str(path): sha(path), str(refs_path): sha(refs_path)}, "total": len(results),
                "quantities_verified": sum(not row["quantity_audit"]["errors"] for row in results),
                "parameter_fields_verified": fields - sum(field_errors.values()), "parameter_fields_total": fields,
                "full_gate_accepted": sum(row["full_status"] == "ready" for row in results),
                "scientific_controls_passed": sum(all(row["scientific_checks"].values()) for row in results),
                "rejections_by_field": dict(field_errors),
                "false_rejections_by_reason": dict(Counter(row["full_reason"] for row in results
                                                          if row["full_status"] != "ready")),
                "cases": results,
            }
    return evidence


def fixed_semantic_controls():
    """Pass fixed annotations for the deterministic check, including optimistic claims on wrong candidates."""
    output = []
    with dispatch_sandbox() as baseline, dispatch_sandbox(semantic_enabled=True) as semantic:
        for row in read_rows(CONTROLS):
            proposal = json.loads(row["raw"])
            fields = proposal["card"]["parameters"]
            selection = {
                "operation": "requested", "operation_quote": row["operation_quote"],
                "sources": [{"field": field, "text": row["sources"].get(field, str(value)),
                             "applicability": "applicable"} for field, value in fields.items()],
            }
            e5 = baseline.execute(row["prompt"], row["raw"])
            e6 = semantic.execute(row["prompt"], row["raw"], semantic=json.dumps(selection, ensure_ascii=False))

            def verdict(trace):
                return {
                    "status": (trace["decision"] or {}).get("status"), "reason": (trace["decision"] or {}).get("reason"),
                    "grounding": (trace["decision"] or {}).get("grounding"),
                    "etn_requests": trace["etn_requests"], "acp_jobs": trace["acp_jobs"],
                    "dispatched": trace["dispatched"], "run_status": (trace["run"] or {}).get("status"),
                }

            output.append({
                "control_id": row["control_id"], "kind": row["kind"], "expected_status": row["expected_status"],
                "selection": selection, "E5": verdict(e5), "E6": verdict(e6),
            })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "preflight/grounding_controls.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Keep previous CPU evidence and use a new path: {args.output}")
    test_log = TESTS.read_text()
    count = re.search(r"^Ran (\d+) tests?\b", test_log, re.M)
    tests_pass = bool(count and re.search(r"^OK\s*$", test_log, re.M))
    history = historical_controls()
    semantic = fixed_semantic_controls()
    positive = [row for row in semantic if row["expected_status"] == "ready"]
    negative = [row for row in semantic if row["expected_status"] != "ready"]
    inventions = [row for row in negative if row["kind"] == "invented"]
    gate = {
        "deterministic_tests_pass": tests_pass,
        "structured_reference_executions_match": all(group["scientific_controls_passed"] == group["total"]
                                                      for group in history.values()),
        "historical_inventions_blocked": len(inventions) == 2 and all(
            not row[arm]["dispatched"] for row in inventions for arm in ("E5", "E6")
        ),
        "no_incorrect_dispatch_on_fixed_sources": all(not row["E6"]["dispatched"] for row in negative),
        "fixed_sources_can_recover_exact_cards": len(positive) == 6 and all(
            row["E6"]["run_status"] == "completed" for row in positive
        ),
    }
    summary = {
        "experiment_id": "EXP_002.02", "created_at": now(), "git_base_commit": git("rev-parse", "HEAD"),
        "inputs": {str(path): sha(path) for path in (TESTS, CONTROLS, Path(__file__).relative_to(Path.cwd()),
                                                     Path("pilot0/stage2/exp022_semantic.py"))},
        "test_count": int(count[1]) if count else 0, "gate": gate, "historical_gold": history,
        "fixed_selection_controls": {"E5_correct": sum(row["E5"]["run_status"] == "completed" for row in positive),
                                     "E6_correct": sum(row["E6"]["run_status"] == "completed" for row in positive),
                                     "positive_total": len(positive), "negative_total": len(negative),
                                     "cases": semantic},
    }
    with args.output.open("x") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(gate, indent=2))
    return int(not all(gate.values()))


if __name__ == "__main__":
    raise SystemExit(main())
