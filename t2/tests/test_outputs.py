import json
import os
import sys


def main():
    expected_path = os.path.join(os.path.dirname(__file__), "outputs", "expected_worker_decisions.json")
    actual_path = os.path.join(os.path.dirname(__file__), "outputs", "worker_decisions.json")

    with open(expected_path, "r", encoding="utf-8") as f:
        expected = json.load(f)

    with open(actual_path, "r", encoding="utf-8") as f:
        actual = json.load(f)

    if expected != actual:
        print("Mismatch between expected and actual decisions")
        print("Expected:")
        print(json.dumps(expected, indent=2))
        print("Actual:")
        print(json.dumps(actual, indent=2))
        sys.exit(1)

    print("OK snapshot matched")


if __name__ == "__main__":
    main()

