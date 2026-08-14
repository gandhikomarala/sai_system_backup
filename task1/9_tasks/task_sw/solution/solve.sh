#!/usr/bin/env bash
set -euo pipefail

# 1. Fix the backend: remove singleton session bug
python3 - <<'PYEOF'
import re
with open('/app/backend/main.py', 'r') as f:
    src = f.read()

# Replace singleton DatabaseSessionManager with yielding get_db
src = re.sub(
    r'class DatabaseSessionManager:.*?get_db = DatabaseSessionManager\(\)',
    '''def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()''',
    src,
    flags=re.DOTALL
)

with open('/app/backend/main.py', 'w') as f:
    f.write(src)
PYEOF

# 2. Fix the frontend: add AbortController and disable button
python3 - <<'PYEOF'
with open('/app/frontend/src/App.jsx', 'r') as f:
    src = f.read()

# Add useRef import if needed
if 'useRef' not in src:
    src = src.replace("import React, { useState }", "import React, { useState, useRef }")

# Inject AbortController logic
src = src.replace(
    'const [loading, setLoading] = useState(false)',
    'const [loading, setLoading] = useState(false)\n  const abortControllerRef = useRef(null)'
)

src = src.replace(
    'const handleGenerate = async () => {\n    // Bug: Out-of-order responses from concurrent requests will overwrite the state with stale data.\n    setLoading(true)',
    '''const handleGenerate = async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();
    setLoading(true)'''
)

src = src.replace(
    "method: 'POST'",
    "method: 'POST',\n        signal: abortControllerRef.current.signal"
)

src = src.replace(
    'console.error(err)',
    '''if (err.name !== 'AbortError') {
        console.error(err)
      }'''
)

src = src.replace(
    '<button onClick={handleGenerate}>',
    '<button onClick={handleGenerate} disabled={loading}>'
)

with open('/app/frontend/src/App.jsx', 'w') as f:
    f.write(src)
PYEOF
