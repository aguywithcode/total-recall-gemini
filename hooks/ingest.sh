#!/bin/bash
LOG_FILE="$HOME/.gemini/logs/total-recall-ingest.log"
mkdir -p "$(dirname "$LOG_FILE")"

# Read STDIN JSON (Gemini CLI hooks pass event data here)
INPUT_JSON=$(cat)
TRANSCRIPT_PATH=$(echo "$INPUT_JSON" | python3 -c "import sys, json; print(json.load(sys.stdin).get('transcript_path', ''))" 2>/dev/null)
EVENT_NAME=$(echo "$INPUT_JSON" | python3 -c "import sys, json; print(json.load(sys.stdin).get('hook_event_name', ''))" 2>/dev/null)

echo "[$(date)] Triggered ingest hook ($EVENT_NAME)..." >> "$LOG_FILE"

# Define the ingest command
PYTHON_BIN="/Users/michaelbrown/.pyenv/versions/3.13.4/bin/python3"
SCRIPT_PATH="$(dirname "$0")/../scripts/recall.py"

if [ -n "$TRANSCRIPT_PATH" ]; then
    CMD="$PYTHON_BIN \"$SCRIPT_PATH\" ingest \"$TRANSCRIPT_PATH\""
else
    CMD="$PYTHON_BIN \"$SCRIPT_PATH\" ingest"
fi

# Execution Strategy:
# - PreCompress: Throttled to once every 15 minutes (900s) to avoid excessive background work.
# - SessionEnd: Always runs to ensure final history is captured.
if [ "$EVENT_NAME" == "PreCompress" ]; then
    THROTTLE_FILE="/tmp/total_recall_precompress_last"
    LAST_RUN=$(cat "$THROTTLE_FILE" 2>/dev/null || echo 0)
    CURRENT_TIME=$(date +%s)
    if [ $((CURRENT_TIME - LAST_RUN)) -lt 900 ]; then
        exit 0
    fi
    echo "$CURRENT_TIME" > "$THROTTLE_FILE"
fi

# All hooks run in the background to avoid UI lag.
(
    eval "$CMD" >> "$LOG_FILE" 2>&1
    echo "[$(date)] Background $EVENT_NAME ingest complete." >> "$LOG_FILE"
) &