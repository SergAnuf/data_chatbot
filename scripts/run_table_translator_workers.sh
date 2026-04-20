#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# Default to the project-local uv virtualenv, but allow overrides via env vars.
VENV_PATH="${VENV_PATH:-${PROJECT_ROOT}/.venv}"
LOG_DIR="${LOG_DIR:-${PROJECT_ROOT}/logs/table_translator}"

# Positional args define the parallel fan-out; use PER_WORKER_LIMIT to make runs bounded.
WORKERS="${1:-}"
MODEL_NAME="${2:-Sport}"
TARGET_LANG="${3:-en}"

# Keep the common translator settings configurable without editing the script.
BATCH_SIZE="${BATCH_SIZE:-50}"
SOURCE_COL="${SOURCE_COL:-name}"
TARGET_COL="${TARGET_COL:-name_en}"
PER_WORKER_LIMIT="${PER_WORKER_LIMIT:-}"

if [[ -z "${WORKERS}" ]]; then
    echo "Usage: $0 <workers> [model_name] [target_lang]"
    echo "Full run example: $0 4 Sport en"
    echo "Bounded run example: PER_WORKER_LIMIT=200 $0 4 Sport en"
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
    echo "Starting ${WORKERS} translator workers with limit ${PER_WORKER_LIMIT} each"
else
    echo "Starting ${WORKERS} translator workers with no per-worker limit"
fi
echo "Logs: ${LOG_DIR}"

# Launch identical workers; SKIP LOCKED in the Python code ensures they claim different rows.
for worker_id in $(seq 1 "${WORKERS}"); do
    log_file="${LOG_DIR}/worker_${worker_id}_${timestamp}.log"
    echo "Launching worker ${worker_id}, log: ${log_file}"
    cmd=(
        "${VENV_PATH}/bin/python" -m src.processors.table_translator
        --model "${MODEL_NAME}" \
        --source "${SOURCE_COL}" \
        --target "${TARGET_COL}" \
        --lang "${TARGET_LANG}" \
        --batch-size "${BATCH_SIZE}" \
        --skip-locked \
    )
    if [[ -n "${PER_WORKER_LIMIT}" ]]; then
        cmd+=(--limit "${PER_WORKER_LIMIT}")
    fi
    nohup "${cmd[@]}" > "${log_file}" 2>&1 &
done

echo "Started ${WORKERS} workers."
echo "Use 'ps -ef | grep table_translator' to inspect running processes."
echo "Use 'tail -f ${LOG_DIR}/worker_1_${timestamp}.log' to watch a worker log."
