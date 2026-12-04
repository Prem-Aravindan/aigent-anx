"""Generate paired EXP_002.02 records on the frozen offline Qwen engine."""

import argparse
import json
import os
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

from pilot0.stage2.exp021_generate import (
    ROOT as BASELINE,
    constrained_sampling,
    environment,
    start_model,
)
from pilot0.stage2.exp02_generate import git, model_stage, now, read_rows, sha, write_json
from pilot0.stage2.interpretation import Ready, add_model_arguments, parse_proposal
from pilot0.stage2.scenarios import CAPABILITIES

ROOT = Path("results/EXP_002.02_semantic_scenario_compilation")
EXPERIMENT = "EXP_002.02"
APPROACHES = ("E4", "E5", "E6")
REPETITIONS = 3
DATASET = "heldout_v3"
DEVELOPMENT = "development_v1"
BASELINE_RUN = BASELINE / "runs/20261204_092336_2709338"
BASELINE_PROMPT_SHA256 = "51860b1ae5fedaa1691d7b567d1cdd568f05f73ced0005492485fc4f00afcbac"
BASELINE_SCHEMA_SHA256 = "f0a4a27b89590b4863daf3bec18ea4fc80d0844d520682ef53b2f52bdd48478d"
CONTROL_PATH = ROOT / "preflight/semantic_controls.jsonl"
CONTROL_EVIDENCE = (CONTROL_PATH, ROOT / "preflight/grounding_controls.json", ROOT / "preflight/test_results.txt")
PREFLIGHT_EVIDENCE = (
    "E4/raw_outputs.jsonl", "E5/raw_outputs.jsonl", "E6/raw_outputs.jsonl",
    "semantic_outputs.jsonl", "semantic_verification.jsonl", "interpretation_smoke.jsonl",
)
REQUIRED_PREFLIGHT_GATES = {
    "structured_reference_executions_match", "historical_inventions_blocked", "deterministic_tests_pass",
    "semantic_controls_completed", "semantic_correct_control_acceptance_improves",
    "semantic_controls_no_incorrect_dispatch", "development_structured_generation_operational",
    "development_no_incorrect_dispatch",
}


def prompt_path(approach):
    return ROOT / "prompts" / approach / "system.txt"


def schema_path(approach):
    return ROOT / "schemas" / f"{approach}.json"


def required_parameters(capability):
    schema = capability.input_schema.model_json_schema()
    return {field: {key: value for key, value in schema["properties"][field].items() if key != "title"}
            for field in schema["required"]}


def registry_prompt():
    lines = ["Registered capabilities"]
    for scenario_id, capability in CAPABILITIES.items():
        fields = json.dumps(required_parameters(capability), separators=(",", ":"), ensure_ascii=False)
        lines.append(f"- {scenario_id}. {capability.description} Required parameters {fields}")
    return "\n".join(lines) + "\n"


def verify_frozen_assets():
    from pilot0.stage2.exp022_semantic import SELECTION

    for path in (prompt_path("E4"), BASELINE / "prompts/E4/system.txt"):
        if sha(path) != BASELINE_PROMPT_SHA256:
            raise ValueError(f"{path} differs from the original E4 prompt.")
    for path in (schema_path("E4"), schema_path("E5"), BASELINE / "schemas/E4.json"):
        if sha(path) != BASELINE_SCHEMA_SHA256:
            raise ValueError(f"{path} differs from the original E4 generation schema.")
    if not prompt_path("E5").read_text().endswith("\n\n" + registry_prompt()):
        raise ValueError("The frozen E5 prompt does not describe the current capability registry.")
    if json.loads(schema_path("E6").read_text()) != SELECTION.json_schema():
        raise ValueError("The frozen E6 schema does not match the typed semantic selection contract.")


def semantic_request(prompt, card):
    capability = CAPABILITIES[card["scenario_id"]]
    return json.dumps({
        "original_request": prompt,
        "candidate_card": card,
        "capability": capability.description,
        "required_parameters": required_parameters(capability),
    }, ensure_ascii=False, allow_nan=False)


def reusable_card(stage):
    if stage.get("finish_reason") != "stop" or not isinstance(stage.get("text"), str):
        return None
    try:
        proposal = parse_proposal(stage["text"])
    except ValueError:
        return None
    return proposal.card.model_dump(mode="json") if isinstance(proposal, Ready) else None


def frozen_generation_inputs():
    code = sorted({
        *Path("pilot0").glob("*.py"), *Path("pilot0/stage2").glob("*.py"),
        *Path("tests").glob("test_*.py"), Path("requirements.txt"), Path("scripts/exp022.sbatch"),
    })
    return {
        "code_sha256": {str(path): sha(path) for path in code},
        "prompts_sha256": {approach: sha(prompt_path(approach)) for approach in APPROACHES},
        "schema_sha256": {approach: sha(schema_path(approach)) for approach in APPROACHES},
        "control_sha256": {str(path): sha(path) for path in CONTROL_EVIDENCE},
    }


def verify_preflight(preflight_dir, frozen):
    path = preflight_dir / "manifest.json"
    previous = json.loads(path.read_text())
    gate = previous.get("gate")
    if (previous.get("experiment_id") != EXPERIMENT or previous.get("mode") != "preflight"
            or previous.get("run_id") != preflight_dir.name
            or previous.get("exit_status") != {"generate": 0, "score": 0}
            or not isinstance(gate, dict) or not REQUIRED_PREFLIGHT_GATES <= gate.keys()
            or not all(passed is True for passed in gate.values())):
        raise ValueError("A scored, passing GPU preflight is required before opening heldout_v3.")
    dataset = ROOT / "datasets" / f"{DEVELOPMENT}.jsonl"
    references = ROOT / "datasets/references_dev.json"
    expected = {
        **frozen,
        "dataset_sha256": {DEVELOPMENT: sha(dataset)},
        "reference_sha256": {references.name: sha(references)},
    }
    for key, hashes in expected.items():
        if previous.get(key) != hashes:
            raise ValueError(f"The passing preflight used different frozen inputs: {key}.")
    for artifact in PREFLIGHT_EVIDENCE:
        if previous.get("artifact_sha256", {}).get(artifact) != sha(preflight_dir / artifact):
            raise ValueError(f"The preflight evidence hash differs for {artifact}.")
    return previous, {str(path): sha(path)}


def verify_tracked(frozen, paths):
    tracked = set(git("ls-files").splitlines())
    required = {
        *frozen["code_sha256"], *frozen["control_sha256"], *map(str, paths),
        *(str(path) for approach in APPROACHES for path in (prompt_path(approach), schema_path(approach))),
    }
    if missing := required - tracked:
        raise ValueError("Commit the frozen experimental inputs before final inference: " + ", ".join(sorted(missing)))
    changed = git("diff", "--name-only", "HEAD", "--", *sorted(required))
    if changed:
        raise ValueError("Commit changes to frozen code and inputs before final inference: " + changed.replace("\n", ", "))


def append_row(stream, row):
    stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    stream.flush()


def save_manifest(path, manifest):
    temporary = path.with_suffix(".tmp")
    write_json(temporary, manifest)
    temporary.replace(path)


def run_generation(run_dir, mode, settings, preflight_dir=None):
    run_dir.mkdir(parents=True, exist_ok=True)
    target = run_dir / "manifest.json"
    preflight = mode == "preflight"
    dataset = DEVELOPMENT if preflight else DATASET
    repetitions = 1 if preflight else REPETITIONS
    dataset_path = ROOT / "datasets" / f"{dataset}.jsonl"
    reference_path = ROOT / "datasets" / ("references_dev.json" if preflight else "references_v3.json")
    dataset_manifest = ROOT / "datasets/dataset_manifest.json"
    manifest = {
        "experiment_id": EXPERIMENT, "mode": mode, "run_id": run_dir.name,
        "branch": git("branch", "--show-current"), "git_generation_commit": git("rev-parse", "HEAD"),
        "generation_worktree": git("status", "--porcelain"),
        "start_at": now(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm": {name: os.environ[name] for name in (
            "SLURM_JOB_ID", "SLURM_JOB_NAME", "SLURM_JOB_ACCOUNT", "SLURM_JOB_PARTITION",
            "SLURM_JOB_NODELIST", "SLURM_CPUS_PER_TASK", "SLURM_JOB_GPUS",
        ) if name in os.environ},
        "repetitions": repetitions, "recorded_attempts": dict.fromkeys(APPROACHES, 0),
        "inference_attempts": dict.fromkeys(APPROACHES, 0),
        "exit_status": {"generate": None, "score": None},
        "e6_reuse": {"path": "E5/raw_outputs.jsonl", "run_id": run_dir.name},
        "warnings": ["E4 and E5 run in alternating order on a shared engine. Prefix caching can affect latency.",
                     "E6 uses the identical E5 interpretation and runs only an additional selection stage."],
    }
    with target.open("x") as stream:
        json.dump(manifest, stream, indent=2)
    try:
        verify_frozen_assets()
        frozen = frozen_generation_inputs()
        manifest.update(frozen)
        if not preflight:
            if preflight_dir is None:
                raise ValueError("Full generation requires a passing --preflight-run.")
            verify_tracked(frozen, (dataset_path, reference_path, dataset_manifest,
                                    ROOT / f"datasets/{DEVELOPMENT}.jsonl", ROOT / "datasets/references_dev.json"))
            passed, manifest["preflight_sha256"] = verify_preflight(preflight_dir, frozen)
        config = environment()
        manifest.update(config)
        baseline = json.loads((BASELINE_RUN / "manifest.json").read_text())
        if config["packages"]["xgrammar"] != baseline["packages"]["xgrammar"]:
            raise ValueError("The XGrammar version differs from the historical E4 run.")
        if not preflight and config["packages"] != passed["packages"]:
            raise ValueError("Runtime packages differ from the passing preflight.")
        cases = read_rows(dataset_path)
        ids = {case["case_id"] for case in cases}
        if not cases or len(ids) != len(cases) or (not preflight and len(cases) != 60):
            raise ValueError(f"Unexpected case count or duplicate case IDs in {dataset_path}.")
        manifest["dataset_sha256"] = {dataset: sha(dataset_path)}
        manifest["reference_sha256"] = {reference_path.name: sha(reference_path)}
        if not preflight:
            published = json.loads(dataset_manifest.read_text())["datasets"][dataset]
            if (published["sha256"] != manifest["dataset_sha256"][dataset]
                    or published["references"]["sha256"] != manifest["reference_sha256"][reference_path.name]
                    or published["case_count"] != len(cases)):
                raise ValueError("Held-out cases or references differ from the frozen dataset manifest.")
            manifest["dataset_manifest_sha256"] = sha(dataset_manifest)
        manifest["expected_attempts"] = dict.fromkeys(APPROACHES, len(cases) * repetitions)
        logs = run_dir / "logs"
        logs.mkdir(exist_ok=True)
        write_json(logs / "environment.txt", config)
        refs = run_dir / "references"
        refs.mkdir()
        (refs / reference_path.name).write_bytes(reference_path.read_bytes())
        _, constrained, _ = start_model(settings)
        manifest["model"] = constrained.provenance
        if not preflight:
            transient = {"checkpoint", "slurm_job_id", "startup_seconds", "total_setup_seconds"}
            current = {key: value for key, value in constrained.provenance.items() if key not in transient}
            previous = {key: value for key, value in passed["model"].items() if key not in transient}
            if current != previous:
                raise ValueError("The local Qwen checkpoint or inference configuration differs from the passing preflight.")
        selection = SimpleNamespace(
            engine=constrained.engine, template=constrained.template, provenance=constrained.provenance,
            sampling=constrained_sampling(constrained.provenance["decoding"],
                                          json.loads(schema_path("E6").read_text())),
        )
        manifest["constrained_decoding"] = {
            "api": "SamplingParams.structured_outputs", "backend_config": "auto",
            "xgrammar_prevalidated": True,
        }
        prompts = {method: prompt_path(method).read_text() for method in APPROACHES}
        with ExitStack() as stack:
            outputs = {}
            for method in APPROACHES:
                folder = run_dir / method
                folder.mkdir()
                outputs[method] = stack.enter_context((folder / "raw_outputs.jsonl").open("x"))
            for repetition in range(1, repetitions + 1):
                for index, case in enumerate(cases, start=1):
                    prompt = case["prompt"]
                    context = {"dataset": dataset, "case_id": case["case_id"],
                               "repetition": repetition, "retries": 0}
                    order = ("E4", "E5") if (index + repetition) % 2 == 0 else ("E5", "E4")
                    for method in order:
                        stage = model_stage(constrained, "single", prompts[method], prompt)
                        row = {**context, "stages": [stage]}
                        append_row(outputs[method], row)
                        manifest["recorded_attempts"][method] += 1
                        manifest["inference_attempts"][method] += 1
                        if method == "E5":
                            e5 = row
                    card = reusable_card(e5["stages"][0])
                    semantic = (model_stage(selection, "semantic_source_selection", prompts["E6"],
                                            semantic_request(prompt, card)) if card is not None else None)
                    append_row(outputs["E6"], {**e5, "semantic_stage": semantic})
                    manifest["recorded_attempts"]["E6"] += 1
                    manifest["inference_attempts"]["E6"] += int(semantic is not None)
                print(f"Finished repetition {repetition} for {len(cases)} paired {dataset} cases", flush=True)
                save_manifest(target, manifest)
        manifest["e6_reuse"]["sha256"] = sha(run_dir / manifest["e6_reuse"]["path"])
        if preflight:
            controls = read_rows(CONTROL_PATH)
            if not controls or len({control["control_id"] for control in controls}) != len(controls):
                raise ValueError("Semantic preflight controls are empty or repeat a control ID.")
            manifest["semantic_control_inference_attempts"] = 0
            with (run_dir / "semantic_outputs.jsonl").open("x") as stream:
                for control in controls:
                    card = reusable_card({"finish_reason": "stop", "text": control["raw"]})
                    if card is None:
                        raise ValueError(f"Preflight control {control['control_id']} lacks a typed candidate card.")
                    output = model_stage(selection, "semantic_source_selection", prompts["E6"],
                                         semantic_request(control["prompt"], card))
                    append_row(stream, {"control_id": control["control_id"], "semantic_stage": output})
                    manifest["semantic_control_inference_attempts"] += 1
            print(f"Generated semantic source selection for {len(controls)} controls", flush=True)
        manifest["exit_status"]["generate"] = 0
    except BaseException as exc:
        manifest["exit_status"]["generate"] = 1
        manifest["generation_error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        manifest["inference_completed_at"] = now()
        artifacts = (
            *(run_dir / method / "raw_outputs.jsonl" for method in APPROACHES),
            run_dir / "semantic_outputs.jsonl", run_dir / "references" / reference_path.name,
            run_dir / "logs/environment.txt",
        )
        manifest["artifact_sha256"] = {str(path.relative_to(run_dir)): sha(path) for path in artifacts if path.is_file()}
        save_manifest(target, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("preflight", "generate"):
        command = commands.add_parser(mode)
        command.add_argument("--run-dir", type=Path, required=True)
        if mode == "generate":
            command.add_argument("--preflight-run", type=Path, required=True)
        add_model_arguments(command)
    args = vars(parser.parse_args())
    run_dir = args.pop("run_dir")
    mode = args.pop("mode")
    preflight_dir = args.pop("preflight_run", None)
    run_generation(run_dir, mode, args, preflight_dir)


if __name__ == "__main__":
    main()
