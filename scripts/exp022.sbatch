#!/usr/bin/env bash
#SBATCH --job-name=anx-exp022
#SBATCH --account=developers
#SBATCH --partition=gpu
#SBATCH --gres=gpu:l40:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=00:20:00
#SBATCH --output=/dev/null
#SBATCH --error=/dev/null

set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
mode="${1:-}"
root="results/EXP_002.02_semantic_scenario_compilation"
case "$mode" in
    preflight)
        [[ $# == 1 ]] || exit 2
        root="$root/preflight/runs"
        ;;
    generate)
        [[ $# == 2 ]] || exit 2
        root="$root/runs"
        ;;
    *)
        exit 2
        ;;
esac
shift
args=()
if [[ "$mode" == generate ]]; then
    args+=(--preflight-run "$1")
fi
run_dir="$root/$(TZ=Europe/Brussels date +%Y%m%d_%H%M%S)_$SLURM_JOB_ID"
mkdir -p "$root"
mkdir "$run_dir"
mkdir "$run_dir/logs"
exec > "$run_dir/logs/slurm.out" 2> "$run_dir/logs/slurm.err"
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
qwen_python="${ANX_QWEN_PYTHON:-$HOME/cardBot/cardBOT/.venv-serve/bin/python}"
checkpoint="${ANX_QWEN_CHECKPOINT:-$HOME/cardBot/cardBOT/models/Qwen3.5-4B}"
exec "$qwen_python" -m pilot0.stage2.exp022_generate "$mode" --run-dir "$run_dir" --checkpoint "$checkpoint" "${args[@]}"
