"""Synthetic-only grounded continuation. Supply a trusted local stdin/stdout worker."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from adapter import Adapter
from demo import fixture, PUBLIC
from replica import Replica


def run(worker, assets):
    with tempfile.TemporaryDirectory() as folder:
        zip_path = Path(folder)/"test.zip"
        source = Adapter()
        path = Path(folder)/"client.db"
        client = Replica(path)
        cursor = None
        allowed = set()
        for name, animal in [("Max", "cat"), ("Bob", "dog")]:
            prompt = f"Once upon a time there was a {animal} named {name}"
            fixture(zip_path, prompt)
            source.ingest(zip_path, "example")
            states = list(source.review())
            r = next(i["record"] for i in states if i["current"]
                     and i["record"]["source"]["locator"] == PUBLIC)
            other = next(i["record"]["id"] for i in states
                         if i["record"]["source"]["locator"] != PUBLIC)
            key = r["id"]
            allowed.add(key)
            source.decide(key, "approve", r["revision"])
            batch = source.export(cursor)
            raw = json.dumps(batch)
            assert "Boston" not in raw and other not in raw
            cursor = client.apply(raw)
            assert not client.retrieve(other, {other})
            assert not client.retrieve(key, set())
            note = client.retrieve(key, allowed)
            assert note["source"]["provider"] == "Claude"
            assert note["source"]["locator"] == PUBLIC
            passage = note["content"].splitlines()[-1].removeprefix("- ")
            if passage != prompt:
                raise ValueError("synthetic prompt mismatch")
            result = subprocess.run([str(worker)], cwd=assets, input=passage,
                                    text=True, capture_output=True, check=True, timeout=30)
            answer = result.stdout.removeprefix(passage)
            if name not in answer or len(answer) < 10:
                raise ValueError("continuation did not reuse the selected character")
            print(name, answer[:65])
            source.decide(key,"withdraw")
            cursor = client.apply(json.dumps(source.export(cursor)))
            client.db.close()
            client = Replica(path)
            assert client.retrieve(key, allowed) is None
            try:
                client.apply(raw)
            except ValueError:
                pass
            else:
                raise AssertionError("replayed a withdrawn record")
        client.db.close()
        source.db.close()
        print("PASS: updated generation, withheld neighbor, restart and withdrawal")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
