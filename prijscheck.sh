#!/usr/bin/env bash
# Mac/Linux: ./prijscheck.sh            (vergelijk)
#            ./prijscheck.sh trend --zoek AZOLLA
cd "$(dirname "$0")"
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
.venv/bin/python -m prijscheck "$@"
