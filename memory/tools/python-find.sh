#!/bin/sh
# python-find.sh: finds a Python 3 that really runs. To be sourced:
#   . memory/tools/python-find.sh
#   PY=$(find_python) || exit 2
#
# On Windows `python3` is usually on PATH and is not Python: it is a Microsoft Store placeholder that
# prints "Python was not found" and exits 49. `command -v` therefore answers wrongly. In the reference
# deployment that silently switched off a session-start script, so each name is tried by running it.

find_python() {
  for _candidate in python3 python py; do
    if "$_candidate" -c 'import sys; sys.exit(sys.version_info[0] != 3)' >/dev/null 2>&1; then
      echo "$_candidate"
      return 0
    fi
  done
  return 1
}
