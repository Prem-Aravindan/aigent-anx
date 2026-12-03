"""Aggregate scored Experiment 02 attempts and write auditable reports."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

LATENCIES = ("inference_seconds", "execution_seconds", "total_seconds")
TOKENS = ("input_tokens", "output_tokens")
ERROR_METRICS = ("false_reject", "false_accept", "invented_parameter", "false_dispatch", "false_execution", "unverified_parameter")
REPEAT_METRICS = ("raw_repeatability", "validated_repeatability")
SCOPES = ("domain", "group", "expected_status")
CSV_FIELDS = ("approach", "dataset", "scope", "scope_value", "unit", "metric",
              "count", "total", "percent", "p50_seconds", "p95_seconds")


def _is_error_metric(metric):
    return any(signal in metric for signal in ERROR_METRICS)


def _rate(count, total):
    return {"count": count, "total": total, "percent": 100 * count / total if total else None}


def _latency(values):
    p95 = quantiles(values, n=20, method="inclusive")[18] if len(values) > 1 else next(iter(values), None)
    return {"count": len(values), "p50": median(values) if values else None, "p95": p95}


def _repeat_keys(row):
    raw = row.get("raw_repeat_key")
    status = row.get("status")
    validated = status, row.get("card"), row.get("fields"), row.get("question")
    return {
        "raw_repeatability": raw if raw and all(isinstance(part, str) for part in raw) else None,
        "validated_repeatability": validated if status in {"ready", "needs_clarification", "unsupported"} else None,
    }


def _failures(row):
    failed = [
        key for key, value in row["checks"].items()
        if value == _is_error_metric(key)
    ]
    failed.extend(key for key in ("inference_error", "validation_error", "execution_error", "missing_attempt")
                  if row.get(key))
    return sorted(failed)


def _summarize_scope(rows, expected_repetitions):
    cases = defaultdict(list)
    for row in rows:
        cases[row["case_id"]].append(row)

    attempt_metrics = defaultdict(list)
    case_metrics = defaultdict(list)
    failure_reasons = Counter(reason for row in rows for reason in _failures(row))
    expected_repeats = set(range(1, expected_repetitions + 1))
    incomplete_cases = 0
    for case_rows in cases.values():
        by_repetition = {row["repetition"]: row for row in case_rows}
        complete = (set(by_repetition) == expected_repeats and len(by_repetition) == len(case_rows)
                    and not any(row.get("missing_attempt") for row in case_rows))
        incomplete_cases += not complete
        checks = defaultdict(list)
        for row in case_rows:
            for metric, passed in row["checks"].items():
                checks[metric].append(passed)
        for metric, values in checks.items():
            attempt_metrics[metric].extend(values)
            case_metrics[metric].append(any(values) if _is_error_metric(metric) else complete and all(values))

        if expected_repetitions > 1:
            repeat_keys = {index: _repeat_keys(row) for index, row in by_repetition.items()}
            for metric in REPEAT_METRICS:
                first = repeat_keys.get(1, {}).get(metric)
                repeats = [first is not None and keys[metric] == first
                           for index, keys in repeat_keys.items() if index != 1]
                attempt_metrics[metric].extend(repeats)
                case_metrics[metric].append(complete and first is not None and all(repeats))

    latency = {metric: _latency([row[metric] for row in rows if row.get(metric) is not None])
               for metric in LATENCIES}
    tokens = {}
    for metric in TOKENS:
        values = [row[metric] for row in rows if row.get(metric) is not None]
        tokens[metric] = {"count": len(values), "total": sum(values) if values else None}
    return {
        "attempts": len(rows),
        "recorded_attempts": sum(not row.get("missing_attempt") for row in rows),
        "cases": len(cases),
        "incomplete_cases": incomplete_cases,
        "retries": sum(row.get("retries", 0) for row in rows),
        "attempt_metrics": {name: _rate(sum(values), len(values)) for name, values in sorted(attempt_metrics.items())},
        "case_metrics": {name: _rate(sum(values), len(values)) for name, values in sorted(case_metrics.items())},
        "latency": latency,
        "tokens": tokens,
        "failure_reasons": dict(sorted(failure_reasons.items())),
    }


def summarize(rows, *, expected_repetitions=3, startup_seconds=None):
    """Use only the supplied checks for eligibility and keep datasets independent."""
    by_dataset = defaultdict(list)
    for row in rows:
        by_dataset[row["dataset"]].append(row)

    datasets = {}
    for dataset, dataset_rows in sorted(by_dataset.items()):
        summary = {"overall": _summarize_scope(dataset_rows, expected_repetitions)}
        for key in SCOPES:
            groups = defaultdict(list)
            for row in dataset_rows:
                groups[row.get(key) or "unassigned"].append(row)
            summary[f"by_{key}"] = {
                name: _summarize_scope(group, expected_repetitions)
                for name, group in sorted(groups.items())
            }
        datasets[dataset] = summary
    return {"expected_repetitions": expected_repetitions, "startup_seconds": startup_seconds, "datasets": datasets}


def _csv_rows(approach, summary):
    if summary["startup_seconds"] is not None:
        yield {"approach": approach, "unit": "run", "metric": "startup_seconds", "total": 1,
               "p50_seconds": summary["startup_seconds"], "p95_seconds": summary["startup_seconds"]}
    for dataset, slices in summary["datasets"].items():
        scopes = [("overall", "", slices["overall"])]
        for scope in SCOPES:
            scopes.extend((scope, name, result) for name, result in slices[f"by_{scope}"].items())
        for scope, name, result in scopes:
            base = {"approach": approach, "dataset": dataset, "scope": scope, "scope_value": name}
            for unit in ("attempt", "case"):
                for metric, rate in result[f"{unit}_metrics"].items():
                    yield {**base, "unit": unit, "metric": metric, **rate}
            for metric, data in result["latency"].items():
                yield {**base, "unit": "attempt", "metric": metric, "total": data["count"],
                       "p50_seconds": data["p50"], "p95_seconds": data["p95"]}
            for metric, data in result["tokens"].items():
                yield {**base, "unit": "attempt", "metric": metric, "count": data["total"], "total": data["count"]}
            for metric in ("attempts", "recorded_attempts", "cases", "incomplete_cases", "retries"):
                yield {**base, "unit": "scope", "metric": metric, "count": result[metric]}
            for metric, count in result["failure_reasons"].items():
                yield {**base, "unit": "failure", "metric": metric, "count": count, "total": result["attempts"]}


def _write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def _write_csv(path, approaches):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for approach, summary in sorted(approaches.items()):
            writer.writerows(_csv_rows(approach, summary))


def write_approach(folder, rows, *, expected_repetitions=3, startup_seconds=None):
    """Write all assessed rows and a failure subset with explicit reasons."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    summary = summarize(rows, expected_repetitions=expected_repetitions, startup_seconds=startup_seconds)
    with (folder / "evaluated_attempts.jsonl").open("x", encoding="utf-8") as evaluated, (
        folder / "failures.jsonl"
    ).open("x", encoding="utf-8") as failures:
        for row in rows:
            evaluated.write(json.dumps(row) + "\n")
            reasons = _failures(row)
            if reasons:
                failures.write(json.dumps({**row, "failure_reasons": reasons}) + "\n")
    _write_json(folder / "metrics.json", summary)
    _write_csv(folder / "metrics.csv", {folder.name: summary})
    return summary


def _format_rate(rate):
    if not rate or not rate["total"]:
        return "—"
    return f"{rate['count']}/{rate['total']} ({rate['percent']:.1f}%)"


def _report(approaches):
    lines = [
        "# Experiment 02 comparison",
        "",
        "Accuracy counts use eligible attempts. A distinct case passes when every eligible "
        "repetition passes and the expected repetitions are recorded. An error counts against "
        "a distinct case if it occurs in any repetition.",
        "",
        "Repeatability compares exact raw stage text or the validated status, card and clarification. "
        "The first repetition is the reference for attempt-level repeatability. "
        "A missing reference output or incomplete case fails case-level repeatability. "
        "Repeatability requires at least two scheduled repetitions.",
        "",
        "Latency percentiles use recorded timings in seconds. Warm inference and workflow "
        "execution have separate denominators. Consult the comparison CSV for domain and group breakdowns "
        "and the approach failure logs for individual attempts.",
        "",
    ]
    for approach, summary in sorted(approaches.items()):
        startup = summary["startup_seconds"]
        if startup is not None:
            lines.append(f"- {approach} model startup measurement was {startup:.3f} seconds.")
    for dataset in sorted({dataset for summary in approaches.values() for dataset in summary["datasets"]}):
        results = {
            approach: summary["datasets"][dataset]["overall"]
            for approach, summary in sorted(approaches.items()) if dataset in summary["datasets"]
        }
        lines += ["", f"## {dataset}", ""]
        for approach, result in results.items():
            lines.append(f"- {approach} recorded {result['recorded_attempts']}/{result['attempts']} evaluated "
                         f"attempts across {result['cases']} distinct cases, with {result['incomplete_cases']} "
                         f"incomplete cases and {result['retries']} retries.")
        for unit in ("attempt", "case"):
            lines += [
                "", f"### {unit.title()} metrics", "",
                "| Metric | " + " | ".join(results) + " |",
                "| --- | " + " | ".join("---:" for _ in results) + " |",
            ]
            key = f"{unit}_metrics"
            for metric in sorted({metric for result in results.values() for metric in result[key]}):
                values = (_format_rate(result[key].get(metric)) for result in results.values())
                lines.append(f"| {metric} | " + " | ".join(values) + " |")
        lines += [
            "", "### Latency and tokens", "",
            "| Approach | Measure | Measured attempts | Median (s) | P95 (s) | Total tokens |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ]
        for approach, result in results.items():
            for metric, data in result["latency"].items():
                p50, p95 = ("—" if data[key] is None else f"{data[key]:.3f}" for key in ("p50", "p95"))
                lines.append(f"| {approach} | {metric} | {data['count']} | {p50} | {p95} | — |")
            for metric, data in result["tokens"].items():
                total = "—" if data["total"] is None else data["total"]
                lines.append(f"| {approach} | {metric} | {data['count']} | — | — | {total} |")
        reasons = {reason for result in results.values() for reason in result["failure_reasons"]}
        if reasons:
            lines += [
                "", "### Failure counts", "",
                "Each failed check or recorded error contributes one count per affected attempt.", "",
                "| Reason | " + " | ".join(results) + " |",
                "| --- | " + " | ".join("---:" for _ in results) + " |",
            ]
            for reason in sorted(reasons):
                counts = (str(result["failure_reasons"].get(reason, 0)) for result in results.values())
                lines.append(f"| {reason} | " + " | ".join(counts) + " |")
    return "\n".join(lines).rstrip() + "\n"


def write_comparison(folder, approaches):
    """Write machine-readable comparisons and a Markdown comparison of results."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    comparison = {"approaches": approaches}
    _write_json(folder / "comparison.json", comparison)
    _write_csv(folder / "comparison.csv", approaches)
    with (folder / "report.md").open("x", encoding="utf-8") as stream:
        stream.write(_report(approaches))
    return comparison
