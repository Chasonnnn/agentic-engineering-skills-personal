#!/bin/bash
# G3 batch job. Submit with the group QoS on the command line or edit the lines below:
#   sbatch --account=ACCOUNT --qos=GROUP_QOS --requeue job_template.sbatch
# There is no default QoS: a job with no --qos fails or lands on the wrong tier.
#SBATCH --partition=g3
#SBATCH --gres=gpu:nvidia_b300_sxm6_ac:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64g
#SBATCH --time=12:00:00
#SBATCH --signal=B:SIGTERM@900
#SBATCH --output=slurm-%x-%j.out
set -euo pipefail

: "${PROJECT_PYTHON:?absolute path of the environment interpreter}"
: "${TRAIN_SCRIPT:?absolute path of the script to run}"
: "${HF_HOME:?existing writable Hugging Face cache on NFS}"
[[ -x "$PROJECT_PYTHON" ]] || { echo "ERROR: missing $PROJECT_PYTHON" >&2; exit 1; }

# Node-local scratch is fast and is not shared between nodes. Other users also write there.
SCRATCH="/scratch/$USER/$SLURM_JOB_ID"
mkdir -p "$SCRATCH"
cleanup() { rm -rf -- "$SCRATCH"; }
trap cleanup EXIT

hostname
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
# The script must catch SIGTERM, save a checkpoint to NFS and exit; a requeued job resumes from it.
"$PROJECT_PYTHON" "$TRAIN_SCRIPT" "$@" &
wait $!
