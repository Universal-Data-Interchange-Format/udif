"""Generate only synthetic data. No real vault input accepted."""
import json
from pathlib import Path
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import context
import reader

PUBLIC = "projects/orbit/notes.md"
PRIVATE = "projects/other/notes.md"


def fixture(path, first="The night tour will leave from Chicago before dawn. Use the amber lantern.", extra=True, day="18"):
    with ZipFile(path,"w") as z:
        for name,text in [(PUBLIC,first),(PRIVATE,"The night tour will leave from Boston. The backup color is violet.")]:
            if name == PRIVATE and not extra:
                continue
            z.writestr("claude-memory-2026-12-"+day+"/"+name,
                '---\nname: "notes"\ndescription: "Tour plan"\n---\n\n- '+text+'\n')


def demo(folder):
    p = Path(folder)/"demo.zip"
    fixture(p)
    v = context.Vault()
    v.ingest(p,"demo")
    r = next(x["record"] for x in v.review() if x["record"]["source"]["locator"]==PUBLIC)
    v.decide(r["id"],"approve",r["revision"])
    bundle = v.export()
    assert len(bundle["changes"])==1
    assert "violet" not in json.dumps(bundle)
    # Reparse via a client which imports no converter code.
    _,_,docs = reader.apply((None,0,{}),json.loads(json.dumps(bundle)))
    return bundle,docs[r["id"]]["content"]


if __name__=="__main__":
    import sys
    with TemporaryDirectory() as folder:
        bundle,text = demo(folder)
        if sys.argv[1:]==["--text"]:
            print(text)
        else:
            print(json.dumps(bundle,indent=2))
