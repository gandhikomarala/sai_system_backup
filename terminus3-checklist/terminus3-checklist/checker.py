#!/usr/bin/env python3
"""Terminus 3 Task Checklist Bot.
Validates tasks against ALL submission requirements from the Terminus 3 docs.
No external dependencies.

Usage:
    python3 checker.py <task-folder-path>
"""

import re
import sys
import zipfile
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class CheckResult:
    name: str
    passed: bool
    severity: str  # high, medium, low
    message: str = ""
    file_ref: str = ""


@dataclass
class Checklist:
    results: list = field(default_factory=list)

    def add(self, name, passed, severity, message="", file_ref=""):
        self.results.append(CheckResult(name, bool(passed), severity, message, file_ref))

    @property
    def total(self):
        return len(self.results)

    @property
    def passed_count(self):
        return sum(1 for r in self.results if r.passed)

    @property
    def failed_count(self):
        return sum(1 for r in self.results if not r.passed)

    @property
    def high_failures(self):
        return [r for r in self.results if not r.passed and r.severity == "high"]

    @property
    def medium_failures(self):
        return [r for r in self.results if not r.passed and r.severity == "medium"]


def read_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def parse_toml_simple(text: str) -> dict:
    """Minimal TOML parser sufficient for task.toml."""
    result = {}
    current_section = result

    for line in text.split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        m = re.match(r"^\[([^\]]+)\]$", line)
        if m:
            parts = m.group(1).split(".")
            current_section = result
            for p in parts:
                if p not in current_section:
                    current_section[p] = {}
                current_section = current_section[p]
            continue

        m = re.match(r"^([a-zA-Z_][\w]*)\s*=\s*(.+)$", line)
        if m:
            key = m.group(1)
            val = m.group(2).strip()
            if val.startswith('"') and val.endswith('"'):
                current_section[key] = val[1:-1]
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if inner:
                    current_section[key] = [
                        s.strip().strip('"').strip("'") for s in inner.split(",")
                    ]
                else:
                    current_section[key] = []
            elif val.lower() == "true":
                current_section[key] = True
            elif val.lower() == "false":
                current_section[key] = False
            else:
                try:
                    current_section[key] = int(val)
                except ValueError:
                    try:
                        current_section[key] = float(val)
                    except ValueError:
                        current_section[key] = val
    return result


def load_task_toml(task_dir: Path):
    toml_path = task_dir / "task.toml"
    if not toml_path.exists():
        return None, False
    return parse_toml_simple(read_file(toml_path)), True


def get_dir_size_mb(path: Path) -> float:
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    except Exception:
        pass
    return total / (1024 * 1024)


# ============================================================
# 1. REQUIRED FILES
# ============================================================
def check_required_files(task_dir: Path, cl: Checklist):
    required = {
        "task.toml": "high",
        "instruction.md": "high",
        "environment/Dockerfile": "high",
        "solution/solve.sh": "high",
        "tests/Dockerfile": "high",
        "tests/test.sh": "high",
        "tests/test_outputs.py": "high",
        "README.md": "high",
    }
    for fname, sev in required.items():
        exists = (task_dir / fname).exists()
        cl.add(f"Required file: {fname}", exists, sev,
               "MISSING" if not exists else "Found", fname)

    has_env = (task_dir / "environment").exists()
    cl.add("environment/ exists", has_env, "high", file_ref="environment/")
    if has_env:
        has_df = (task_dir / "environment" / "Dockerfile").exists()
        has_comp = (task_dir / "environment" / "docker-compose.yaml").exists()
        cl.add("environment has Dockerfile (or docker-compose.yaml)",
               has_df or has_comp, "high",
               "Either Dockerfile or docker-compose.yaml required", "environment/")

    # Unnecessary files in parent dir
    for j in ["jobs", "data"]:
        if (task_dir / j).exists():
            cl.add(f"No unnecessary '{j}/' in parent directory", False, "low",
                   "All data belongs under environment/; leftover jobs/ should be removed", j + "/")

    # Folder name token count (CI caps the hyphen-joint count)
    tokens = len(task_dir.name.split("-"))
    cl.add(f"Folder name within max token count ({tokens} tokens)", tokens <= 12, "low",
           "Long slugs are truncated in CLI/log outputs", task_dir.name)


# ============================================================
# 2. TASK.TOML
# ============================================================
def check_task_toml(task_dir, cl: Checklist):
    data, ok = load_task_toml(task_dir)
    if not ok:
        return

    cl.add("task.toml is valid TOML", True, "high", file_ref="task.toml")

    # Terminus 3 canonical layout uses TOP-LEVEL metadata (no [metadata] section).
    # Also accept legacy skeletons that nest under [metadata].
    meta = data.get("metadata", {})

    # name is required (Reviewer Checklist: Task Metadata)
    name = data.get("name", "")
    cl.add("task.toml has top-level 'name'", isinstance(name, str) and bool(name.strip()), "high",
           'Set name = "kebab-case-task-name"', "task.toml")

    # version (Agent Review expects '2.0')
    if "version" in data:
        cl.add("task.toml 'version' = '2.0'", str(data["version"]) == "2.0", "medium",
               "Agent Review expects version = \"2.0\"", "task.toml")

    # Any legacy metadata-section fields carry over to allowed set
    all_meta = {}
    all_meta.update(meta)
    for k, v in data.items():
        if not isinstance(v, dict) and k not in ("artifacts",):
            all_meta.setdefault(k, v)

    loc = data_key_locator(data)

    # --- edition_2 static-check schema (run_static_checks.py --version edition_2) ---
    # Fields the CI REQUIRES under [metadata] (missing => upload rejected):
    req_meta = ["subcategories", "codebase_size", "number_of_milestones",
                "expert_time_estimate_min", "junior_time_estimate_min"]
    for f in req_meta:
        has = f in meta or f in data
        cl.add(f"task.toml has '{f}' (edition_2 required)", has, "high",
               f"Add {f} under [metadata]", "task.toml")

    cbs = meta.get("codebase_size") or data.get("codebase_size")
    if cbs:
        cl.add(f"codebase_size valid ('{cbs}')", str(cbs).lower() in ("minimal", "small", "large"),
               "medium", "Valid: minimal (0-20 files) | small (20+) | large (200+)", "task.toml")

    nmil = meta.get("number_of_milestones") or data.get("number_of_milestones")
    if nmil is not None:
        try:
            cl.add("number_of_milestones is int >= 0", int(nmil) >= 0, "medium",
                   "Integer count; 0 if no milestones", "task.toml")
        except (TypeError, ValueError):
            cl.add("number_of_milestones is int >= 0", False, "medium", file_ref="task.toml")

    for f in ["expert_time_estimate_min", "junior_time_estimate_min"]:
        v = meta.get(f) or data.get(f)
        if v is not None:
            try:
                cl.add(f"{f} is a positive number ({v})", float(v) > 0, "medium",
                       "Value in MINUTES, not hours", "task.toml")
            except (TypeError, ValueError):
                cl.add(f"{f} is a positive number", False, "medium", file_ref="task.toml")

    # category must be one of the edition_2 enum values
    CATEGORIES = ["build-and-dependency-management", "data-processing", "debugging",
                  "games", "machine-learning", "scientific-computing", "security",
                  "software-engineering", "system-administration"]
    cat = loc("category")
    if cat:
        cl.add(f"category valid edition_2 value ('{cat}')",
               cat.lower() in CATEGORIES, "high",
               "Use one of: " + ", ".join(CATEGORIES), "task.toml")

    # required metadata (top-level or [metadata] both accepted)
    for f in ["tags", "languages"]:
        val = loc(f)
        cl.add(f"task.toml has '{f}'", val is not None, "high", file_ref="task.toml")

    # difficulty valid tier (edition_2 enum - CI rejects frontier/advanced/etc)
    diff = loc("difficulty")
    if diff:
        cl.add(f"difficulty is a valid edition_2 value ('{diff}')",
               diff.lower() in ("easy", "hard", "medium", "unknown"), "high",
               "Valid for CI: easy | hard | medium | unknown (frontier/advanced/core/base are REJECTED)",
               "task.toml")

    # tags 3-6
    tags = loc("tags")
    if isinstance(tags, list):
        cl.add(f"tags count ({len(tags)}) is 3-6", 3 <= len(tags) <= 6, "medium",
               file_ref="task.toml")

    # artifacts top-level (not under [verifier])
    verifier = data.get("verifier", {})
    cl.add("artifacts is TOP-LEVEL (not under [verifier])",
           "artifacts" in data and "artifacts" not in verifier, "high",
           "Nested artifacts under [verifier] are silently dropped!", "task.toml")
    artifacts = data.get("artifacts", [])
    if isinstance(artifacts, list):
        cl.add("artifacts is a non-empty, absolute-path list",
               len(artifacts) > 0 and all(isinstance(p, str) and p.startswith("/") for p in artifacts),
               "high", "Declare each path the verifier reads, absolute", "task.toml")

    # [verifier]
    if isinstance(verifier, dict) and verifier:
        cl.add("[verifier] present", True, "high", file_ref="task.toml")
        cl.add("[verifier].environment_mode = 'separate'",
               verifier.get("environment_mode") == "separate", "high", file_ref="task.toml")
        cl.add("[verifier].timeout_sec set", "timeout_sec" in verifier, "high", file_ref="task.toml")
        if "timeout_sec" in verifier:
            cl.add("[verifier].timeout_sec <= 18000", verifier["timeout_sec"] <= 18000, "high", file_ref="task.toml")
    else:
        cl.add("task.toml has [verifier]", False, "high", file_ref="task.toml")

    # [agent]
    agent = data.get("agent", {})
    cl.add("task.toml has [agent]", isinstance(agent, dict) and bool(agent), "high", file_ref="task.toml")
    if isinstance(agent, dict) and agent:
        at = agent.get("timeout_sec", 0)
        cl.add("[agent].timeout_sec between 1 and 1800 (edition_2)", 1 <= at <= 1800, "high",
               "CI rejects >1800: 'agent.timeout_sec must be between 1 and 1800 seconds'", "task.toml")

    # [environment]
    env = data.get("environment", {})
    cl.add("task.toml has [environment]", isinstance(env, dict) and bool(env), "high", file_ref="task.toml")
    if isinstance(env, dict) and env:
        for f in ["build_timeout_sec", "cpus", "memory_mb", "storage_mb"]:
            cl.add(f"[environment].{f} set", f in env, "medium", file_ref="task.toml")
        cl.add("[environment].allow_internet set (edition_2 required)", "allow_internet" in env, "high",
               "Add allow_internet = true/false under [environment]", "task.toml")
        nm = env.get("network_mode", "")
        cl.add(f"[environment].network_mode valid ('{nm}')",
               nm in ("public", "no-network"), "medium",
               "'public' is default unless offline-only task", "task.toml")
        ai = env.get("allow_internet")
        cl.add("network_mode/allow_internet consistent",
               not (nm == "no-network" and ai is True) and not (nm == "public" and ai is False),
               "medium",
               "no-network => allow_internet=false; public => allow_internet=true", "task.toml")

    # multi-container / compose tagging
    compose = task_dir / "environment" / "docker-compose.yaml"
    if compose.exists():
        loc = data_key_locator(data)
        cl.add("custom_docker_compose=true when compose exists", loc("custom_docker_compose") is True, "high",
               "Add custom_docker_compose = true", "task.toml")
        cname = count_services(read_file(compose))
        if len(cname) > 1:
            cl.add("is_multi_container=true for multi-service compose", loc("is_multi_container") is True, "high",
                   "Add is_multi_container = true", "task.toml")


def data_key_locator(data: dict):
    """Return lookup that checks top-level first, then [metadata]."""
    meta = data.get("metadata", {}) or {}

    def loc(key):
        if key in data and not isinstance(data[key], dict):
            return data[key]
        if key in meta:
            return meta[key]
        return None
    return loc


def count_services(content: str) -> list:
    names = []
    for line in content.split("\n"):
        if re.match(r"^\s{2}[a-zA-Z0-9_.-]+:\s*$", line):
            names.append(line.strip().rstrip(":"))
    return names


# ============================================================
# 3. INSTRUCTION.MD
# ============================================================
def check_instruction(task_dir, cl: Checklist):
    path = task_dir / "instruction.md"
    if not path.exists():
        return

    content = read_file(path).strip()
    if not content:
        cl.add("instruction.md has content", False, "high", file_ref="instruction.md")
        return
    cl.add("instruction.md has content", True, "high", file_ref="instruction.md")

    lines = content.split("\n")
    word_count = len(content.split())
    bullet_count = sum(1 for l in lines if re.match(r"^\s*[-*]\s", l.strip()))
    cl.add(f"instruction.md <=20 bullets (has {bullet_count})", bullet_count <= 20, "high", file_ref="instruction.md")
    cl.add(f"instruction.md concise (~{word_count} words)", word_count <= 800, "medium",
           "2 short paragraphs or <=20 bullets", "instruction.md")

    first = lines[0].strip()
    cl.add("instruction.md does not start with a title markdown ('# task-name')",
           not first.startswith("#"), "medium", file_ref="instruction.md")

    cl.add("instruction.md no canary strings", "canary" not in content.lower(), "high",
           "No canary lines (training-data marker)", "instruction.md")

    cl.add("instruction.md uses absolute paths", "/app/" in content, "high",
           "Paths must be absolute, e.g. /app/output.json", "instruction.md")

    cl.add("instruction.md specifies output file/format",
           "output" in content.lower() or ".json" in content or "/app/" in content, "high",
           "The agent must know what to produce and where", "instruction.md")

    # The task name must not appear in instruction.md
    data, ok = load_task_toml(task_dir)
    name = data.get("name", "") if ok else ""
    if name and name.lower() in content.lower():
        cl.add("instruction.md does NOT contain the task name", False, "medium",
               "Remove the task name from instruction.md", "instruction.md")

    # No step-by-step hints / 'you must run' / explicit commands
    hint = re.search(r"(step\s*\d|first (you|run)|now run|click .+|use vim (to|for))", content, re.I)
    cl.add("instruction.md has no step-by-step hints", not hint, "high",
           "Give the what, never the how (hints/commands)", "instruction.md")

    # human tone heuristics
    if re.search(r"(you are an expert|here's how|in this guide)", content, re.I):
        cl.add("instruction.md reads human (no synthetic tone)", False, "medium",
               "Screened for AI-generated text; write it yourself", "instruction.md")


# ============================================================
# 4. ENVIRONMENT/DOCKERFILE
# ============================================================
def check_dockerfile(task_dir, cl: Checklist):
    path = task_dir / "environment" / "Dockerfile"
    if not path.exists():
        return
    content = read_file(path)

    cl.add("Dockerfile installs tmux", "tmux" in content, "high",
           "Agent runtime REQUIRES tmux", "environment/Dockerfile")
    cl.add("Dockerfile installs asciinema", "asciinema" in content, "high",
           "Agent runtime REQUIRES asciinema", "environment/Dockerfile")

    from_images = re.findall(r"^FROM\s+(\S+)", content, re.MULTILINE)
    for img in from_images:
        cl.add(f"FROM digest-pinned: {img[:44]}", "@sha256:" in img, "high",
               "Every FROM needs @sha256:<digest>", "environment/Dockerfile")
        if ":latest" in img:
            cl.add(f"No 'latest' floating tag: {img[:30]}", False, "high", file_ref="environment/Dockerfile")

    cl.add("Dockerfile no '--platform' pin", "--platform" not in content, "medium",
           "Keep tasks portable across architectures", "environment/Dockerfile")

    for d in ["solution", "tests"]:
        bad = re.search(r"\bCOPY\s+(\./)?%s(/?|\s|$)" % d, content)
        cl.add(f"Dockerfile does not COPY {d}/", not bad, "high",
               "Answers/tests must never be baked into the agent image", "environment/Dockerfile")

    for f in ["--privileged", "SYS_ADMIN", "NET_ADMIN", "SYS_MODULE", "docker.sock"]:
        cl.add(f"Dockerfile no {f}", f not in content, "high", file_ref="environment/Dockerfile")

    # dependency pinning: pip must be == the pinned (unless -r lockfile)
    unpinned = []
    for line in content.split("\n"):
        if re.search(r"\b(pip\s+install|uv\s+pip\s+install)\b", line):
            if "-r " in line or "--requirement" in line or "requirements" in line:
                continue
            pkgs = line
            if "==" not in pkgs:
                unpinned.append(line.strip()[:90])
    cl.add("pip installs are version-pinned (==)", not unpinned, "medium",
           "Unpinned: " + "; ".join(unpinned) if unpinned else "", "environment/Dockerfile")

    if "apt-get" in content:
        cl.add("apt uses single transaction w/ --no-install-recommends",
               "--no-install-recommends" in content, "medium", file_ref="environment/Dockerfile")
        cl.add("apt cleans /var/lib/apt/lists/* in same layer",
               "/var/lib/apt/lists/*" in content or "apt clean" in content or "rm -rf /var/lib/apt" in content, "low",
               "rm -rf /var/lib/apt/lists/* in the same RUN", "environment/Dockerfile")

    cl.add("Dockerfile no 'apt-get upgrade'", "apt-get upgrade" not in content, "medium", file_ref="environment/Dockerfile")

    cl.add("Dockerfile has WORKDIR", "WORKDIR" in content, "medium", file_ref="environment/Dockerfile")

    cl.add("Dockerfile avoids 'COPY .' everywhere", not re.search(r"\bCOPY\s+\.\s", content), "medium",
           "It copies solution/ & tests/ too - copy specific dirs", "environment/Dockerfile")

    for s in ["CLAUDE.md", "skills.md", "AGENTS.md", ".cursor"]:
        if s in content:
            cl.add(f"No AI scaffold '{s}' in Dockerfile", False, "high", file_ref="environment/Dockerfile")

    # heredoc source embedding
    cl.add("Dockerfile avoids heredoc (<<EOF) source", "<<" not in content, "low",
           "Prefer COPY real files", "environment/Dockerfile")

    for res in ["/tests", "/oracle", "/logs/verifier", "/logs/artifacts", "/solution"]:
        if re.search(r"mkdir[^\n]*" + re.escape(res), content) or \
           re.search(r"RUN[^\n]*" + re.escape(res), content):
            cl.add(f"Dockerfile does not create reserved dir {res}", False, "high",
                   "Harbor+verifier reserves these mounts", "environment/Dockerfile")

    # build context size + big files
    sizemb = get_dir_size_mb(path.parent)
    cl.add(f"environment/ build context <=100 MiB ({sizemb:.1f} MiB)", sizemb <= 100.0, "high", file_ref="environment/")
    big = [f.name for f in path.parent.rglob("*")
           if f.is_file() and f.stat().st_size > 50 * 1024 * 1024]
    cl.add("no single file >50 MiB", not big, "high", "Over 50 MiB: "+", ".join(big), "environment/")

    di = path.parent / ".dockerignore"
    cl.add("environment/.dockerignore exists", di.exists(), "low", file_ref=".dockerignore")
    if di.exists():
        di_c = read_file(di)
        # Only require exclusions that are relevant to this task's stack
        relevant = ["solution/", "tests/", ".git", "__pycache__"]
        if (task_dir / "environment" / "package.json").exists() or (task_dir / "environment" / "node_modules").exists():
            relevant += ["node_modules"]
        if list(path.parent.rglob("*.py")) or (task_dir / "environment" / "requirements.txt").exists():
            relevant += ["*.pyc", ".pytest_cache"]
        if (path.parent / ".env").exists():
            relevant += [".env"]  # secret - must be excluded
        for pat in relevant:
            cl.add(f".dockerignore excludes {pat}", pat in di_c or pat.rstrip("/") in di_c,
                   "medium", file_ref=".dockerignore")

    # canonical / justified base image
    canonical = ["python:", "node:", "golang:", "rust:", "eclipse-temurin:", "gcc:",
                 "ruby:", "maven:", "debian:", "ubuntu:"]
    for img in from_images:
        if any(c in img.lower() for c in canonical):
            cl.add(f"Canonical base image: {img[:34]}", True, "medium", file_ref="environment/Dockerfile")
        else:
            just = re.search(r"#\s*(non-canonical|justif|reason)", content, re.I)
            cl.add(f"Non-canonical base justified: {img[:34]}", bool(just), "high",
                   "Add a justification comment or README note", "environment/Dockerfile")

    # bare nproc
    cl.add("Dockerfile no bare 'nproc'", "nproc" not in content and "NPROC" not in content, "low",
           "nproc reports host CPU count, not the container limit", "environment/Dockerfile")

    # git clone must be pinned to a commit (anti-cheating)
    for line in content.split("\n"):
        if "git clone" in line:
            pinned = re.search(r"checkout\s|\s@[0-9a-f]{7,}|--branch\s", line)
            cl.add("git clone pinned to a commit/branch", bool(pinned), "medium",
                   "Pin the commit so the agent can't read newer commits with answers",
                   "environment/Dockerfile")
            break

    # curl/wget downloads at build time must be version-pinned + checksum-verified
    for dl in ["curl ", "wget "]:
        if dl in content:
            pinned = ("@sha256" in content or "sha256sum" in content
                      or "SHASUM" in content or "VERSION=" in content)
            cl.add(f"Dockerfile download is pinned/checksum-verified ({dl.strip()})", pinned,
                   "medium",
                   "Only build-time, version-pinned downloads are acceptable - avoid runtime fetch",
                   "environment/Dockerfile")


# ============================================================
# 5. TESTS/
# ============================================================
def check_tests(task_dir, cl):
    to = task_dir / "tests" / "test_outputs.py"
    ts = task_dir / "tests" / "test.sh"
    td = task_dir / "tests" / "Dockerfile"
    data, _ = load_task_toml(task_dir)
    artifacts = data.get("artifacts", []) if data else []
    instruction = read_file(task_dir / "instruction.md").lower()

    if to.exists():
        c = read_file(to)
        funcs = re.findall(r"def\s+(test_\w+)", c)
        cl.add(f"test_outputs.py has tests ({len(funcs)})", len(funcs) > 0, "high", file_ref="tests/test_outputs.py")
        cl.add("test_outputs.py uses pytest style", "pytest" in c or "assert " in c, "high", file_ref="tests/test_outputs.py")

        missing_doc = 0
        for m in re.finditer(r"def\s+(test_\w+)\s*\([^)]*\):\s*\n\s*", c):
            rest = c[m.end():m.end() + 300]
            stripped = rest.lstrip("\n")
            if not (stripped.startswith('"""') or stripped.startswith("'''")):
                missing_doc += 1
        cl.add("all test functions have docstrings", missing_doc == 0, "medium",
               f"{missing_doc} without docstring; CI blocks these", "tests/test_outputs.py")

        cl.add("no latency/performance assertions", not re.search(r"\b(latency|p50|p95|p99|response_time|time\.time)\b", c, re.I), "medium",
               "Performance tests are hardware-flaky", "tests/test_outputs.py")

        brittle = re.findall(r"assert\s+[^\n]*==\s*[u'\"][^'\"]{12,}", c)
        cl.add("no brittle exact-string assertion", not brittle, "medium",
               "Prefer content/key checks over == to full strings", "tests/test_outputs.py")

        impl = re.findall(r"open\(\s*[\"'][^\"']+\.py[\"']\)", c)
        cl.add("tests verify behavior, not source grep", not impl, "medium",
               "Don't parse source code - run it", "tests/test_outputs.py")

        cl.add("no order-dependent global state", not re.search(r"\bglobal\s+\w+", c), "low",
               "Each test should be self-contained", "tests/test_outputs.py")

        # IDENTICAL oracle+agent testing (banned conditional logic)
        if re.search(r"EVAL_IS_ORACLE|\bORACLE\b|os\.getenv.*ORACLE|/oracle[\"']", c):
            cl.add("tests run IDENTICALLY for oracle and agent", False, "high",
                   "No oracle/agent conditional branches in tests/", "tests/test_outputs.py")

        # every path the tests read/output should be mentioned in instruction.md
        pathed = set(re.findall(r"[\"'](/[a-zA-Z0-9_./-]+\.(?:json|csv|log|db|sql|toml|txt|ndjson|parquet))[\"']", c))
        uncovered = [p for p in pathed if p.lower() not in instruction and not p.startswith(("/tests", "/logs", "/var", "/usr"))]
        cl.add("test-read paths are described in instruction.md", not uncovered, "medium",
               "Mention in instruction.md: " + ", ".join(uncovered) if uncovered else "", "tests/test_outputs.py")

        # reimplementing the solution inside tests is risk
        if re.search(r"def\s+(compute_expected|derive_expected|full_expected|build_solution)", c):
            cl.add("tests/ has no end-to-end solution reimplementation", False, "medium",
                   "Golden fixtures/approved or run the agent program", "tests/test_outputs.py")

    if ts.exists():
        c = read_file(ts)
        cl.add("test.sh writes /logs/verifier/reward.txt", "reward.txt" in c, "high", file_ref="tests/test.sh")
        cl.add("test.sh writes 1 on pass & 0 on fail",
               bool(re.search(r"echo\s+1\s*>", c)) and bool(re.search(r"echo\s+0\s*>", c)),
               "high", "Never exit before writing reward (RewardNotFoundError)", "tests/test.sh")
        # early-exit pattern: an 'exit' line BEFORE the reward write
        write_lines = [i for i, l in enumerate(c.split("\n")) if "> /logs/verifier/reward" in l]
        exit_lines = [i for i, l in enumerate(c.split("\n")) if re.search(r"\bexit\b", l)]
        early_exit = any(ei < wi for ei in exit_lines for wi in write_lines)
        cl.add("test.sh never exits before writing reward", not early_exit, "high",
               "do not 'exit' before the reward block", "tests/test.sh")

        for cmd in ["pip install", "apt-get install", "npm install", "wget", "uvx ", "git clone"]:
            if cmd in c:
                cl.add(f"test.sh does not install/fetch at runtime ({cmd})", False, "high",
                       "Bake verifier deps into tests/Dockerfile", "tests/test.sh")
                break

        cl.add("test.sh runs pytest", "pytest" in c, "high",
               "pytest -m python -m pytest ... ; do not delegate to other frameworks", "tests/test.sh")
        cl.add("test.sh has shebang", c.startswith("#!/"), "medium", file_ref="tests/test.sh")
        cl.add("test.sh uses --ctrf structured report", "--ctrf" in c, "low",
               "python -m pytest --ctrf /logs/verifier/ctrf.json", "tests/test.sh")

        if "TEST_DIR" in c:
            cl.add("test.sh defaults TEST_DIR", "${TEST_DIR:-" in c or 'TEST_DIR="/tests"' in c, "medium",
                   "Use ${TEST_DIR:-/tests}", "tests/test.sh")

    if td.exists():
        c = read_file(td)
        for img in re.findall(r"^FROM\s+(\S+)", c, re.MULTILINE):
            cl.add(f"tests/Dockerfile FROM digest-pinned: {img[:44]}", "@sha256:" in img, "high", file_ref="/tests/Dockerfile")
        cl.add("tests/Dockerfile installs pytest", "pytest" in c, "high",
               "Verifier tooling must be baked in - not installed at trial time", "tests/Dockerfile")
        cl.add("tests/Dockerfile pins verifier deps (==)", "==" in c, "medium", file_ref="tests/Dockerfile")
        for art in artifacts:
            parent = str(Path(art).parent)
            cl.add(f"verifier image creates parent for artifact {art}",
                   f"mkdir -p {parent}" in c or f"WORKDIR {parent}" in c, "high",
                   "Artifact landing dir must exist in verifier image", "tests/Dockerfile")


# ============================================================
# 6. SOLUTION/
# ============================================================
def check_solution(task_dir, cl):
    sp = task_dir / "solution" / "solve.sh"
    if not sp.exists():
        return
    c = read_file(sp)

    cl.add("solve.sh has shebang", c.startswith("#!/"), "medium", file_ref="solution/solve.sh")
    cl.add("solve.sh deterministic (seeded / no unseeded random)",
           "seed(" in c or "random" not in c, "low", file_ref="solution/solve.sh")
    cl.add("solve.sh has set -e error handling", "set -e" in c, "low", file_ref="solution/solve.sh")

    lines = [l.strip() for l in c.splitlines() if l.strip() and not l.strip().startswith("#")]
    echo_only = bool(lines) and all(l.startswith("echo ") or l.startswith("printf ") for l in lines[:5])
    cl.add("solve.sh derives answer (not hardcoded echo)", not echo_only, "medium",
           "Solution must demonstrate the process", "solution/solve.sh")

    # network mode match
    data, _ = load_task_toml(task_dir)
    nm = (data.get("environment", {}).get("network_mode", "") if data else "") or ""
    net_uses = [x for x in ["curl ", "wget ", "pip install", "npm install", "git clone"] if x in c]
    if nm == "no-network" and net_uses:
        cl.add("solve.sh uses no network (no-network mode)", False, "high",
               "Remove: " + ", ".join(net_uses), "solution/solve.sh")
    elif net_uses:
        cl.add("solve.sh avoids network fetches", False, "medium",
               "Store data in environment/ instead of downloading", "solution/solve.sh")
    else:
        cl.add("solve.sh no network fetches", True, "medium", file_ref="solution/solve.sh")


# ============================================================
# 7. ENVIRONMENT FILES  (compose, hidden hints, scaffold files)
# ============================================================
def check_environment_files(task_dir, cl):
    env = task_dir / "environment"
    if not env.exists():
        return

    for s in ["CLAUDE.md", "skills.md", "AGENTS.md", ".cursor", ".cursorrules"]:
        if list(env.rglob(s)):
            cl.add(f"No AI scaffold '{s}' in environment/", False, "high",
                   "Scaffolding files = authenticity concern", "environment/")

    for f in env.rglob("*.md"):
        c = read_file(f)
        if re.search(r"step\s*1\b", c, re.I) and re.search(r"step\s*2\b", c, re.I):
            cl.add(f"Env spec {f.name} has no step-by-step", False, "high",
                   "Specs must define requirements, not solution steps", f"{f.name}")
        if re.search(r"(the solution is|the answer is|how to solve)", c, re.I):
            cl.add(f"Env spec {f.name} has no solution hints", False, "high", file_ref=f.name)

    for junk in [".git", "__pycache__", "node_modules", ".env"]:
        found = list(env.rglob(junk))
        if found:
            cl.add(f"No '{junk}' in environment/", False, "medium", file_ref="environment/")

    compose = env / "docker-compose.yaml"
    if compose.exists():
        c = read_file(compose)
        for img in re.findall(r"image:\s*(\S+)", c):
            cl.add(f"compose image digest-pinned: {img[:40]}", "@sha256:" in img, "high",
                   "image: must be @sha256-pinned", "environment/docker-compose.yaml")
        host_mounts = re.findall(r"-\s*((?:\./|\.\./)[^\s]*):", c)
        cl.add("compose has no host bind mounts", not host_mounts, "high",
               "Bind mounts not allowed; share via named volumes",
               "environment/docker-compose.yaml")
        for res in ["/oracle", "/tests", "/solution", "/logs/verifier", "/logs/artifacts"]:
            if res in c:
                cl.add(f"compose does not remap reserved mount {res}", False, "high",
                       "Mounting Harbor-reserved paths conflicts", "environment/docker-compose.yaml")
        cl.add("compose no privileged/SYS_ADMIN", "privileged" not in c and "SYS_ADMIN" not in c, "high", file_ref="environment/docker-compose.yaml")
        for ctx in re.findall(r"(?:context|build):\s*([\"']?[^\"'\s]+)", c):
            if ".." in ctx:
                cl.add("compose build context stays inside environment/", False, "high",
                       "Using ../ pulls content from outside task", "environment/docker-compose.yaml")

    for d in ["solution", "tests"]:
        if (env / d).exists():
            cl.add(f"environment/ does not contain {d}/", False, "high", file_ref="environment/")


# ============================================================
# 8. RUBRICS (only if present locally; usually added at packaging)
# ============================================================
def check_rubrics(task_dir, cl):
    r = task_dir / "rubrics.txt"
    if not r.exists():
        return
    c = read_file(r)
    lines = [l.strip() for l in c.split("\n") if l.strip()]
    if not lines:
        cl.add("rubrics.txt non-empty", False, "high", file_ref="rubrics.txt")
        return
    cl.add("rubrics.txt non-empty", True, "high", file_ref="rubrics.txt")

    bad = []
    scores = []
    for l in lines:
        m = re.match(r"^(Agent .+), ([+-]?\d+)$", l)
        if not m:
            bad.append(l[:60])
        else:
            scores.append(int(m.group(2)))

    cl.add("rubric each line starts 'Agent...' and ends ', N'", not bad, "high",
           "Bad lines: " + "; ".join(bad[:3]) if bad else "", "rubrics.txt")

    invalid = [s for s in scores if s not in (1, -1, 2, -2, 3, -3, 5, -5)]
    cl.add("rubric scores only +/-1,2,3,5", not invalid, "high",
           "Invalid scores: " + str(list(set(invalid))) if invalid else "", "rubrics.txt")

    # positive scores must carry an explicit '+' (e.g. +3, not 3)
    unsigned = [m.group(2) for l in lines
                for m in [re.match(r"^(Agent .+), ([+-]?\d+)$", l)] if m and int(m.group(2)) > 0
                and not m.group(2).startswith("+")]
    cl.add("positive rubric scores carry explicit '+' (e.g. +3)", not unsigned, "high",
           "Unsigned positives: " + ", ".join(unsigned[:5]) if unsigned else "",
           "rubrics.txt")

    cl.add("rubric has at least one negative criterion", any(s < 0 for s in scores), "medium", file_ref="rubrics.txt")
    cl.add("rubric max cumulative 10-40 points", 10 <= sum(s for s in scores if s > 0) <= 40, "low",
           f"sum of positives: {sum(s for s in scores if s > 0)}", "rubrics.txt")

    for l in lines:
        if re.search(r"does not (access|fail|use|run)", l, re.I):
            cl.add("rubric criteria phrased positively", False, "medium",
                   "Rephrase: 'Agent does X, -1' not 'Agent does NOT do X, +1'", "rubrics.txt")


# ============================================================
# 9. ZIP STRUCTURE (wrapper-folder detection)
# ============================================================
def check_zip_structure(task_path, cl: Checklist):
    if task_path.is_file() and task_path.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(task_path) as zf:
                names = zf.namelist()
        except zipfile.BadZipFile:
            cl.add("Zip file is valid", False, "high", "Not a valid zip archive", task_path.name)
            return

        req_root = ["task.toml", "instruction.md", "environment/Dockerfile",
                    "solution/solve.sh", "tests/test.sh", "tests/test_outputs.py", "README.md"]
        missing = [r for r in req_root if r not in names]
        cl.add("zip root contains required files (no wrapper folder)", not missing, "high",
               "Missing at root: " + ", ".join(missing) if missing else "",
               task_path.name)

        top_level = sorted({n.split("/", 1)[0] for n in names if "/" in n})
        wrappers = [t for t in top_level
                    if t not in ("environment", "solution", "tests")
                    and not t.endswith("/")]
        cl.add("zip has no enclosing/wrapper folder", not wrappers, "high",
               "Zip the files INSIDE the task folder: " + ", ".join(wrappers) if wrappers else "",
               task_path.name)

        has_rubrics = any(n.endswith("rubrics.txt") for n in names)
        cl.add("zip does not contain rubrics.txt", not has_rubrics, "medium",
               "Rubric is authored in the platform UI; drop rubrics.txt", task_path.name)

        caches = sorted({n for n in names
                         if "__pycache__" in n or ".pytest_cache" in n or ".git/" in n})
        cl.add("zip has no __pycache__/.pytest_cache/.git", not caches, "low",
               "Remove: " + ", ".join(caches[:3]) if caches else "", task_path.name)
    else:
        # Folder mode: detect the same bug before zipping
        subdirs = [p for p in task_path.iterdir() if p.is_dir()] if task_path.is_dir() else []
        nested = [s for s in subdirs if (s / "task.toml").exists()]
        if nested and not (task_path / "task.toml").exists():
            cl.add("task files at task root (not inside a wrapper folder)", False, "high",
                   f"Files are nested under {nested[0].name}/ - zip the INNER contents",
                   task_path.name)
        elif not (task_path / "task.toml").exists():
            cl.add("task.toml exists", False, "high", file_ref="task.toml")


# ============================================================
# MANUAL CHECKS (cannot be automated)
# ============================================================
MANUAL = [
    ("Novelty check", "Run the embedding duplicate-detection; a reskin of TB2/TB3/Edition1 is rejected."),
    ("Difficulty measured", "stb harbor run -m @openai/gpt-5.5 -p <task> -k 5 and @anthropic/claude-opus-4-8 -k 5; typical accuracy -> easy/hard/medium/unknown (the only values the CI accepts)."),
    ("Prompt is human-written", "instruction.md & solve.sh are screened for AI-generated text - write them yourself."),
    ("Oracle must pass", "stb harbor run -a oracle -p <task-folder> must PASS on every run (run at least 3x)."),
    ("Min 5 agent steps", "Task must require 5+ chained commands with intermediate state, not a single burst."),
    ("No GPU / fits limits", "Oracle runs within ~2 cores, ~8 GB RAM, ~10 GB storage."),
    ("Rubric authored in platform", "Generate + edit rubric in Terminus-3-Prod UI; keep 'Send to reviewer' unchecked before finalizing."),
]


def run_checklist(task_dir_path: str) -> Checklist:
    task_dir = Path(task_dir_path).resolve()
    cl = Checklist()
    if not task_dir.exists():
        cl.add("Task directory exists", False, "high", f"Path not found: {task_dir}")
        return cl

    check_zip_structure(task_dir, cl)
    if task_dir.is_file() and task_dir.suffix.lower() == ".zip":
        return cl

    check_required_files(task_dir, cl)
    check_task_toml(task_dir, cl)
    check_instruction(task_dir, cl)
    check_dockerfile(task_dir, cl)
    check_tests(task_dir, cl)
    check_solution(task_dir, cl)
    check_environment_files(task_dir, cl)
    check_rubrics(task_dir, cl)

    return cl


def print_report(cl: Checklist, task_name: str):
    print()
    print("=" * 72)
    print(f"  TERMINUS 3 CHECKLIST: {task_name}")
    print("=" * 72)
    if cl.total:
        pct = 100 * cl.passed_count // cl.total
        print(f"\n  SCORE: {cl.passed_count}/{cl.total} ({pct}%)\n")
    else:
        print("No checks ran.\n")

    # Failures grouped with high first
    fails = sorted([r for r in cl.results if not r.passed], key=lambda r: {"high":0,"medium":1,"low":2}[r.severity])
    if fails:
        print(f"  WHAT TO FIX ({len(fails)}):")
        print("  " + "-" * 68)
        for r in fails:
            tag = {"high": "!! ", "medium": "!  ", "low": "   "}[r.severity]
            print(f"  {tag}{r.name}")
            if r.message:
                print(f"        -> {r.message}")
            if r.file_ref:
                print(f"        ({r.file_ref})")

    print("\n  MANUAL / NON-AUTOMATABLE:")
    for t, d in MANUAL:
        print(f"    - {t}: {d}")

    print()
    print("=" * 72)
    fh = cl.high_failures
    if not fh and cl.medium_failures:
        print("  VERDICT: MEDIUM items to fix, then ready")
    elif not fh:
        print("  VERDICT: READY TO SUBMIT")
    else:
        print(f"  VERDICT: FIX {len(fh)} HIGH-SEVERITY ISSUES FIRST")
    print("=" * 72)
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 checker.py <task-folder-or-zip-path>")
        print("Example: python3 checker.py /home/teju/snorkel-task")
        print("         python3 checker.py /home/teju/snorkel-task.zip")
        sys.exit(1)
    task_path = " ".join(sys.argv[1:])
    task_name = Path(task_path).name
    cl = run_checklist(task_path)
    print_report(cl, task_name)