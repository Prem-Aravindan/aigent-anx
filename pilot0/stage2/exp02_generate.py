"""Freeze prompts and run the Experiment 02 comparison with one offline engine."""

import argparse
import hashlib
import json
import os
import subprocess
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from zoneinfo import ZoneInfo

from pilot0.stage2.exp02_interpretation import VERSIONS, decoded, prompts
from pilot0.stage2.interpretation import QwenInterpreter, add_model_arguments
from pilot0.stage2.scenarios import CAPABILITIES

EXPERIMENT = Path("results/EXP-002_interpretation_optimization")
DATASETS = ("regression_v1", "heldout_v1")
REPETITIONS = 3
PROMPT_DIRS = {"E0": "E0_original", "E1": "E1_single_pass", "E2": "E2_two_stage"}


def now():
    return datetime.now(ZoneInfo("Europe/Brussels")).isoformat(timespec="seconds")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def freeze_prompts():
    for approach, stages in prompts().items():
        folder = EXPERIMENT / "prompts" / PROMPT_DIRS[approach]
        folder.mkdir(parents=True, exist_ok=True)
        for key, prompt in stages.items():
            with (folder / f"{key}.txt").open("x") as handle:
                handle.write(prompt)


def model_stage(model, name, system, request):
    started = perf_counter()
    try:
        [completion] = model.engine.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": request}],
            model.sampling, use_tqdm=False, chat_template=model.template,
            chat_template_kwargs=model.provenance["chat_template_kwargs"],
        )
        output = completion.outputs[0]
        return {
            "stage": name, "text": output.text, "seconds": perf_counter() - started,
            "finish_reason": output.finish_reason, "stop_reason": output.stop_reason,
            "input_tokens": len(completion.prompt_token_ids), "output_tokens": len(output.token_ids),
        }
    except (RuntimeError, ValueError) as exc:
        return {"stage": name, "seconds": perf_counter() - started, "error": str(exc)}


def interpret(model, approach, stages, request):
    if approach != "E2":
        return [model_stage(model, "single", stages["single"], request)]
    recognition = model_stage(model, "recognition", stages["recognition"], request)
    candidate = decoded(recognition) or {}
    scenario_id = candidate.get("scenario_id")
    if recognition.get("finish_reason") == "stop" and set(candidate) == {"status", "scenario_id"} \
            and candidate["status"] == "selected" and isinstance(scenario_id, str) and scenario_id in CAPABILITIES:
        return [recognition, model_stage(model, "extraction", stages[scenario_id], request)]
    return [recognition]


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def generate(run_dir, settings):
    run_dir.mkdir(parents=True, exist_ok=True)
    datasets = {name: EXPERIMENT / "datasets" / f"{name}.jsonl" for name in DATASETS}
    cases = {name: read_rows(path) for name, path in datasets.items()}
    prompts_by_method = {
        approach: {path.stem: path.read_text() for path in (EXPERIMENT / "prompts" / folder).glob("*.txt")}
        for approach, folder in PROMPT_DIRS.items()
    }
    reference_path = EXPERIMENT / "datasets" / "references_v1.json"
    target = run_dir / "manifest.json"
    manifest = {
        "experiment_id": "EXP-002", "run_id": run_dir.name, "branch": git("branch", "--show-current"),
        "git_commit": git("rev-parse", "HEAD"), "start_at": now(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "dataset_sha256": {name: sha(path) for name, path in datasets.items()},
        "reference_sha256": sha(reference_path), "prompt_versions": VERSIONS,
        "prompts_sha256": {name: {stage: hashlib.sha256(text.encode()).hexdigest() for stage, text in stages.items()}
                           for name, stages in prompts_by_method.items()},
        "code_sha256": {str(path): sha(path) for path in sorted(Path("pilot0/stage2").glob("exp02_*.py"))},
        "scientific_registry": {key: {"model_version": entry.version, "workflow": entry.workflow,
                                      "placement": entry.placement, "data_scope": entry.data_scope}
                                for key, entry in CAPABILITIES.items()},
        "dependencies": {name: version(name) for name in ("fastapi", "httpx", "numpy", "pydantic", "vllm",
                                                           "torch", "transformers")},
        "repetitions": REPETITIONS,
        "expected_attempts": {name: sum(map(len, cases.values())) * REPETITIONS for name in PROMPT_DIRS},
        "recorded_attempts": dict.fromkeys(PROMPT_DIRS, 0), "seed": settings["seed"],
        "warnings": ["Single warm engine shared across sequential approaches. Prefix cache state can affect timings.",
                     "Token totals cover successfully returned model stages."],
        "exit_status": {"generate": None, "score": None},
    }
    log_dir = run_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    gpu = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv"],
        capture_output=True, text=True, check=False,
    )
    manifest["gpu"] = (gpu.stdout or gpu.stderr).strip()
    (log_dir / "environment.txt").write_text(
        f"node={os.uname().nodename}\njob={manifest['slurm_job_id']}\n{manifest['gpu']}\n"
        + "\n".join(f"{key}={value}" for key, value in manifest["dependencies"].items()) + "\n"
    )
    with target.open("x") as stream:
        json.dump(manifest, stream, indent=2)
    try:
        model = QwenInterpreter(**settings)
        manifest["model"] = model.provenance
        if model.provenance["prompt_sha256"] != manifest["prompts_sha256"]["E0"]["single"]:
            raise ValueError("Frozen E0 prompt differs from the original runtime prompt.")
        refs = run_dir / "references"
        refs.mkdir()
        (refs / "references_v1.json").write_bytes(reference_path.read_bytes())
        write_json(target, manifest)
        for approach, stages in prompts_by_method.items():
            folder = run_dir / approach
            folder.mkdir()
            with (folder / "raw_outputs.jsonl").open("x") as stream:
                for dataset, entries in cases.items():
                    for repetition in range(1, REPETITIONS + 1):
                        for case in entries:
                            row = {"dataset": dataset, "case_id": case["case_id"], "repetition": repetition,
                                   "retries": 0, "stages": interpret(model, approach, stages, case["prompt"])}
                            stream.write(json.dumps(row, allow_nan=False) + "\n")
                            stream.flush()
                            manifest["recorded_attempts"][approach] += 1
                    print(f"{approach} {dataset} recorded {len(entries) * REPETITIONS} attempts", flush=True)
                write_json(target, manifest)
        manifest["exit_status"]["generate"] = 0
    except BaseException:
        manifest["exit_status"]["generate"] = 1
        raise
    finally:
        manifest["inference_completed_at"] = now()
        write_json(target, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("freeze-prompts")
    command = commands.add_parser("generate")
    command.add_argument("--run-dir", type=Path, required=True)
    add_model_arguments(command)
    args = vars(parser.parse_args())
    if args.pop("command") == "freeze-prompts":
        freeze_prompts()
    else:
        generate(args.pop("run_dir"), args)


if __name__ == "__main__":
    main()
