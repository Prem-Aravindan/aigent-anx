#!/usr/bin/env bash
#SBATCH --job-name=anx-exp021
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

set -eo pipefail
cd "$SLURM_SUBMIT_DIR"
mode="$1"
root="results/EXP_002.01_grounded_interpretation"
if [[ "$mode" == smoke ]]; then
    root="$root/preflight/smoke_runs"
elif [[ "$mode" == generate ]]; then
    root="$root/runs"
else
    exit 2
fi
run_dir="$root/$(TZ=Europe/Brussels date +%Y%m%d_%H%M%S)_$SLURM_JOB_ID"
mkdir -p "$root"
mkdir "$run_dir"
mkdir "$run_dir/logs"
exec > "$run_dir/logs/slurm.out" 2> "$run_dir/logs/slurm.err"
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
qwen_python="$ANX_QWEN_PYTHON"
checkpoint="$ANX_QWEN_CHECKPOINT"
if [[ -z "$qwen_python" ]]; then qwen_python="$HOME/cardBot/cardBOT/.venv-serve/bin/python"; fi
if [[ -z "$checkpoint" ]]; then checkpoint="$HOME/cardBot/cardBOT/models/Qwen3.5-4B"; fi
exec "$qwen_python" -m pilot0.stage2.exp021_generate "$mode" --run-dir "$run_dir" --checkpoint "$checkpoint"
