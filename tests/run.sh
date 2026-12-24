#!/bin/bash
# Run in WSL: needs ~/ha-test/venv with Home Assistant installed.
cd ~/ha-test
venv/bin/python "$(dirname "$(readlink -f "$0")")/e2e.py" ~/ha-test/venv ~/ha-test/cfg "$@" 2>&1 | tail -45 | cut -c1-600
grep "ERROR" cfg/out.log | grep -v assist | cut -c1-250 | head
