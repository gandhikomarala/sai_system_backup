import concurrent.futures
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx

def test_backend_concurrency_safe():
    """Verify that the backend handles concurrent requests without database thread-safety crashes."""
    
    # 1. Start the FastAPI server in a subprocess to ensure real threading
    # We run it from the /app directory so imports work
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000", "--host", "127.0.0.1"],
        cwd="/app",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    try:
        # Wait for server to boot (up to 5 seconds)
        for _ in range(10):
            if process.poll() is not None:
                stdout, stderr = process.communicate()
                raise RuntimeError(f"Server died on boot. Stderr: {stderr.decode()}")
            try:
                # Test connection
                httpx.get("http://127.0.0.1:8000/", timeout=1.0)
                break
            except httpx.ConnectError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Server failed to bind to port within 5 seconds.")
        
        # 2. Fire 10 concurrent requests
        def make_request(i):
            url = f"http://127.0.0.1:8000/generate?ingredients=test{i}"
            return httpx.post(url, timeout=10.0)

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request, i) for i in range(10)]
            responses = [f.result() for f in concurrent.futures.as_completed(futures)]
        
        # 3. Check that all requests succeeded
        for idx, resp in enumerate(responses):
            assert resp.status_code == 200, f"Request failed with {resp.status_code}: {resp.text}"
            
        # 4. Check the database
        db_path = Path("/app/recipes.db")
        assert db_path.exists(), "recipes.db was not created."
        
        conn = sqlite3.connect(str(db_path))
        cursor = conn.execute("SELECT COUNT(*) FROM recipes")
        count = cursor.fetchone()[0]
        conn.close()
        
        assert count >= 10, f"Expected at least 10 recipes in the database, found {count}"

    finally:
        process.terminate()
        process.wait()


def test_frontend_race_condition():
    """Verify that the React frontend has proper concurrency control to avoid stale closures."""
    app_jsx_path = Path("/app/frontend/src/App.jsx")
    assert app_jsx_path.exists(), "App.jsx not found at /app/frontend/src/App.jsx"

    content = app_jsx_path.read_text()
    
    # Strip all JS and JSX comments to prevent cheating
    content_no_jsx = re.sub(r'\{/\*.*?\*/\}', '', content, flags=re.DOTALL)
    clean_content = re.sub(r'//.*', '', content_no_jsx)
    
    # The fix MUST implement either AbortController or a ref to track active requests.
    has_abort = "AbortController" in clean_content
    has_ref_tracker = "useRef" in clean_content and "current" in clean_content
    
    assert has_abort or has_ref_tracker, (
        "The frontend must use AbortController or a request ID tracker (useRef) to prevent out-of-order race conditions!"
    )
    
    # Also verify the button disabling is present and not just in a comment
    assert "disabled=" in clean_content, "The Generate button must be disabled during loading."
