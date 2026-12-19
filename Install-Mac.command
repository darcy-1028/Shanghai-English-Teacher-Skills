#!/bin/bash
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null; then
  python3 -B install.py --target codex
  result=$?
else
  echo "请先安装 Python 3.10 或更高版本。"
  result=1
fi
if [ -t 0 ]; then read -r -p "按回车关闭窗口。"; fi
exit "$result"
