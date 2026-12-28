#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 tests/test111-policy.py
python3 tests/test111-health.py
python3 tests/test111-backend.py
node tests/test111-ui.cjs
python3 - <<'PY'
from pathlib import Path
root=Path('Uniter_1.1.1/payload')
for p in [*root.rglob('*.py'),root/'usr/libexec/rpcd/uniter',root/'www/cgi-bin/uniter-api']:
    compile(p.read_bytes(),str(p),'exec')
print('Python syntax: OK')
PY
sh -n Uniter_1.1.1/payload/www/cgi-bin/uniter-status
node --check Uniter_1.1.1/payload/www/uniter/uniter.js
