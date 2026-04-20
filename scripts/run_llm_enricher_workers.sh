#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# Default to the project-local uv virtualenv, but allow overrides via env vars.
VENV_PATH="${VENV_PATH:-${PROJECT_ROOT}/.venv}"
LOG_DIR="${LOG_DIR:-${PROJECT_ROOT}/logs/llm_enricher}"

# Positional args define the parallel fan-out; use PER_WORKER_LIMIT to make runs bounded.
WORKERS="${1:-}"
PROMPT_PATH="${2:-prompts/listing_description_extract4.txt}"

# Keep the common enricher settings configurable without editing the script.
BATCH_SIZE="${BATCH_SIZE:-20}"
MODEL_NAME="${MODEL_NAME:-Listing}"
SOURCE_COL="${SOURCE_COL:-description}"
TARGET_COL="${TARGET_COL:-description_llm}"
PER_WORKER_LIMIT="${PER_WORKER_LIMIT:-}"

if [[ -z "${WORKERS}" ]]; then
    echo "Usage: $0 <workers> [prompt_path]"
    echo "Full run example: $0 4 prompts/listing_description_extract4.txt"
    echo "Bounded run example: PER_WORKER_LIMIT=200 $0 4 prompts/listing_description_extract4.txt"
    exit 1
fi

if [[ ! -x "${VENV_PATH}/bin/python" ]]; then
    echo "Python executable not found at ${VENV_PATH}/bin/python"
    exit 1
fi

# Each worker gets its own log file so parallel runs are easy to inspect.
mkdir -p "${LOG_DIR}"

cd "${PROJECT_ROOT}"

timestamp="$(date +%Y%m%d_%H%M%S)"
if [[ -n "${PER_WORKER_LIMIT}" ]]; then
    echo "Starting ${WORKERS} workers with limit ${PER_WORKER_LIMIT} each"
else
    echo "Starting ${WORKERS} workers with no per-worker limit"
fi
echo "Logs: ${LOG_DIR}"

# Launch identical workers; SKIP LOCKED in the Python code ensures they claim different rows.
for worker_id in $(seq 1 "${WORKERS}"); do
    log_file="${LOG_DIR}/worker_${worker_id}_${timestamp}.log"
    echo "Launching worker ${worker_id}, log: ${log_file}"
    cmd=(
        "${VENV_PATH}/bin/python" -m src.processors.llm_column_enricher
        --model "${MODEL_NAME}" \
        --source "${SOURCE_COL}" \
        --target "${TARGET_COL}" \
        --prompt "${PROMPT_PATH}" \
        --batch-size "${BATCH_SIZE}" \
        --skip-locked \
    )
    if [[ -n "${PER_WORKER_LIMIT}" ]]; then
        cmd+=(--limit "${PER_WORKER_LIMIT}")
    fi
    nohup "${cmd[@]}" > "${log_file}" 2>&1 &
done

echo "Started ${WORKERS} workers."
echo "Use 'ps -ef | grep llm_column_enricher' to inspect running processes."
echo "Use 'tail -f ${LOG_DIR}/worker_1_${timestamp}.log' to watch a worker log."
