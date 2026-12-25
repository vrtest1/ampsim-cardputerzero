#!/bin/sh
# Launched by APPLaunch (Terminal=false). Log: /tmp/ampsim.log
cd "$(dirname "$0")" || exit 1
exec python3 -u ampmain.py "$@" >/tmp/ampsim.log 2>&1
