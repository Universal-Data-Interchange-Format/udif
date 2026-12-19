"""Optional offline compatibility experiment with a trusted local UDIF checkout."""
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import context
import demo


def main(root):
    mod = importlib.util.spec_from_file_location("upstream",root/"validator"/"validate.py")
    upstream = importlib.util.module_from_spec(mod)
    mod.loader.exec_module(upstream)
    s = json.loads((root/"spec"/"schema"/"udif.schema.json").read_text())
    assert upstream.HAS_JSONSCHEMA
    legacy = {"@type":"Example.MemoryVault","@version":"2.0","user":{},"memory":{},"metadata":{}}
    assert len(list(context.Draft7Validator(s).iter_errors(legacy))) == 4
    with TemporaryDirectory() as t:
        b,_ = demo.demo(t)
        doc = context.carrier(b,capture_consent=True)
        path = Path(t)/"local.udif.json"
        path.write_text(json.dumps(doc))
        r = upstream.validate_file(str(path),s)
        assert r["valid"] and not r["warnings"]
        print("PASS • 2.0 carrier valid with no warnings")
        b["changes"][0]["record"]["content"] += "modified"
        path.write_text(json.dumps(doc))
        r = upstream.validate_file(str(path),s)
        print("Modified carrier • upstream valid =",r["valid"],"warnings =",r["warnings"])
        try:
            context.validate(b)
        except ValueError:
            print("PASS • strict profile rejects changed content")
        else:
            raise AssertionError("bad checksum accepted")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
