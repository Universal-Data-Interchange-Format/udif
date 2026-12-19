"""Run only pinned synthetic vectors through a local trusted Node verifier."""
import json
from pathlib import Path
import subprocess

from context import require
from exchange import Reader
from vectors import BINDING, KEY, PATH


def main():
    folder = Path(__file__).resolve().parent
    result = subprocess.run(["node", "detached.js", "--receipts"], cwd=folder,
                            check=True, timeout=20, capture_output=True)
    receipts = json.loads(result.stdout)
    cases = json.loads(PATH.read_bytes())
    require(len(receipts) == len(cases) == 7)
    reader = Reader(":memory:", BINDING)
    pos = (0, None)
    try:
        for digest, case in zip(receipts, cases):
            # A trusted fixture, never a digest supplied by an arbitrary transport.
            require(digest == case["sha256"])
            pos = reader.apply(case["utf8"].encode(), authenticated_digest=digest, anchor=pos)
            note = reader.read(KEY, anchor=pos, recipient=BINDING[1],
                               purpose="local-reference", now=1900000000,
                               authorize=lambda binding, key, *_: binding == BINDING and key == KEY)
            require((note or {}).get("revision") == case["visible"])
        print("PASS: authenticated fixture receipts and seven visibility decisions")
    finally:
        reader.db.close()


if __name__ == "__main__":
    main()
