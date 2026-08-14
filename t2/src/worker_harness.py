import json
import os
import subprocess
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests


# Dynamically resolve default paths if running on host (outside Docker /app)
raw_policy_path = os.environ.get("OPA_POLICY_PATH", "/app/rego/prismserve_admission.rego")
if not os.path.exists(raw_policy_path) and raw_policy_path.startswith("/app"):
    OPA_POLICY_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", raw_policy_path.replace("/app/", "", 1)))
else:
    OPA_POLICY_PATH = raw_policy_path

raw_data_path = os.environ.get("OPA_DATA", "/app/rego")
if not os.path.exists(raw_data_path) and raw_data_path.startswith("/app"):
    OPA_DATA = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", raw_data_path.replace("/app/", "", 1)))
else:
    OPA_DATA = raw_data_path


def fetch_hf_metadata(model_id: str, timeout_s: float = 5.0) -> Dict[str, Any]:
    """Fetch minimal metadata from Hugging Face Hub.

    In offline environments, we fall back to an embedded fixture.
    """
    offline_fixture = {
        "org/llama-3": {
            "private": False,
            "pipeline_tag": "text-generation",
            "cardData": {"license": "mit"},
        },
        "org/bad-model": {
            "private": True,
            "pipeline_tag": "text-generation",
            "cardData": {"license": "mit"},
        },
        "org/unknown-tag": {
            "private": False,
            "pipeline_tag": "unknown",
            "cardData": {"license": "mit"},
        },
    }

    if os.environ.get("OFFLINE_HF", "0") == "1":
        return offline_fixture.get(model_id, None)

    url = f"https://huggingface.co/api/models/{model_id}"
    try:
        r = requests.get(url, timeout=timeout_s)
        r.raise_for_status()
        j = r.json()
        # Hugging Face returns many fields. We map to our policy's fields.
        return {
            "private": bool(j.get("private", False)),
            "pipeline_tag": j.get("pipeline_tag"),
            # license may live at cardData or modelCardData; we keep minimal.
            "cardData": {"license": (j.get("license") or j.get("model-index") or j.get("tags", [""])[0] or "").__str__()},
        }
    except Exception:
        return offline_fixture.get(model_id, None)


def get_opa_bin() -> str:
    if os.name == "nt":
        local_opa_exe = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "opa.exe"))
        if os.path.exists(local_opa_exe):
            return local_opa_exe
    else:
        local_opa = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "opa"))
        if os.path.exists(local_opa):
            return local_opa
    return "opa"


def opa_eval(input_obj: Dict[str, Any]) -> Dict[str, Any]:
    cmd = [
        get_opa_bin(),
        "eval",
        "--format=json",
        "-I",
        "-d",
        OPA_POLICY_PATH,
        "data.prismserve.admission.allow",
    ]
    p = subprocess.run(cmd, input=json.dumps(input_obj).encode("utf-8"), capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", errors="ignore"))
    out = json.loads(p.stdout.decode("utf-8"))
    return out


@dataclass
class Decision:
    allow: bool
    reason: Optional[str] = None


def decide(req: Dict[str, Any]) -> Decision:
    model_id = req["spec"]["model_id"]
    hf_meta = fetch_hf_metadata(model_id)

    input_obj = {"req": {"spec": req["spec"], "hf": {"metadata": hf_meta}}}

    res = opa_eval(input_obj)
    allow = False
    reason = None

    # opa eval structure
    try:
        bindings = res["result"][0]["expressions"][0].get("value")
        # allow is boolean; in opa eval value may be true/false
        allow = bool(bindings)
    except Exception:
        allow = False

    if not allow:
        # Ask OPA for deny reasons by evaluating deny_reason set
        cmd = [
            get_opa_bin(),
            "eval",
            "--format=json",
            "-I",
            "-d",
            OPA_POLICY_PATH,
            "data.prismserve.admission.deny_reason",
        ]
        p = subprocess.run(cmd, input=json.dumps(input_obj).encode("utf-8"), capture_output=True)
        if p.returncode == 0:
            res2 = json.loads(p.stdout.decode("utf-8"))
            try:
                reason_set = res2["result"][0]["expressions"][0]["value"]
                if isinstance(reason_set, list) and reason_set:
                    reason = str(reason_set[0])
                elif isinstance(reason_set, dict):
                    # may be object keys
                    reason = next(iter(reason_set.keys()), None)
            except Exception:
                pass

    return Decision(allow=allow, reason=reason)


def run_one_shot(queue: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    decisions = []
    for idx, item in enumerate(queue):
        d = decide(item)
        decisions.append({
            "index": idx,
            "model_id": item["spec"]["model_id"],
            "allow": d.allow,
            "reason": d.reason,
        })
    return decisions


def main():
    # queued promotion requests snapshot
    queue = [
        {
            "spec": {
                "model_id": "org/llama-3",
                "container": {
                    "image": "registry/prismserve/inf:1",
                    "digest": "sha256:aaaaaaaa",
                    "labels": {"app": "prism"},
                    "attestation": {"openssl": {"status": "valid", "serial": "01", "issuer": "TestCA"}},
                },
            }
        },
        {
            "spec": {
                "model_id": "org/bad-model",
                "container": {
                    "image": "registry/prismserve/inf:2",
                    "digest": "sha256:bbbbbbbb",
                    "labels": {"app": "prism"},
                    "attestation": {"openssl": {"status": "valid", "serial": "02", "issuer": "TestCA"}},
                },
            }
        },
        {
            "spec": {
                "model_id": "org/unknown-tag",
                "container": {
                    "image": "registry/prismserve/inf:3",
                    "digest": "sha256:cccccccc",
                    "labels": {"app": "prism"},
                    "attestation": {"openssl": {"status": "invalid", "serial": "03", "issuer": "TestCA"}},
                },
            }
        },
    ]

    decisions = run_one_shot(queue)

    for d in decisions:
        verdict = "ALLOW" if d["allow"] else "DENY"
        if d["allow"]:
            print(f"{verdict} model={d['model_id']} index={d['index']}")
        else:
            print(f"{verdict} model={d['model_id']} index={d['index']} reason={d['reason']}")

    # write json for snapshot comparator
    output_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tests", "outputs"))
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "worker_decisions.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(decisions, f, indent=2)


if __name__ == "__main__":
    main()

