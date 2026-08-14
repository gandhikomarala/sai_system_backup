#!/usr/bin/env python3
"""Terminus 3 Auditor & Tooling — self-hosted web app.

Backed by our 127-check checker.py. No external dependencies (stdlib only).

Run:
    python3 server.py [port]
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
PORT = int(os.environ.get("PORT", "8787"))

sys.path.insert(0, str(BASE))
import checker  # noqa: E402  our 127-check engine

# Audits must be fast: skip the slow registry digest-freshness checks in the
# web request (they are flagged as "verify manually" instead).
checker.docker_available = lambda: False

STARTER_DIGEST_PY = "de572b33eae61a53675a87bbd02b5e365df7b6b2b06c9276124e965cec08c452"


def _clean_join(extract_dir: Path, name: str) -> Path:
    target = (extract_dir / name).resolve()
    if not str(target).startswith(str(extract_dir.resolve())):
        raise ValueError(f"unsafe path in zip: {name}")
    return target


REQUIRED_ROOT = ("task.toml", "instruction.md", "environment/Dockerfile",
                 "solution/solve.sh", "tests/Dockerfile", "tests/test.sh", "tests/test_outputs.py")


def _unwrap_root(dest: Path):
    """Promote the contents of a single enclosing task-folder to the root, so the
    user can zip either the task folder or its inner contents and get the same result."""
    if (dest / "task.toml").exists():
        return
    top = sorted(p for p in dest.iterdir() if p.is_dir())
    junk = {p for p in top if p.name in ("__MACOSX",)}
    top = [p for p in top if p not in junk]
    if len(top) != 1:
        return
    wrapper = top[0]
    if not (wrapper / "task.toml").exists():
        return
    for child in list(wrapper.iterdir()):
        shutil.move(str(child), str(dest / child.name))
    wrapper.rmdir()


def extract_zip(data: bytes, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for m in zf.infolist():
            target = _clean_join(dest, m.filename)
            if m.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(m) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    _unwrap_root(dest)


def build_file_tree(root: Path) -> list:
    nodes = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        parts = rel.parts
        if len(parts) != 1:
            continue
        nodes.append({"name": p.name, "path": str(rel), "dir": p.is_dir()})
    return nodes


def run_audit(data: bytes) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="t3audit_"))
    try:
        extract_zip(data, tmp)
        cl = checker.run_checklist(str(tmp))
        findings = []
        for r in cl.results:
            if r.passed:
                kind = "PASS"
            elif r.severity == "high":
                kind = "FAIL"
            else:
                kind = "WARN"
            findings.append({
                "name": r.name, "passed": r.passed, "kind": kind,
                "severity": r.severity, "message": r.message, "file_ref": r.file_ref,
            })
        score = int(100 * cl.passed_count / cl.total) if cl.total else 0
        return {
            "ok": True,
            "score": score,
            "total": cl.total,
            "passed": cl.passed_count,
            "failed": cl.failed_count,
            "high_failures": len(cl.high_failures),
            "findings": findings,
            "manual": checker.MANUAL,
            "file_tree": build_file_tree(tmp),
        }
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "error": f"audit failed: {exc}"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def docker_oracle(data: bytes) -> dict:
    """Build the env + verifier images, run solution/solve.sh, then test.sh.

    Mirrors: stb harbor run -a oracle  (reward 1 = oracle passes)."""
    try:
        r = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return {"ok": False, "error": "docker daemon not available"}
    except Exception as exc:
        return {"ok": False, "error": f"docker unavailable: {exc}"}

    tag = f"t3w_{uuid.uuid4().hex[:8]}"
    tmp = Path(tempfile.mkdtemp(prefix="t3oracle_"))
    outdir = tmp / "artifact"
    outdir.mkdir()
    logs = tmp / "logs"
    logs.mkdir()
    try:
        extract_zip(data, tmp)
        # task.toml -> artifacts
        toml_path = tmp / "task.toml"
        if not toml_path.exists():
            # maybe nested in a wrapper folder
            candidates = sorted(tmp.rglob("task.toml"))
            if not candidates:
                return {"ok": False, "error": "no task.toml found in zip"}
            toml_path = candidates[0]
        cfg, _ = checker.load_task_toml(toml_path.parent)
        artifacts = cfg.get("artifacts", []) if cfg else []
        if not artifacts:
            return {"ok": False, "error": "task.toml has no top-level artifacts"}
        art = artifacts[0]
        parent = str(Path(art).parent)
        # build env image
        env_dir = toml_path.parent / "environment"
        if not env_dir.is_dir() or not (env_dir / "Dockerfile").exists():
            return {"ok": False, "error": "environment/Dockerfile not found"}
        b = subprocess.run(["docker", "build", "-q", "-t", f"{tag}_env", str(env_dir)],
                           capture_output=True, text=True, timeout=1800)
        if b.returncode != 0:
            return {"ok": False, "error": "env build failed:\n" + (b.stderr or b.stdout)[-2000:]}
        sol_dir = toml_path.parent / "solution"
        if not (sol_dir / "solve.sh").exists():
            return {"ok": False, "error": "solution/solve.sh not found"}
        run = subprocess.run(
            ["docker", "run", "--rm",
             "-v", f"{sol_dir}:/oracle", "-v", f"{outdir}:{parent}",
             f"{tag}_env", "bash", "/oracle/solve.sh"],
            capture_output=True, text=True, timeout=1800)
        if run.returncode != 0:
            return {"ok": False, "error": "solve.sh failed:\n" + (run.stderr or run.stdout)[-2000:]}
        # build tests image
        tests_dir = toml_path.parent / "tests"
        if not tests_dir.is_dir() or not (tests_dir / "Dockerfile").exists():
            return {"ok": False, "error": "tests/Dockerfile not found"}
        bt = subprocess.run(["docker", "build", "-q", "-t", f"{tag}_tests", str(tests_dir)],
                            capture_output=True, text=True, timeout=1800)
        if bt.returncode != 0:
            return {"ok": False, "error": "tests build failed:\n" + (bt.stderr or bt.stdout)[-2000:]}
        vt = subprocess.run(
            ["docker", "run", "--rm",
             "-v", f"{outdir}:{parent}", "-v", f"{logs}:/logs/verifier",
             f"{tag}_tests", "bash", "/tests/test.sh"],
            capture_output=True, text=True, timeout=1800)
        reward = None
        rw = logs / "reward.txt"
        if rw.exists():
            reward = rw.read_text().strip()
        detail = (vt.stdout or vt.stderr or "")
        # keep only the pytest short summary
        for marker in ("short test summary info", "====="):
            pass
        return {
            "ok": True,
            "reward": reward,
            "oracle_exit": run.returncode,
            "verifier_exit": vt.returncode,
            "summary": detail[-3000:],
        }
    except Exception as exc:
        return {"ok": False, "error": f"oracle run failed: {exc}"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for img in (f"{tag}_env", f"{tag}_tests"):
            subprocess.run(["docker", "rmi", img], capture_output=True, text=True, timeout=120)


# ---------------- starter template ----------------
STARTER_FILES = {
    "task.toml": """version = "2.0"
name = "my-task-name"
artifacts = ["/app/output/results.json"]

[metadata]
author_name = "anonymous"
author_email = "anonymous"
category = "Software"
subcategory = "Databases"
tags = ["placeholder", "example", "starter"]
languages = ["python"]
difficulty = "advanced"
expert_time_estimate_hours = 6
difficulty_explanation = "What makes this hard — the core crux the agent must get right."
solution_explanation = "How the oracle solves it."
verification_explanation = "How the verifier decides the task was solved."
relevant_experience = "The background that qualifies you to author this task."

[verifier]
timeout_sec = 1800
environment_mode = "separate"

[agent]
timeout_sec = 3600

[environment]
network_mode = "public"
build_timeout_sec = 900
cpus = 2
memory_mb = 8192
storage_mb = 10240
""",
    "instruction.md": """Describe the task goal in 1-2 short paragraphs or a bulleted list of up to 20 items.

Use absolute paths (e.g. `/app/data/input.csv`). State exactly what the agent
must produce and where (e.g. write `/app/output/results.json`). List every
constraint the verifier checks. Do NOT include solution hints or step-by-step
instructions — give the what, never the how.
""",
    "environment/Dockerfile": f"""FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:{STARTER_DIGEST_PY}

RUN apt-get update \\
    && apt-get install -y --no-install-recommends \\
        tmux \\
        asciinema \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Pin every dependency to an exact version.
# RUN pip install --no-cache-dir numpy==1.26.4

# COPY app/ /app/
""",
    "environment/.dockerignore": """solution/
tests/
.git
__pycache__
*.pyc
""",
    "solution/solve.sh": """#!/bin/bash
set -e

# Deterministic oracle: derive the answer, do not hardcode it.
# Chain 5+ commands with intermediate state.
mkdir -p /app/output
# ... your solution steps ...
echo "placeholder" > /app/output/results.json
""",
    "tests/Dockerfile": f"""FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:{STARTER_DIGEST_PY}

RUN apt-get update \\
    && apt-get install -y --no-install-recommends \\
        tmux \\
        asciinema \\
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

RUN mkdir -p /app/output
WORKDIR /tests

COPY . /tests/
RUN chmod +x /tests/test.sh
""",
    "tests/test.sh": """#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier

python -m pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA
rc=$?

if [ "$rc" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi

exit 0
""",
    "tests/test_outputs.py": '''from pathlib import Path

ARTIFACT = Path("/app/output/results.json")


def test_artifact_exists():
    """The results artifact must be present."""
    assert ARTIFACT.exists(), "results.json does not exist"
''',
}


def build_starter_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in STARTER_FILES.items():
            zf.writestr(name, content)
    return buf.getvalue()


def build_task_zip(src: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src.rglob("*")):
            if p.is_dir():
                continue
            rel = p.relative_to(src)
            if p.name in ("README.md", "rubrics.txt"):
                continue
            zf.write(p, rel.as_posix())
    return buf.getvalue()


STRUCTURE = {
    "root": "your-task/",
    "children": [
        {"name": "task.toml",
         "note": "Manifest. artifacts stays TOP-LEVEL; [verifier].environment_mode = \"separate\". "
                 "Descriptive fields live under [metadata] (Snorkel builds README from them)."},
        {"name": "instruction.md",
         "note": "Goal only: 1-2 paragraphs or <=20 bullets, absolute paths, every output file named, "
                 "no hints, human-written."},
        {"name": "environment/", "dir": True,
         "children": [
             {"name": "Dockerfile",
              "note": "Digest-pinned canonical base + tmux + asciinema (required by the agent runtime). "
                      "pip/uv pinned with ==; apt unpinned; no --platform; never COPY solution/ or tests/."},
             {"name": ".dockerignore", "note": "Excludes solution/, tests/, .git, __pycache__."},
             {"name": "data/", "dir": True,
              "note": "Bundled inputs. environment/ <= 100 MiB total, no file > 50 MiB."},
         ]},
        {"name": "solution/", "dir": True,
         "children": [
             {"name": "solve.sh",
              "note": "Deterministic oracle, human-written, 5+ chained commands, derives the answer, "
                      "no network fetches (no-network mode)."},
         ]},
        {"name": "tests/", "dir": True,
         "children": [
             {"name": "Dockerfile",
              "note": "Separate verifier image. Digest-pinned base; pytest==8.4.1 pytest-json-ctrf==0.3.5 "
                      "baked in; COPY . /tests/; creates artifact parents."},
             {"name": "test.sh",
              "note": "set -uo pipefail (never set -e); pytest --ctrf /logs/verifier/ctrf.json; "
                      "always writes reward.txt (1/0) then exit 0."},
             {"name": "test_outputs.py",
              "note": "Python pytest regardless of task language; informative docstrings; every test asserts; "
                      "golden fixtures/invariants, not brittle string matching."},
         ]},
    ],
}

RULES = [
    ("Verifier isolation", "high",
     "[verifier].environment_mode = \"separate\" + artifacts TOP-LEVEL. Nested artifacts under [verifier] "
     "are silently dropped. Agent can never see the verifier."),
    ("Difficulty is measured", "high",
     "accuracy = mean pass@1 over 5 runs each of GPT-5.6 and Claude Opus 5. "
     "Frontier <20% / Advanced 20-<50% / Core 50-<80% / Base 80-<100%. 100% is rejected; 80-100% (Base) is fine."),
    ("Oracle must pass", "high",
     "stb harbor run -a oracle -p <task> must PASS every time. If the oracle can't finish, the task is broken."),
    ("No cheating", "high",
     "Tests/solution never baked into the agent image; data files not editable; git clones pinned to a commit; "
     "novel (reskin/duplicate rejected via embedding detection)."),
    ("Human-written", "high",
     "instruction.md and solve.sh are screened for AI-generated text."),
    ("Tooling pinned", "high",
     "every FROM digest-pinned; pip==pinned; apt unpinned; verifier deps baked in (no installs at trial time)."),
    ("Tests = semantics", "medium",
     "verify computation/semantics, not appearance; no latency checks; no unseeded randomness; docstrings required."),
    ("Multi-step", "medium",
     "5+ chained terminal commands with intermediate state and error recovery — not a single burst."),
    ("Reserved dirs", "high",
     "never create/chown /tests, /oracle, /solution, /logs/verifier, /logs/artifacts in a Dockerfile."),
    ("Canary strings", "high",
     "no canary markers in any task component (Terminus 3 is a training dataset)."),
]

IDEAS = [
    {"title": "Cognate Drift (debug the Java sound-change table CLI)",
     "category": "Science", "subcategory": "Linguistics",
     "status": "built & verified 127/127, oracle reward 1",
     "mechanism": "Four interacting faults in a Java CLI aggregating historical sound changes: "
                  "Unicode NFC normalization, ordered contextual rewrite rules, missing-cognate filtering, "
                  "deterministic ascending serialization. Golden = 426 transitions / 10 skipped.",
     "why_hard": "faults interact; canonical-equivalent spellings are invisible; spec lives in the JUnit suite."},
    {"title": "ML frontier energy forecast (reference task)",
     "category": "ML", "subcategory": "Training",
     "status": "reference example studied",
     "mechanism": "Train/evaluate an energy forecast model and emit a compliant result artifact the verifier "
                  "checks against golden metrics.",
     "why_hard": "domain-specific output contract; metrics must match within tolerance; no hardcoding."},
    {"title": "Seed: broken recurring-event iCal exporter",
     "category": "Software", "subcategory": "Databases",
     "status": "design seed",
     "mechanism": "Fix a CLI that exports recurring events to RFC 5545 iCal: RRULE generation, DST boundary "
                  "handling, timezone normalization.",
     "why_hard": "format spec (RFC 5545) must be inferred; rule/DTSTART interplay; byte-stable output."},
    {"title": "Seed: Unicode canonical key normalization pipeline",
     "category": "Science", "subcategory": "Linguistics",
     "status": "design seed",
     "mechanism": "Normalize mixed NFC/NFD text corpora into canonical keys and report collisions/statistics.",
     "why_hard": "canonical equivalence is subtle; output must be deterministic across spellings."},
    {"title": "Seed: corrupted git history triage",
     "category": "Software", "subcategory": "Systems",
     "status": "design seed",
     "mechanism": "Given a repo with mangled commits/objects, recover lost state and verify integrity.",
     "why_hard": "requires understanding git internals; multiple valid recoveries; verification via checksums."},
]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            self._serve_static("index.html", "text/html")
        elif path == "/api/structure":
            self._json({"structure": STRUCTURE, "rules": RULES})
        elif path == "/api/ideas":
            self._json({"ideas": IDEAS})
        elif path == "/api/starter.zip":
            self._send(200, build_starter_zip(), "application/zip")
        elif path == "/api/demo-task.zip":
            src = Path("/home/teju/Documents/cognate-drift-cli")
            if src.exists():
                self._send(200, build_task_zip(src), "application/zip")
            else:
                self._json({"ok": False, "error": "demo task not found"}, 404)
        elif path.startswith("/static/"):
            self._serve_static(path[len("/static/"):],
                               "text/css" if path.endswith(".css") else "text/javascript")
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        data = self._body()
        if path == "/api/audit":
            self._json(run_audit(data))
        elif path == "/api/oracle":
            self._json(docker_oracle(data))
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def _serve_static(self, name, ctype):
        target = (STATIC / name).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
            self._send(404, b"not found", "text/plain")
            return
        self._send(200, target.read_bytes(), ctype)


def main():
    host, port = "0.0.0.0", PORT
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Terminus 3 Auditor running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
