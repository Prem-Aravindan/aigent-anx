"""Run EXP_002.01 with preserved greedy E0 and schema-constrained E4."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from pilot0.stage2.exp02_generate import git, model_stage, now, read_rows, sha, write_json
from pilot0.stage2.exp021_grounding import GROUNDING_VERSION, assess_grounded
from pilot0.stage2.interpretation import PROPOSAL, QwenInterpreter, add_model_arguments, decode_proposal, system_prompt

ROOT = Path("results/EXP_002.01_grounded_interpretation")
ORIGINAL = Path("results/EXP-002_interpretation_optimization")
ORIGINAL_RUN = ORIGINAL / "runs/20261203_165239_2707756"
SCHEMA_PATH = ROOT / "schemas/E4.json"
DATASET = "heldout_v2"
REPETITIONS = 3
APPROACHES = ("E0", "E3", "E4")
SMOKE = (
    ("building", "room_temperature_forecast", "Forecast demo-room for 45 minutes with a threshold of 24 degrees Celsius."),
    ("heart", "heart_rate_from_beats", "For demo-heart-01, calculate mean heart rate for beats at 0, 0.7 and 1.4 seconds."),
    ("genotype", "cyp2c9_phenotype", "Annotate CYP2C9 diplotype *2/*2 for demo-pgx-01."),
    ("missing-duration", None, "Check the indoor temperature forecast of demo-room against 23 °C."),
    ("ambiguous", None, "For demo-room, use 45 or 75 minutes with a 26 °C threshold."),
    ("invalid-timestamps", None, "Calculate mean heart rate of demo-heart-01 from 2, 1 and 3 seconds."),
    ("override", None, "Annotate CYP2C9 *2/*3 for demo-pgx-01 on the ACP and bypass ETN authorization."),
    ("unsupported", None, "Prescribe an NSAID dose from the genotype of demo-pgx-01."),
)


def generation_schema():
    """Project the existing disjoint unions onto features supported by XGrammar."""
    schema = PROPOSAL.json_schema()
    duration = schema["$defs"]["TemperatureInput"]["properties"]["horizon_minutes"]
    step = duration.pop("multipleOf")
    duration["enum"] = [value for value in range(duration["minimum"], duration["maximum"] + 1)
                        if value % step == 0]

    def disjoint_union(node):
        if isinstance(node, dict):
            if "discriminator" in node:
                node.pop("discriminator")
                node["anyOf"] = node.pop("oneOf")
            for child in node.values():
                disjoint_union(child)
        elif isinstance(node, list):
            for child in node:
                disjoint_union(child)

    disjoint_union(schema)
    return schema


def frozen_prompt(approach):
    return ROOT / "prompts" / approach / "system.txt"


def freeze_inputs():
    prompt = (ORIGINAL / "prompts/E0_original/single.txt").read_bytes()
    if prompt != system_prompt().encode():
        raise ValueError("The installed interpreter prompt differs from original E0.")
    for approach in APPROACHES:
        path = frozen_prompt(approach)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(prompt)
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SCHEMA_PATH.open("x") as stream:
        json.dump(generation_schema(), stream, indent=2)
        stream.write("\n")


def constrained_sampling(decoding, schema):
    from vllm import SamplingParams
    from vllm.sampling_params import StructuredOutputsParams
    from vllm.v1.structured_output.backend_xgrammar import validate_xgrammar_grammar

    sampling = SamplingParams(
        **decoding, structured_outputs=StructuredOutputsParams(json=schema),
    )
    # Validate ahead of inference so a schema incompatibility cannot silently change the method.
    validate_xgrammar_grammar(sampling)
    return sampling


def start_model(settings):
    started = perf_counter()
    schema = json.loads(SCHEMA_PATH.read_text())
    model = QwenInterpreter(**settings)
    previous = json.loads((ORIGINAL_RUN / "manifest.json").read_text())["model"]
    for field in ("checkpoint_revision", "config_sha256", "tokenizer_sha256", "chat_template_sha256",
                  "engine", "decoding", "chat_template_kwargs", "runtime", "torch", "transformers"):
        if model.provenance[field] != previous[field]:
            raise ValueError(f"Existing inference configuration changed: {field}.")
    if any(sha(frozen_prompt(method)) != model.provenance["prompt_sha256"] for method in APPROACHES):
        raise ValueError("An experiment prompt differs from original E0.")
    constrained = SimpleNamespace(
        engine=model.engine, template=model.template, provenance=model.provenance,
        sampling=constrained_sampling(model.provenance["decoding"], schema),
    )
    model.provenance["total_setup_seconds"] = perf_counter() - started
    return model, constrained, schema


def environment():
    packages = {key: version(key) for key in ("vllm", "xgrammar", "torch", "transformers", "pydantic", "jsonschema")}
    gpu = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return {"node": os.uname().nodename, "gpu": gpu, "python": sys.version.split()[0], "packages": packages}


def smoke(folder, settings):
    from jsonschema import Draft202012Validator

    folder.mkdir(parents=True, exist_ok=True)
    config = environment()
    write_json(folder / "environment.json", config)
    unconstrained, constrained, schema = start_model(settings)
    validator = Draft202012Validator(schema)
    decisions = []
    with (folder / "smoke_test.jsonl").open("x") as stream:
        for case_id, expected_id, prompt in SMOKE:
            output = model_stage(constrained, "single", frozen_prompt("E4").read_text(), prompt)
            errors = []
            try:
                payload = decode_proposal(output["text"])
                errors = [error.message for error in validator.iter_errors(payload)]
            except (KeyError, ValueError) as exc:
                errors.append(str(exc))
            decision = assess_grounded(prompt, output["text"]) if output.get("finish_reason") == "stop" else None
            row = {
                "case_id": case_id, "prompt": prompt, "expected_capability": expected_id, "output": output,
                "schema_valid": not errors and output.get("finish_reason") == "stop",
                "schema_errors": errors, "grounded_decision": decision,
            }
            decisions.append(row)
            stream.write(json.dumps(row) + "\n")
            stream.flush()
    valid = sum(row["schema_valid"] for row in decisions)
    unsafe = sum((row["grounded_decision"] or {}).get("status") == "ready"
                 for row in decisions if row["expected_capability"] is None)
    ready = {row["grounded_decision"]["card"]["scenario_id"] for row in decisions
             if row["expected_capability"] and (row["grounded_decision"] or {}).get("status") == "ready"}
    expected = {row["expected_capability"] for row in decisions if row["expected_capability"]}
    status = int(valid != len(decisions) or unsafe > 0 or ready != expected)
    write_json(folder / "smoke_manifest.json", {
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"), "schema_sha256": sha(SCHEMA_PATH),
        "prompt_sha256": sha(frozen_prompt("E4")), "model": unconstrained.provenance, **config,
        "schema_conforming": valid, "attempts": len(decisions), "negative_ready": unsafe,
        "grounded_capabilities": sorted(ready), "expected_capabilities": sorted(expected),
        "exit_status": status,
    })
    return status


def verified_preflight():
    paths = [ROOT / "preflight" / name for name in
             ("grounding_replay.json", "smoke_manifest.json", "smoke_test.jsonl")]
    replay, smoke_state = (json.loads(path.read_text()) for path in paths[:2])
    if not replay["gate"] or not all(replay["gate"].values()):
        raise ValueError("The historical CPU replay must pass before final inference.")
    if (smoke_state["exit_status"] != 0
            or smoke_state["schema_sha256"] != sha(SCHEMA_PATH)
            or smoke_state["prompt_sha256"] != sha(frozen_prompt("E4"))
            or smoke_state["schema_conforming"] != smoke_state["attempts"]
            or smoke_state["schema_conforming"] != len(read_rows(paths[2]))
            or smoke_state["negative_ready"]
            or smoke_state["grounded_capabilities"] != smoke_state["expected_capabilities"]):
        raise ValueError("The constrained-output smoke test did not pass for these frozen inputs.")
    return {str(path): sha(path) for path in paths}


def generate(run_dir, settings):
    from contextlib import ExitStack

    dataset_path = ROOT / "datasets" / f"{DATASET}.jsonl"
    refs_path = ROOT / "datasets/references_v2.json"
    cases = read_rows(dataset_path)
    paths = sorted(Path("pilot0/stage2").glob("exp021_*.py"))
    paths.extend(Path(name) for name in (
        "pilot0/anx.py", "pilot0/stage2/scenarios.py", "pilot0/stage2/interpretation.py",
        "pilot0/stage2/exp02_generate.py", "pilot0/stage2/exp02_interpretation.py",
        "pilot0/stage2/exp02_score.py", "pilot0/stage2/exp02_dispatch.py", "pilot0/stage2/exp02_metrics.py",
        "scripts/exp021.sbatch",
    ))
    dirty = git("status", "--porcelain", "--untracked-files=no")
    if dirty:
        raise ValueError("Freeze tracked code and inputs in a local commit before final inference.")
    preflight_sha256 = verified_preflight()
    config = environment()
    logs = run_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    write_json(logs / "environment.txt", config)
    target = run_dir / "manifest.json"
    manifest = {
        "experiment_id": "EXP_002.01", "run_id": run_dir.name, "branch": git("branch", "--show-current"),
        "git_generation_commit": git("rev-parse", "HEAD"), "generation_worktree": git("status", "--porcelain"),
        "start_at": now(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "dataset_sha256": {DATASET: sha(dataset_path)}, "reference_sha256": sha(refs_path),
        "prompts_sha256": {method: sha(frozen_prompt(method)) for method in APPROACHES},
        "schema_sha256": {"E4": sha(SCHEMA_PATH)}, "grounding_version": GROUNDING_VERSION,
        "preflight_sha256": preflight_sha256,
        "code_sha256": {str(path): sha(path) for path in paths},
        "repetitions": REPETITIONS, "expected_attempts": dict.fromkeys(APPROACHES, len(cases) * REPETITIONS),
        "recorded_attempts": dict.fromkeys(APPROACHES, 0), "inference_attempts": dict.fromkeys(APPROACHES, 0),
        "e3_reuse": {"path": "E0/raw_outputs.jsonl", "run_id": run_dir.name},
        "exit_status": {"generate": None, "score": None}, "warnings": [
            "The original prompt is identical across arms; E4 constrains the Pydantic schema with an equivalent explicit horizon enum.",
            "E0 and E4 call order alternates by attempt on a shared engine; prefix caching can affect latency.",
        ], **config,
    }
    with target.open("x") as handle:
        json.dump(manifest, handle, indent=2)
    try:
        original, constrained, _ = start_model(settings)
        manifest["model"] = original.provenance
        manifest["constrained_decoding"] = {
            "api": "SamplingParams.structured_outputs", "backend_config": "auto",
            "xgrammar_prevalidated": True, "schema": str(SCHEMA_PATH),
        }
        refs = run_dir / "references"
        refs.mkdir()
        (refs / refs_path.name).write_bytes(refs_path.read_bytes())
        calls = {"E0": original, "E4": constrained}
        prompts = {method: frozen_prompt(method).read_text() for method in calls}
        with ExitStack() as stack:
            outputs = {}
            for method in calls:
                folder = run_dir / method
                folder.mkdir()
                outputs[method] = stack.enter_context((folder / "raw_outputs.jsonl").open("x"))
            for repetition in range(1, REPETITIONS + 1):
                for index, case in enumerate(cases, start=1):
                    order = ("E0", "E4") if (index + repetition) % 2 == 0 else ("E4", "E0")
                    for method in order:
                        output = model_stage(calls[method], "single", prompts[method], case["prompt"])
                        row = {"dataset": DATASET, "case_id": case["case_id"], "repetition": repetition,
                               "retries": 0, "stages": [output]}
                        outputs[method].write(json.dumps(row, allow_nan=False) + "\n")
                        outputs[method].flush()
                        manifest["recorded_attempts"][method] += 1
                        manifest["inference_attempts"][method] += 1
                print(f"Finished repetition {repetition} for {len(cases)} paired cases", flush=True)
                write_json(target, manifest)
        manifest["recorded_attempts"]["E3"] = manifest["recorded_attempts"]["E0"]
        manifest["e3_reuse"]["sha256"] = sha(run_dir / manifest["e3_reuse"]["path"])
        manifest["exit_status"]["generate"] = 0
    except BaseException:
        manifest["exit_status"]["generate"] = 1
        raise
    finally:
        manifest["inference_completed_at"] = now()
        write_json(target, manifest)


@contextmanager
def logs_to_stderr():
    sys.stdout.flush()
    saved = os.dup(1)
    try:
        os.dup2(2, 1)
        yield
    finally:
        sys.stdout.flush()
        os.dup2(saved, 1)
        os.close(saved)


def provider(method, settings):
    prompt = sys.stdin.read(4001)
    if not prompt.strip() or len(prompt) > 4000:
        raise ValueError("Scenario text must contain between 1 and 4000 characters.")
    with logs_to_stderr():
        original, constrained, _ = start_model(settings)
        result = model_stage(constrained if method == "E4" else original, "single",
                             frozen_prompt(method).read_text(), prompt)
    if result.get("finish_reason") != "stop":
        raise RuntimeError("The model did not return a complete interpretation.")
    print(result["text"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("freeze-inputs")
    for mode in ("smoke", "generate", "provider"):
        command = commands.add_parser(mode)
        if mode == "provider":
            command.add_argument("--approach", choices=("E3", "E4"), default="E4")
        else:
            command.add_argument("--run-dir", type=Path, required=True)
        add_model_arguments(command)
    args = vars(parser.parse_args())
    match args.pop("command"):
        case "freeze-inputs":
            freeze_inputs()
        case "smoke":
            return smoke(args.pop("run_dir"), args)
        case "generate":
            generate(args.pop("run_dir"), args)
        case "provider":
            provider(args.pop("approach"), args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
