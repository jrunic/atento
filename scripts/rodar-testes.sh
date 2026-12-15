#!/usr/bin/env bash
# Roda a suíte como o CI roda. Só biblioteca padrão.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHONPATH=src python3 -m unittest discover -s tests -v
