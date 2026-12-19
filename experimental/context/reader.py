"""Independent standard-library reader for already validated, owner-selected batches."""
import hashlib
import json
import sys


def apply(view, batch):
    if batch["profile"] != "udif-context-experiment/0.2":
        raise ValueError("unsupported profile")
    stream, pos, docs = view
    if stream is not None and stream != batch["stream"]:
        raise ValueError("wrong stream")
    if batch["through"] < pos:
        raise ValueError("stale")
    if batch["base"] is None:
        docs = {}
    elif stream is None or pos != batch["base"]:
        raise ValueError("baseline required")
    else:
        docs = docs.copy()
    for item in batch["changes"]:
        if item["op"] == "put":
            r = item["record"]
            if r["policy"] != dict(use="local-reference",onward=False,execute=False):
                raise ValueError("unknown policy")
            if hashlib.sha256(r["content"].encode()).hexdigest() != r["source"]["content_sha256"]:
                raise ValueError("content mismatch")
            docs[r["id"]] = r
        elif item["op"] in ("withdraw","delete"):
            docs.pop(item["id"],None)
        else:
            raise ValueError("unknown operation")
    return batch["stream"],batch["through"],docs


if __name__ == "__main__":
    view = None,0,{}
    for name in sys.argv[1:]:
        with open(name,encoding="utf-8") as f:
            view = apply(view,json.load(f))
    print(json.dumps({"through":view[1],"available":len(view[2])}))
