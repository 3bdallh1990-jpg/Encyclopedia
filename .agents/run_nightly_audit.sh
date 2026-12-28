#!/usr/bin/env bash
# ==============================================================================
# المراجعة الليلية التلقائية — موسوعة الأصول الحنبلية
# التوقيت المجدول: 00:00 بتوقيت الكويت (21:00 UTC) يومياً
# تنبيه: لا ينفّذ هذا السكربت git push تلقائياً بأي حال.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${SCRIPT_DIR}/logs"
mkdir -p "${LOG_DIR}"

STAMP="$(TZ='Asia/Kuwait' date +'%Y%m%d_%H%M%S')"
LOG_FILE="${LOG_DIR}/nightly_audit_${STAMP}.log"

{
  echo "======================================================================"
  echo "[Nightly Audit] Start: $(TZ='Asia/Kuwait' date +'%Y-%m-%d %H:%M:%S %Z') ($(date -u +'%Y-%m-%dT%H:%M:%SZ'))"
  echo "[Nightly Audit] Repo : ${REPO_ROOT}"
  echo "======================================================================"

  cd "${REPO_ROOT}"

  if ! command -v gemini >/dev/null 2>&1; then
    echo "[ERROR] gemini CLI not found in PATH (${PATH})."
    echo "        Install @google/gemini-cli or add it to PATH before running scheduled audits."
    exit 127
  fi

  PROMPT="اقرأ .agents/AGENT_PROMPT.md و.agents/audit_state.json، ونفّذ الدفعة الحالية فقط (current_batch) بكامل خطواتها وبوابات التحقق البرمجية، ودوّن الملاحظات والتعديلات في .agents/OBSERVATIONS.md و.agents/REVIEW_LOG.md وحدّث .agents/audit_state.json، ثم احفظ التعديلات في git commit محلي على فرع main دون تنفيذ git push."

  gemini -p "${PROMPT}"

  echo "======================================================================"
  echo "[Nightly Audit] Finished: $(TZ='Asia/Kuwait' date +'%Y-%m-%d %H:%M:%S %Z')"
  echo "======================================================================"
} >> "${LOG_FILE}" 2>&1
