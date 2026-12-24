#!/bin/zsh
cd "${0:A:h}/.." || exit 1
export PYTHONDONTWRITEBYTECODE=1
PY=""
for p in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  [ -x "$p" ] && "$p" -c "import openpyxl" 2>/dev/null && PY="$p" && break
done
[ -z "$PY" ] && echo "Python with openpyxl was not found. See Troubleshooting in README.md." && read -k 1 && exit 1
read -q "?Put the previous version back on the public dashboard? (y/n) " && echo && "$PY" sync/publish.py restore
echo
read -k 1 "?Press any key to close."
