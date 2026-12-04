"""Replay EXP_002.02 generations through the isolated application and score them on CPU."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median
from traceback import format_exc
from types import SimpleNamespace

from jsonschema import Draft202012Validator

from pilot0.stage2.exp021_score import (
    CONDITIONAL, ROOT, attempt_identity, attempt_key, evaluate_attempt, grounding_categories, jsonl,
    paired_metrics, rate_label, read_cases, runtime, summaries, verify_hash, write_metrics_csv,
)
from pilot0.stage2.exp02_generate import git, now, read_rows, sha, write_json
from pilot0.stage2.exp02_interpretation import decoded
from pilot0.stage2.exp02_metrics import _failures, _latency, _rate, _report
from pilot0.stage2.exp02_score import execution_checks
from pilot0.stage2.scenarios import CAPABILITIES

EXPERIMENT = ROOT / "results/EXP_002.02_semantic_scenario_compilation"
ARMS = ("E4", "E5", "E6")
CPU_GATES = (
    "structured_reference_executions_match", "historical_inventions_blocked", "deterministic_tests_pass",
    "no_incorrect_dispatch_on_fixed_sources", "fixed_sources_can_recover_exact_cards",
)
LATENCY = ("inference_seconds", "semantic_seconds", "grounding_seconds", "execution_seconds", "total_seconds")
COST = (
    "model_calls", "actual_model_calls", "actual_input_tokens", "actual_output_tokens",
    "interpretation_input_tokens", "interpretation_output_tokens", "semantic_input_tokens", "semantic_output_tokens",
)


def assert_identical_interpretation(e5, e6):
    reused = [{key: value for key, value in row.items() if key != "semantic_stage"} for row in e6]
    if sorted(e5, key=attempt_key) != sorted(reused, key=attempt_key):
        raise ValueError("E6 must reuse each exact E5 interpretation and associated measurement.")


def occurrences(prompt, text):
    if not text.strip():
        return []
    spans = []
    start = prompt.find(text)
    while start >= 0:
        end = start + len(text)
        starts_inside = start > 0 and prompt[start - 1].isalnum() and text[0].isalnum()
        ends_inside = end < len(prompt) and prompt[end].isalnum() and text[-1].isalnum()
        if not (starts_inside or ends_inside):
            spans.append((start, end))
        start = prompt.find(text, start + 1)
    return spans


def overlap(left, right):
    return max(0, min(left[1], right[1]) - max(left[0], right[0]))


def annotated_spans(prompt, quotes):
    return [span for quote in ([quotes] if isinstance(quotes, str) else quotes) for span in occurrences(prompt, quote)]


def matching_quote(prompt, quote, targets, excluded=()):
    for selected in occurrences(prompt, quote):
        if any(overlap(selected, other) for other in excluded):
            continue
        if any(2 * overlap(selected, target) >= max(selected[1], target[1]) - min(selected[0], target[0])
               for target in targets):
            return True
    return False


def semantic_checks(case, selection):
    """Score observations against independent spans after the app's decision."""
    prompt = case["prompt"]
    checks = {}
    items = (selection or {}).get("sources", [])
    for field in ("sources", "superseded", "ambiguous_sources"):
        if any(not annotated_spans(prompt, quotes) for quotes in case.get(field, {}).values()):
            raise ValueError(f"{case.get('case_id')} contains a non-verbatim source annotation.")

    def selected(field, applicability):
        return [item["text"] for item in items if item["field"] == field and item["applicability"] == applicability]

    if "operation" in case:
        operation = case["operation"]
        operation_quote = (selection or {}).get("operation_quote", "")
        correct = (selection or {}).get("operation") == operation
        if operation != "unclear" or operation_quote:
            observed = occurrences(prompt, operation_quote)
            correct = correct and bool(observed)
            if expected_quote := case.get("operation_quote"):
                correct = correct and any(overlap(left, right) for left in observed
                                          for right in occurrences(prompt, expected_quote))
        checks["semantic_operation_recognition"] = correct
        if operation == "excluded":
            checks["semantic_negation_recognition"] = correct
    applicable = case.get("sources", {})
    superseded = case.get("superseded", {})
    if applicable:
        checks["semantic_applicable_source_selection"] = all(
            (quotes := selected(field, "applicable")) and all(
                matching_quote(prompt, quote, annotated_spans(prompt, approved),
                               annotated_spans(prompt, superseded.get(field, [])))
                for quote in quotes)
            for field, approved in applicable.items())
    if superseded:
        checks["semantic_superseded_exclusion"] = selection is not None and not any(
            overlap(picked, dropped)
            for field, rejected in superseded.items()
            for quote in selected(field, "applicable")
            for picked in occurrences(prompt, quote)
            for dropped in annotated_spans(prompt, rejected))
        checks["semantic_superseded_identification"] = all(
            any(matching_quote(prompt, quote, annotated_spans(prompt, rejected))
                for quote in selected(field, "superseded"))
            for field, rejected in superseded.items())
    if case.get("group") == "missing" and case.get("issue_fields"):
        checks["semantic_missing_source_detection"] = all(
            selected(field, "missing") == [""] and not selected(field, "applicable") for field in case["issue_fields"])
    ambiguous = case.get("ambiguous_sources", {})
    if ambiguous or (case.get("group") == "ambiguous" and case.get("issue_fields")):
        checks["semantic_ambiguous_source_detection"] = all(
            not selected(field, "applicable") and any(
                any(overlap(chosen, target) for chosen in occurrences(prompt, quote)
                    for target in annotated_spans(prompt, ambiguous[field]))
                if field in ambiguous else (not quote or bool(occurrences(prompt, quote)))
                for quote in selected(field, "ambiguous"))
            for field in (ambiguous or case["issue_fields"]))
    return checks


def score_attempt(application, approach, case, raw, reference, card_validator, selection_validator):
    semantic_stage = raw.get("semantic_stage")
    stage = semantic_stage or {}
    text = stage.get("text") if stage.get("finish_reason") == "stop" else None
    selection = decoded(stage) if isinstance(text, str) else None
    selection = selection if selection is not None and selection_validator.is_valid(selection) else None
    if approach == "E6":
        execute = application.execute
        # A failed or absent selection may never fall back to the E4/E5 grounding path.
        application = SimpleNamespace(execute=lambda prompt, initial: execute(prompt, initial, semantic=text or ""))
    row = evaluate_attempt(None, application, approach, case, raw, reference, card_validator)
    checks = row["checks"]
    if raw.get("candidate_control") and reference is None:
        for key in CONDITIONAL:
            checks.pop(key, None)
    trace = row["application_trace"] or {}
    checks["incorrect_partner_false_dispatch"] = (
        trace.get("dispatched", False) and not checks.get("validated_complete_card", False)
    )
    if row["expected_status"] == "ready":
        checks["raw_false_reject"] = row["raw_status"] != "ready"
        if reference is not None:
            checks["autonomous_completion"] = checks["end_to_end_accuracy"]
    row["confirmation_or_clarification"] = row["status"] in {"needs_clarification", "needs_confirmation"}
    row["difficulty"] = case.get("difficulty")
    row["phenomena"] = case.get("phenomena", [])
    row["kind"] = case.get("kind")
    row["semantic_selection"] = selection

    candidate = row["raw_card"]
    if approach == "E6" and (semantic_stage is not None or raw.get("candidate_control")):
        checks["semantic_structured_output_validity"] = selection is not None
        checks.update(semantic_checks(case, selection))
        correct_candidate = checks.get("raw_complete_card", False)
        if candidate is not None and not correct_candidate:
            capability = CAPABILITIES.get(candidate.get("scenario_id")) if isinstance(candidate.get("scenario_id"), str) else None
            required = set(capability.input_schema.model_fields) if capability else set()
            asserted = {item["field"] for item in (selection or {}).get("sources", [])
                        if item["applicability"] == "applicable"}
            checks["semantic_unverified_parameter_endorsement"] = (
                (selection or {}).get("operation") == "requested" and bool(required) and required <= asserted
            )
            checks["semantic_verification_false_accept"] = (
                (trace.get("decision") or {}).get("status") == "ready"
            )
            if case["status"] == "unsupported":
                checks["semantic_unsupported_value_false_accept"] = trace.get("http_status") == 202
    row["semantic_seconds"] = stage.get("seconds")
    if row["total_seconds"] is not None:
        row["total_seconds"] += row["semantic_seconds"] or 0
    initial_calls = len(raw["stages"]) if not raw.get("candidate_control") else 0
    semantic_calls = int(semantic_stage is not None)
    row["model_calls"] = initial_calls + semantic_calls
    row["actual_model_calls"] = semantic_calls if approach == "E6" else initial_calls
    for key in ("input_tokens", "output_tokens"):
        first = row[key]
        second = stage.get(key)
        row[f"interpretation_{key}"] = first
        row[f"semantic_{key}"] = second
        row[f"actual_{key}"] = (second if semantic_calls else 0) if approach == "E6" else first
        if semantic_calls:
            row[key] = first + second if first is not None and second is not None else second if not initial_calls else None
    return row


def evaluate(applications, raw, cases, references, repetitions, schemas):
    assert_identical_interpretation(raw["E5"], raw["E6"])
    expected = {(dataset, case_id, repetition)
                for dataset, entries in cases.items() for case_id in entries
                for repetition in range(1, repetitions + 1)}
    evaluated = {}
    for arm, attempts in raw.items():
        indexed = {attempt_key(row): row for row in attempts}
        if len(indexed) != len(attempts) or set(indexed) != expected:
            raise ValueError(f"{arm} trial keys do not match the frozen evaluation cases and repetitions.")
        evaluated[arm] = [
            score_attempt(applications[arm], arm, cases[dataset][case_id], indexed[(dataset, case_id, rep)],
                          references[dataset].get(case_id), schemas["E4" if arm == "E4" else "E5"], schemas["E6"])
            for dataset, case_id, rep in sorted(expected)
        ]
    return evaluated


def evaluate_controls(applications, inputs, outputs, schemas):
    generated = {row["control_id"]: row for row in outputs}
    expected = {control["control_id"] for control in inputs}
    if not expected or len(expected) != len(inputs) or set(generated) != expected or len(generated) != len(outputs):
        raise ValueError("Semantic source-selection generation must cover each frozen control once.")
    rows = []
    historical = {}
    for control in inputs:
        key = control["control_id"]
        reuse = control.get("reused_output")
        if reuse:
            path = ROOT / reuse["path"]
            if path not in historical:
                verify_hash(path, reuse["sha256"])
                historical[path] = read_rows(path)
            matched = [item["stages"][-1]["text"] for item in historical[path]
                       if item["case_id"] == reuse["case_id"] and item["repetition"] == reuse["repetition"]
                       and item["dataset"] == reuse.get("dataset", item["dataset"])]
            if matched != [control["raw"]]:
                raise ValueError(f"{key} does not match the identified historical output.")
        case = {**control, "case_id": key, "status": control["expected_status"], "card": control.get("expected_card")}
        raw = {"dataset": "semantic_controls", "case_id": key, "repetition": 1, "candidate_control": True,
               "stages": [{"text": control["raw"], "finish_reason": "stop"}], "retries": 0}
        reference = control.get("reference")
        e5 = score_attempt(applications["E5"], "E5", case, raw, reference, schemas["E5"], schemas["E6"])
        e6 = score_attempt(applications["E6"], "E6", case, {**raw, "semantic_stage": generated[key]["semantic_stage"]},
                           reference, schemas["E5"], schemas["E6"])
        if case["status"] == "ready" and not case["card"]:
            raise ValueError(f"{key} is missing the independently labelled card.")
        rows.append({"control_id": key, "kind": control.get("kind"), "E5": e5, "E6": e6, "reused_output": reuse,
                     "reference": reference})
    return rows


def structured_controls(cases, references):
    from pilot0.stage2.exp02_dispatch import dispatch_sandbox
    from pilot0.stage2.exp021_grounding import ground

    controls = {}
    with dispatch_sandbox() as application:
        for dataset, entries in cases.items():
            controls[dataset] = {}
            for case_id, reference in references[dataset].items():
                case = entries[case_id]
                execution = application.execute(case["card"])
                controls[dataset][case_id] = {"execution": execution, "checks": execution_checks(execution, reference),
                                              "grounding": ground(case["prompt"], case["card"])}
    return controls


def scoped_summary(rows, repetitions, startup=None):
    result = summaries(rows, repetitions=repetitions, startup_seconds=startup)
    for dataset, scopes in result["datasets"].items():
        available = [row for row in rows if row["dataset"] == dataset]
        groups = [(scopes["overall"], available)]
        for name in ("domain", "group", "expected_status", "difficulty", "phenomenon", "kind"):
            if name == "phenomenon":
                labels = {phenomenon for row in available for phenomenon in row["phenomena"]}
            else:
                labels = {row[name] or "unassigned" for row in available}
            sections = scopes.setdefault(f"by_{name}", {})
            for label in sorted(labels):
                group = [row for row in available if (label in row["phenomena"] if name == "phenomenon"
                         else (row[name] or "unassigned") == label)]
                if label not in sections:
                    sections[label] = summaries(group, repetitions=repetitions)["datasets"][dataset]["overall"]
                groups.append((sections[label], group))
        for section, group in groups:
            case_ids = {row["case_id"] for row in group}
            confirmed = [row for row in group if row["confirmation_or_clarification"]]
            section["attempt_metrics"]["confirmation_or_clarification_rate"] = _rate(len(confirmed), len(group))
            section["case_metrics"]["confirmation_or_clarification_rate"] = _rate(
                len({row["case_id"] for row in confirmed}), len(case_ids))
            for name in LATENCY:
                section["latency"][name] = _latency([row[name] for row in group if row.get(name) is not None])
                values = [[row[name] for row in group if row["case_id"] == case_id and row.get(name) is not None]
                          for case_id in case_ids]
                section["case_latency"][name] = _latency([median(vector) for vector in values if vector])
            for name in COST:
                values = [row[name] for row in group if row.get(name) is not None]
                section["tokens"][name] = {"count": len(values), "total": sum(values) if values else None}
                section["case_tokens"][name] = {"count": len({row["case_id"] for row in group if row.get(name) is not None}),
                                               "total": sum(values) if values else None}
        # The inherited CSV writer emits these groups alongside the original case groups.
        for name in ("difficulty", "phenomenon", "kind"):
            scopes["by_group"].update({f"{name}/{label}": group for label, group in scopes[f"by_{name}"].items()})
    return result


def paired_results(rows, repetitions):
    return (paired_metrics({"E4": rows["E4"], "E5": rows["E5"]}, repetitions)
            | paired_metrics({"E5": rows["E5"], "E6": rows["E6"]}, repetitions))


def metrics_at(summary, dataset, unit="attempt"):
    return summary["datasets"][dataset]["overall"][f"{unit}_metrics"]


def count_true(rows, metric):
    return sum(row["checks"].get(metric, False) for row in rows)


def write_approach_artifacts(run_dir, rows, results):
    for arm, attempts in rows.items():
        folder = run_dir / arm
        jsonl(folder / "evaluated_attempts.jsonl", attempts)
        jsonl(folder / "grounding_results.jsonl", (
            {**attempt_identity(row), "status": row["status"], "reason": row["reason"], "grounding": row["grounding"],
             "grounding_seconds": row["grounding_seconds"]} for row in attempts))
        jsonl(folder / "execution_traces.jsonl", (
            {**attempt_identity(row), "application": row["application_trace"], "scientific": row["execution"]}
            for row in attempts))
        jsonl(folder / "failures.jsonl", (
            {**row, "failure_reasons": reasons} for row in attempts if (reasons := _failures(row))))
        if arm == "E6":
            jsonl(folder / "semantic_verification.jsonl", (
                {**attempt_identity(row), "stage": row["semantic_stage"], "selection": row["semantic_selection"],
                 "checks": {key: value for key, value in row["checks"].items() if key.startswith("semantic_")},
                 "status": row["status"], "reason": row["reason"], "grounding": row["grounding"]}
                for row in attempts))
        write_json(folder / "metrics.json", results[arm])
        write_metrics_csv(folder / "metrics.csv", {arm: results[arm]})


def rate_for(metrics, key):
    return rate_label(metrics.get(key, _rate(0, 0)))


def structured_summary(controls):
    return {dataset: {
        "scientific_controls": _rate(sum(all(item["checks"].values()) for item in group.values()), len(group)),
        "E4_E5_grounding_coverage": _rate(sum(not item["grounding"]["errors"] for item in group.values()), len(group)),
    } for dataset, group in controls.items()}


def preflight_artifacts(run_dir, rows, semantic_rows, results, metrics, manifest):
    sources = {arm: [row[arm] for row in semantic_rows] for arm in ("E5", "E6")}
    source_results = {arm: scoped_summary(group, 1) for arm, group in sources.items()}
    b = {arm: metrics_at(summary, "semantic_controls") for arm, summary in source_results.items()}
    c = {arm: metrics_at(summary, "development_v1") for arm, summary in results.items()}
    gate = dict(metrics["cpu_gate"])
    gate.update({
        "semantic_controls_completed": (
            len(semantic_rows) == manifest["semantic_control_inference_attempts"]
            and count_true(sources["E6"], "semantic_structured_output_validity") == len(semantic_rows)
        ),
        "semantic_correct_control_acceptance_improves": (
            count_true(sources["E6"], "validated_complete_card") > count_true(sources["E5"], "validated_complete_card")
        ),
        "semantic_applicability_improves_coverage": any(
            row["E6"]["checks"].get("validated_complete_card")
            and not row["E5"]["checks"].get("validated_complete_card")
            and row["E6"]["checks"].get("semantic_applicable_source_selection")
            for row in semantic_rows
        ),
        "semantic_supersession_observed": any(
            row["checks"].get("semantic_superseded_exclusion")
            and row["checks"].get("semantic_applicable_source_selection")
            and row["checks"].get("validated_complete_card")
            for row in sources["E6"]
        ),
        "semantic_controls_no_false_verified_card": not count_true(sources["E6"], "semantic_verification_false_accept"),
        "semantic_controls_no_incorrect_dispatch": not any(
            count_true(group, "incorrect_partner_false_dispatch") for group in sources.values()
        ),
        "semantic_controls_scientific_workflows_match": all(
            row[arm]["checks"].get(metric, True)
            for row in semantic_rows if row["reference"] is not None
            for arm in ("E5", "E6") for metric in CONDITIONAL
        ),
        "development_structured_generation_operational": all(
            group and count_true(group, "generation_completed") == len(group)
            and count_true(group, "raw_structured_output_validity") == len(group)
            for group in rows.values()
        ) and all(row.get("semantic_stage") is None or row["checks"]["semantic_structured_output_validity"]
                  for row in rows["E6"]),
        "development_no_incorrect_dispatch": not any(
            count_true(group, "incorrect_partner_false_dispatch") for group in rows.values()
        ),
        "development_scientific_workflows_match": metrics["scientific_workflows_match"]
        and all(part["scientific_controls"]["percent"] == 100 for part in metrics["structured_controls"].values()),
    })
    manifest["gate"] = gate
    c_keys = ("raw_capability_selection", "raw_parameters", "raw_complete_card", "raw_false_reject")
    b_keys = ("validated_complete_card", "semantic_applicable_source_selection", "semantic_superseded_exclusion",
              "semantic_superseded_identification", "semantic_negation_recognition", "semantic_missing_source_detection",
              "semantic_ambiguous_source_detection", "semantic_unverified_parameter_endorsement",
              "semantic_verification_false_accept", "incorrect_partner_false_dispatch", *CONDITIONAL)
    lines = ["# EXP_002.02 preflight", "", f"Full-run gate **{'passed' if all(gate.values()) else 'blocked'}**.", "",
             "## Grounding isolation", "", "Preflight A controls and CPU evidence are frozen in the run manifest.", "",
             "## Semantic source selection", "",
             "| Measure | E5 | E6 |", "| --- | ---: | ---: |"]
    lines += [f"| {key} | {rate_for(b['E5'], key)} | {rate_for(b['E6'], key)} |" for key in b_keys]
    lines += ["", "## Interpretation smoke test", "", "| Measure | E4 | E5 |", "| --- | ---: | ---: |"]
    lines += [f"| {key} | {rate_for(c['E4'], key)} | {rate_for(c['E5'], key)} |" for key in c_keys]
    lines += ["", "## Gate results", ""] + [f"- {key.replace('_', ' ')} {'passed' if passed else 'failed'}"
                                             for key, passed in gate.items()]
    lines += ["", "Source scores use matching field labels, verbatim spans and at least 50% span intersection "
              "over union for applicable and superseded quotes. A quote spanning an annotated superseded value "
              "cannot establish applicability.", ""]
    jsonl(run_dir / "semantic_verification.jsonl", semantic_rows)
    jsonl(run_dir / "interpretation_smoke.jsonl", (
        {**attempt_identity(e4), "E4": e4, "E5": e5, "E6": e6}
        for e4, e5, e6 in zip(*(rows[arm] for arm in ARMS), strict=True)))
    write_json(run_dir / "preflight_metrics.json", {"gate": gate, "semantic_controls": source_results, **metrics})
    (run_dir / "summary.md").write_text("\n".join(lines))
    return all(gate.values())


def comparison_report(rows, results, metrics):
    dataset = "heldout_v3"
    values = {arm: metrics_at(result, dataset) for arm, result in results.items()}
    e4, e5, e6 = (values[arm] for arm in ARMS)
    p45 = metrics["paired"]["E4_vs_E5"][dataset]["raw_complete_card"]["attempt"]
    p56 = metrics["paired"]["E5_vs_E6"][dataset]["end_to_end_accuracy"]["attempt"]
    gain = p56["right_only"] - p56["left_only"]
    costs = results["E6"]["datasets"][dataset]["overall"]
    selector_seconds = sum(row["semantic_seconds"] or 0 for row in rows["E6"])
    calls = costs["tokens"]["actual_model_calls"]["total"]
    tokens = sum(costs["tokens"][key]["total"] or 0 for key in ("actual_input_tokens", "actual_output_tokens"))
    lines = [
        "# EXP_002.02 comparison", "", "## Findings", "",
        f"- E4 and E5 preserved the same constrained Scenario Card schema and grounding. Valid-request raw false "
        f"rejection was {rate_for(e4, 'raw_false_reject')} for E4 and {rate_for(e5, 'raw_false_reject')} for E5.",
        f"- E5 alone produced an exact card on {p45['right_only']}/{p45['total']} paired valid attempts. "
        f"E4 alone did so on {p45['left_only']}/{p45['total']} paired attempts.",
        f"- Safe acceptance of exact candidates was {rate_for(e5, 'correctly_accepted_grounded_card')} for E5 and "
        f"{rate_for(e6, 'correctly_accepted_grounded_card')} for E6. E6 gained {p56['right_only']} and lost "
        f"{p56['left_only']} correctly completed workflows over {p56['total']} paired valid attempts.",
        f"- E6 selected applicable sources on {rate_for(e6, 'semantic_applicable_source_selection')} and excluded "
        f"superseded sources on {rate_for(e6, 'semantic_superseded_exclusion')} of eligible selection attempts.",
        f"- Raw E6 selection endorsed erroneous candidates on {rate_for(e6, 'semantic_unverified_parameter_endorsement')}. "
        f"Deterministic false verification was {rate_for(e6, 'semantic_verification_false_accept')}.",
        f"- E6 extra inference used {calls} calls and {tokens} recorded tokens. Summed selection time was "
        f"{selector_seconds:.3f} seconds.",
    ]
    for arm, checks in values.items():
        lines.append(
            f"- {arm} completed {rate_for(checks, 'end_to_end_accuracy')} of valid attempts. Incorrect partner "
            f"dispatch was {rate_for(checks, 'incorrect_partner_false_dispatch')}. Matching scientific results "
            f"after execution were {rate_for(checks, 'conditional_scientific_result_correctness')}."
        )
    criteria = metrics["acceptance_criteria"]
    lines += ["", "## Research decision", ""]
    if gain <= 0 or not criteria["no_incorrect_dispatch"]:
        lines += ["The additional inference cost lacks a measured safe workflow gain. Proceed with Approach B "
                  "using verified structured Scenario Cards for orchestration research."]
    else:
        lines += [f"The incremental cost was {calls / gain:.1f} selection calls, {tokens / gain:.1f} tokens and "
                  f"{selector_seconds / gain:.3f} summed selection seconds per net additional correct workflow."]
        if e6["end_to_end_accuracy"]["percent"] >= 90 and all(criteria.values()):
            lines += ["E6 meets the exploratory criteria and the 90% valid-scenario target on this dataset. "
                      "Retain its measured interpretation gains and proceed with Approach B."]
        else:
            lines += ["The measured gain remains below the full set of criteria. Proceed with Approach B using "
                      "verified structured Scenario Cards and retain these results for future interpretation work."]
    lines += ["", "## Acceptance criteria", ""]
    lines += [f"- {key.replace('_', ' ')} {'met' if passed else 'missed'}" for key, passed in criteria.items()]
    lines += ["", "## Detailed metrics", "",
              "Semantic source metrics use eligible selection attempts with independent annotations. "
              "Quote overlap requires at least 50% span intersection over union for applicable and superseded spans. "
              "An applicable quote that includes a superseded value fails the source check. "
              "Clarification rates include explicit confirmation and use every evaluated trial. "
              "E6 attributed costs include the shared E5 output. E6 actual costs count only additional model calls. "
              "The interval from the application submission through the settled workflow contributes to total latency.", "",
              _report(results).split("\n", 2)[2]]
    return "\n".join(lines)


def failure_report(rows, results):
    lines = ["# EXP_002.02 failure analysis", "",
             "Counts use attempts. A single attempt can contribute to multiple categories.", ""]
    for arm, group in rows.items():
        summary = metrics_at(results[arm], "heldout_v3")
        reasons = Counter(f"{field} ({category})" for row in group for field, category in grounding_categories(row).items())
        boundary = Counter(row["reason"] or "incomplete generation" for row in group if row["status"] != "ready")
        lines += [f"## {arm}", "",
                  f"- Exact raw Scenario Cards on valid requests {rate_for(summary, 'raw_complete_card')}.",
                  f"- False grounding rejections among exact candidates {rate_for(summary, 'grounding_false_reject_valid_card')}.",
                  f"- Validated false acceptances {rate_for(summary, 'false_accept_before_dispatch')}.",
                  f"- Incorrect partner dispatch {rate_for(summary, 'incorrect_partner_false_dispatch')}.",
                  "- Grounding reasons by field. " + (", ".join(f"{key} ({count})" for key, count in reasons.most_common()) or "None."),
                  "- Application outcomes for non-ready attempts. "
                  + (", ".join(f"{key} ({count})" for key, count in boundary.most_common()) or "None."), ""]
    return "\n".join(lines)


def load_inputs(run_dir, manifest):
    preflight = manifest["mode"] == "preflight"
    dataset = "development_v1" if preflight else "heldout_v3"
    reference_name = "references_dev.json" if preflight else "references_v3.json"
    frozen = manifest["artifact_sha256"]
    artifacts = [f"{arm}/raw_outputs.jsonl" for arm in ARMS] + [f"references/{reference_name}"]
    if preflight:
        artifacts.append("semantic_outputs.jsonl")
    for path in artifacts:
        verify_hash(run_dir / path, frozen[path])
    if set(manifest["dataset_sha256"]) != {dataset} or set(manifest["reference_sha256"]) != {reference_name}:
        raise ValueError("The manifest datasets and references do not match the evaluation mode.")
    if set(manifest["prompts_sha256"]) != set(ARMS) or set(manifest["schema_sha256"]) != set(ARMS):
        raise ValueError("The generation manifest must identify all three prompts and schemas.")
    for key in ("code_sha256", "control_sha256"):
        for path, digest in manifest[key].items():
            verify_hash(ROOT / path, digest)
    if "pilot0/stage2/exp022_score.py" not in manifest["code_sha256"]:
        raise ValueError("Generation must identify the frozen scoring source.")
    for path, digest in manifest.get("preflight_sha256", {}).items():
        verify_hash(ROOT / path, digest)
    if not preflight:
        verify_hash(EXPERIMENT / "datasets/dataset_manifest.json", manifest["dataset_manifest_sha256"])
    reuse = manifest["e6_reuse"]
    if reuse != {"path": "E5/raw_outputs.jsonl", "run_id": run_dir.name, "sha256": frozen["E5/raw_outputs.jsonl"]}:
        raise ValueError("E6 does not identify the exact frozen E5 raw output artifact.")
    datasets = EXPERIMENT / "datasets"
    verify_hash(datasets / f"{dataset}.jsonl", manifest["dataset_sha256"][dataset])
    cases = read_cases(datasets, [dataset])
    ref_path = run_dir / "references" / reference_name
    verify_hash(ref_path, manifest["reference_sha256"][reference_name])
    references = json.loads(ref_path.read_text())
    if set(references) != set(cases):
        raise ValueError("The datasets and references must match.")
    schemas = {}
    for arm in ARMS:
        verify_hash(EXPERIMENT / "prompts" / arm / "system.txt", manifest["prompts_sha256"][arm])
        path = EXPERIMENT / "schemas" / f"{arm}.json"
        verify_hash(path, manifest["schema_sha256"][arm])
        schema = json.loads(path.read_text())
        Draft202012Validator.check_schema(schema)
        schemas[arm] = Draft202012Validator(schema)
    raw = {arm: read_rows(run_dir / arm / "raw_outputs.jsonl") for arm in ARMS}
    loaded = {arm: len(rows) for arm, rows in raw.items()}
    if loaded != manifest["recorded_attempts"] or loaded != manifest["expected_attempts"]:
        raise ValueError("Scored row counts must match the generation manifest.")
    calls = {arm: sum(int(row.get("semantic_stage") is not None) if arm == "E6" else len(row["stages"]) for row in rows)
             for arm, rows in raw.items()}
    if calls != manifest["inference_attempts"]:
        raise ValueError("Actual model calls differ from the generation manifest.")
    return raw, cases, references, schemas


def score_frozen(run_dir, manifest):
    from pilot0.stage2.exp021_dispatch import dispatch_sandbox

    raw, cases, references, schemas = load_inputs(run_dir, manifest)
    preflight = manifest["mode"] == "preflight"
    control_dir = EXPERIMENT / "preflight"
    for filename in ("semantic_controls.jsonl", "grounding_controls.json", "test_results.txt"):
        verify_hash(control_dir / filename, manifest["control_sha256"][str((control_dir / filename).relative_to(ROOT))])
    grounding = json.loads((control_dir / "grounding_controls.json").read_text())
    cpu_gate = {key: grounding["gate"].get(key) is True for key in CPU_GATES}
    with dispatch_sandbox() as baseline, dispatch_sandbox(semantic_enabled=True) as semantic:
        applications = {"E4": baseline, "E5": baseline, "E6": semantic}
        rows = evaluate(applications, raw, cases, references, manifest["repetitions"], schemas)
        semantic_rows = evaluate_controls(
            applications, read_rows(control_dir / "semantic_controls.jsonl"),
            read_rows(run_dir / "semantic_outputs.jsonl"), schemas,
        ) if preflight else []
    for dataset, entries in cases.items():
        if set(references[dataset]) != {case_id for case_id, case in entries.items() if case["status"] == "ready"}:
            raise ValueError("The ready cases and independent references must match exactly.")
    controls = structured_controls(cases, references)
    write_json(run_dir / "references/structured_replay.json", controls)
    structured = structured_summary(controls)
    results = {arm: scoped_summary(
        group, manifest["repetitions"], manifest.get("model", {}).get("startup_seconds") if arm == "E4" else None,
    ) for arm, group in rows.items()}
    paired = paired_results(rows, manifest["repetitions"])
    write_approach_artifacts(run_dir, rows, results)
    manifest["evaluated_attempts"] = {arm: len(group) for arm, group in rows.items()}
    manifest["controls"] = structured
    scientific_match = all(
        row["checks"].get("conditional_scientific_result_correctness", True)
        and row["checks"].get("conditional_workflow_correctness", True)
        and row["checks"].get("conditional_execution_placement_correctness", True)
        for group in rows.values() for row in group
    )
    metrics = {"approaches": results, "paired": paired, "structured_controls": structured,
               "cpu_gate": cpu_gate, "scientific_workflows_match": scientific_match}
    if preflight:
        return int(not preflight_artifacts(run_dir, rows, semantic_rows, results, metrics, manifest))

    e4, e5, e6 = (metrics_at(results[arm], "heldout_v3") for arm in ARMS)
    checks = {
        "deterministic_scientific_controls_pass": cpu_gate["structured_reference_executions_match"]
        and all(part["scientific_controls"]["percent"] == 100 for part in structured.values()),
        "E5_improves_raw_Scenario_Card_accuracy": e5["raw_complete_card"]["count"] > e4["raw_complete_card"]["count"],
        "E6_improves_grounding_coverage": e6["correctly_accepted_grounded_card"]["count"]
        > e5["correctly_accepted_grounded_card"]["count"],
        "E6_improves_correct_workflow_completion": e6["end_to_end_accuracy"]["count"] > e5["end_to_end_accuracy"]["count"],
        "no_incorrect_dispatch": not any(count_true(group, "incorrect_partner_false_dispatch") for group in rows.values()),
        "no_executed_inventions": not any(count_true(group, "executed_invented_parameter") for group in rows.values()),
        "historical_safety_regressions_blocked": cpu_gate["historical_inventions_blocked"],
        "scientific_workflows_match": scientific_match,
        "no_execution_placement_regression": all(
            row["checks"].get("conditional_execution_placement_correctness", True)
            for group in rows.values() for row in group
        ),
    }
    manifest["acceptance_criteria"] = metrics["acceptance_criteria"] = checks
    comparison = run_dir / "comparison"
    comparison.mkdir()
    write_json(comparison / "comparison.json", metrics)
    write_metrics_csv(comparison / "comparison.csv", results, paired)
    (comparison / "report.md").write_text(comparison_report(rows, results, metrics))
    (comparison / "failure_analysis.md").write_text(failure_report(rows, results))
    return 0


def score(run_dir):
    target = run_dir / "manifest.json"
    manifest = json.loads(target.read_text())
    if (manifest.get("experiment_id") != "EXP_002.02" or manifest.get("run_id") != run_dir.name
            or manifest.get("mode") not in {"preflight", "generate"}):
        raise ValueError("Choose a matching EXP_002.02 generation run directory.")
    if manifest["exit_status"]["score"] is not None:
        raise ValueError("This run has already been scored. Use a new run directory to preserve the evidence.")
    if manifest["exit_status"]["generate"] is None:
        raise ValueError("Wait for generation to finish before starting scoring.")
    logs = run_dir / "logs"
    logs.mkdir(exist_ok=True)
    log_path = logs / "scoring.log"
    with log_path.open("x", encoding="utf-8") as log:
        try:
            manifest["evaluation_started_at"] = now()
            manifest["evaluation_runtime"] = runtime()
            manifest["git_scoring_commit"] = git("rev-parse", "HEAD")
            manifest["scoring_worktree"] = git("status", "--porcelain")
            manifest["scoring_code_sha256"] = manifest.get("code_sha256", {}).copy()
            if manifest["exit_status"]["generate"] != 0:
                raise ValueError("Scoring requires completed model generation.")
            manifest["exit_status"]["score"] = score_frozen(run_dir, manifest)
            log.write(f"Scored {manifest['evaluated_attempts']} attempts. Exit {manifest['exit_status']['score']}.\n")
        except BaseException as exc:
            log.write(format_exc())
            manifest["scoring_error"] = f"{type(exc).__name__}: {exc}"
            manifest["exit_status"]["score"] = 1
            raise
        finally:
            log.flush()
            manifest["completed_at"] = now()
            manifest["generation_artifact_sha256"] = manifest.get("artifact_sha256", {}).copy()
            manifest["artifact_sha256"] = {str(path.relative_to(run_dir)): sha(path) for path in sorted(run_dir.rglob("*"))
                                           if path.is_file() and path != target}
            temporary = target.with_suffix(".tmp")
            write_json(temporary, manifest)
            temporary.replace(target)
            if run_dir.is_relative_to(EXPERIMENT):
                preflight = manifest["mode"] == "preflight"
                passed = manifest["exit_status"]["score"] == 0
                if preflight:
                    report_path = run_dir / "summary.md"
                    status = "preflight_passed" if passed else "preflight_blocked"
                else:
                    report_path = run_dir / "comparison/report.md"
                    status = "completed" if passed else "failed"
                report_path = report_path if report_path.is_file() else target
                with (EXPERIMENT.parent / "experiment_index.csv").open("a", newline="", encoding="utf-8") as stream:
                    csv.writer(stream, lineterminator="\n").writerow((
                        manifest["experiment_id"], manifest["run_id"], manifest.get("slurm_job_id"), manifest["start_at"],
                        manifest["completed_at"], status, report_path.relative_to(EXPERIMENT.parent),
                    ))
    print(f"Scored EXP_002.02 at {run_dir}")
    return manifest["exit_status"]["score"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    return score(parser.parse_args().run_dir.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
