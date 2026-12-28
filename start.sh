#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -n "${FLORALIA_PYTHON:-}" ]; then
  interpreter=$FLORALIA_PYTHON
elif [ -x .venv/bin/python ]; then
  interpreter=.venv/bin/python
elif command -v python3.12 >/dev/null 2>&1; then
  interpreter=python3.12
else
  interpreter=python3
fi
if ! command -v "$interpreter" >/dev/null 2>&1; then
  printf '%s\n' '未找到 Python。请安装 Python 3.12，或设置 FLORALIA_PYTHON。' >&2
  exit 1
fi
exec "$interpreter" -X utf8 scripts/start_full.py "$@"
