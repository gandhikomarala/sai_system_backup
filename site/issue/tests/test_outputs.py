import os
import sys
import subprocess
import time
import pytest
import requests
from playwright.sync_api import sync_playwright

BACKEND_URL = "http://localhost:8888"
FRONTEND_URL = "http://localhost:5173"


@pytest.fixture(scope="module", autouse=True)
def setup_servers():
    """Starts FastAPI backend and static frontend server before tests run."""
    app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
    backend_dir = os.path.join(app_dir, "backend")
    frontend_dir = os.path.join(app_dir, "frontend")
    dist_dir = os.path.join(frontend_dir, "dist")

    # Build frontend if dist doesn't exist
    if not os.path.exists(dist_dir):
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, check=True)

    # Start FastAPI backend
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8888"],
        cwd=backend_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Start Static Frontend server
    frontend_proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", "5173", "--directory", dist_dir],
        cwd=frontend_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for servers to be ready
    backend_ready = False
    for _ in range(30):
        try:
            r = requests.get(f"{BACKEND_URL}/api/documents", timeout=1)
            if r.status_code == 200:
                backend_ready = True
                break
        except Exception:
            time.sleep(0.5)

    frontend_ready = False
    for _ in range(30):
        try:
            r = requests.get(FRONTEND_URL, timeout=1)
            if r.status_code == 200:
                frontend_ready = True
                break
        except Exception:
            time.sleep(0.5)

    if not backend_ready:
        backend_proc.terminate()
        frontend_proc.terminate()
        pytest.fail("Backend failed to start on port 8888")

    if not frontend_ready:
        backend_proc.terminate()
        frontend_proc.terminate()
        pytest.fail("Frontend failed to start on port 5173")

    yield

    backend_proc.terminate()
    frontend_proc.terminate()
    backend_proc.wait()
    frontend_proc.wait()


def test_backend_section_context_caching():
    """Verify backend returns distinct section contexts and does not return stale cached data."""
    # Request section 1
    r1 = requests.get(f"{BACKEND_URL}/api/documents/doc-1/context/sec-1")
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["section_id"] == "sec-1"
    assert "System Overview" in data1["title"]

    # Request section 2 (Tests Bug 2: Cache Key Bug)
    r2 = requests.get(f"{BACKEND_URL}/api/documents/doc-1/context/sec-2")
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["section_id"] == "sec-2", (
        f"Expected section_id 'sec-2' but got '{data2.get('section_id')}'. Cache key defect detected."
    )
    assert "Data Pipeline Specs" in data2["title"]


def test_playwright_section_context_switch():
    """Verify UI section switching correctly passes updated context to chat."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FRONTEND_URL)

        # Wait for doc loading
        page.wait_for_selector("#active-doc-title")

        # Click Section 2 tab
        page.click("#section-tab-sec-2")

        # Type message and send
        page.fill("#chat-input", "Explain data processing")
        page.click("#send-chat-btn")

        # Check assistant reply in chat messages
        page.wait_for_selector(".chat-message.assistant")
        message_text = page.inner_text("#chat-messages-container")

        assert "Data Pipeline Specs" in message_text or "Kafka streams" in message_text, (
            f"Chat response did not incorporate Section 2 context. Output: {message_text}"
        )

        browser.close()


def test_playwright_doc_switch_chat_isolation():
    """Verify switching documents isolates chat history and prevents leakage."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(FRONTEND_URL)

        page.wait_for_selector("#active-doc-title")

        # Send chat message in Doc 1
        page.fill("#chat-input", "Secret query for Doc 1")
        page.click("#send-chat-btn")
        page.wait_for_selector(".chat-message.assistant")

        # Switch to Doc 2
        page.click("#doc-item-doc-2")
        page.wait_for_timeout(500)

        # Chat container should NOT contain "Secret query for Doc 1"
        message_text = page.inner_text("#chat-messages-container")
        assert "Secret query for Doc 1" not in message_text, (
            "Chat history leaked across documents when switching active document."
        )

        browser.close()
