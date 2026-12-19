"""Local owner adapter. Caller retains immutable input files outside this package."""
from collections import Counter
import json
from pathlib import Path
import re
import stat
import unicodedata
from zipfile import ZipFile, is_zipfile

from context import Vault, digest, parse, require, unique, validate

VERSION = "udif-context-experiment/0.2"
LIMIT = 512 * 1024**2
PARTS = {
    "conversations", "projects", "memories", "light_metadata", "reflections",
    "design_chats", "frames", "artifact_data", "claude_code_cloud"
}


def inspect_manifest(path):
    path = Path(path)
    require(path.stat().st_size <= 1024**2)
    obj = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(obj["version"] == "1.0" and len(obj["data_files"]) == obj["total_files"])
    out = []
    for f in obj["data_files"]:
        require(f["category"] in PARTS and type(f["part"]) is int and f["part"] >= 0)
        pair = f["category"], f["part"]
        require(pair not in out)
        out.append(pair)
    return out  # URLs and instruction fields never returned or followed


def _members(path):
    p = Path(path)
    require(not p.is_symlink() and p.is_file() and p.stat().st_size <= LIMIT)
    if not is_zipfile(p):
        require(p.suffix == ".json")
        yield p.name, p.read_bytes()
        return
    with ZipFile(p) as archive:
        require(0 < len(archive.filelist) <= 4096)
        require(sum(i.file_size for i in archive.filelist) <= LIMIT)
        seen = set()
        for i in archive.filelist:
            n = i.filename
            require(i.orig_filename == n and not (i.flag_bits & 1))
            require(stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG))
            require(i.compress_type in (0, 8) and n.endswith(".json"))
            require("\\" not in n and ":" not in n and all(ord(c) >= 32 for c in n))
            require(all(t not in ("", ".", "..") for t in n.split("/")))
            key = unicodedata.normalize("NFC", n).casefold()
            require(key not in seen)
            seen.add(key)
            yield n, archive.read(i)


def _objects(category, obj, member):
    if category == "conversations":
        require(isinstance(obj, list))
        for chat in obj:
            require(isinstance(chat.get("chat_messages"), list))
            seen = set()
            for msg in chat["chat_messages"]:
                require(isinstance(msg["uuid"], str) and msg["uuid"] and msg["uuid"] not in seen)
                seen.add(msg["uuid"])
            yield "conversation", chat["uuid"], chat
    elif category in ("projects", "design_chats"):
        require(isinstance(obj["docs" if category == "projects" else "messages"], list))
        yield ("project" if category == "projects" else "account-evidence"), obj["uuid"], obj
    elif category == "memories":
        require(isinstance(obj["memory_files"], list))
        meta = {k: v for k,v in obj.items() if k != "memory_files"}
        yield "account-evidence", "summaries", meta
        for f in obj["memory_files"]:
            require(isinstance(f["content"], str) and isinstance(f["path"], str))
            yield "memory", "files/" + f["path"].lstrip("/"), f
    else:
        fields = {"reflections": "reflections", "frames": "artifacts",
                  "artifact_data": "documents", "claude_code_cloud": "claude_code_cloud"}
        if category == "light_metadata":
            require((isinstance(obj, dict) and "login_events" in obj) or
                    (isinstance(obj, list) and all("uuid" in u and "email_address" in u for u in obj)))
        else:
            require(isinstance(obj, dict) and isinstance(obj.get(fields[category]), list))
        yield "account-evidence", member, {"payload": obj}


def entries(parts):
    """Explicit (category, local ZIP or JSON path) pairs. No automatic file discovery."""
    seen = set()
    for category, file in parts:
        require(category in PARTS)
        for member, data in _members(file):
            h = digest(data)
            obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
            for kind, name, payload in _objects(category, obj, member):
                require(isinstance(name, str) and name)
                loc = "account/" + category + "/" + name
                require(all(t not in ("", ".", "..") for t in loc.split("/")))
                normalized = unicodedata.normalize("NFC", loc).casefold()
                require(normalized not in seen)
                seen.add(normalized)
                value = json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                   separators=(",", ":"), allow_nan=False)
                yield loc, value, h, kind, True


def inspect_account(parts):
    return dict(Counter(item[3] for item in entries(parts)))


def inspect_memory(path):
    _, files = parse(path)
    return dict(Counter(name.split("/")[0] for name in files))


def compare(before, after):
    _, a = parse(before)
    _, b = parse(after)
    common = a.keys() & b.keys()
    different = {n for n in common if a[n] != b[n]}
    missing, new = a.keys()-common, b.keys()-common
    def front(s):
        return s.splitlines()[:4]
    by_hash = {}
    for n in missing:
        by_hash.setdefault(digest(a[n].encode()), []).append(n)
    return dict(identical=len(common)-len(different), changed=sorted(different),
                front_changed=sorted(n for n in different if front(a[n]) != front(b[n])),
                new=sorted(new), missing=sorted(missing),
                possible_moves=[(old,n) for n in sorted(new)
                                for old in sorted(by_hash.get(digest(b[n].encode()), []))])


class Adapter(Vault):
    def import_account(self, parts, alias):
        return self._record(alias, entries(parts))

    def preview(self, key):
        return [dict(kind=x["record"]["kind"], revision=x["record"]["revision"],
                     state=x["state"], current=x["current"],
                     bytes=len(x["record"]["content"].encode())) for x in self.review(key)]

    def selected(self, ids, scope):
        """One-time owner export. Fresh stream prevents mixing projections."""
        from context import uid
        require(ids and scope)
        selected = set(ids)
        batch = self.export()
        batch.update(stream=uid(), through=1)
        batch["changes"] = [x for x in batch["changes"] if x["op"] == "put"
                            and x["record"]["id"] in selected
                            and x["record"]["source"]["scope"] == scope]
        require(len(batch["changes"]) == len(selected))
        validate(batch)
        return batch



def candidate_links(memory_zip, account_memory_json):
    """Body equality after marker removal yields review candidates, never joins."""
    _, notes = parse(memory_zip)
    index = {}
    for loc, text in notes.items():
        body = text.split("---", 2)[-1].strip()
        if body:
            index.setdefault(digest(body.encode()), []).append(loc)
    matches = []
    for loc, payload, _, kind, _ in entries([("memories", account_memory_json)]):
        if kind != "memory":
            continue
        body = json.loads(payload)["content"].split("---", 2)[-1].strip()
        body = re.sub(r"(?m)^- \[[a-zA-Z]{6}\] ", "- ", body)
        body = re.sub(r"(?m) \[[a-z]+:[^\]]*\]$", "", body).strip()
        choices = index.get(digest(body.encode()), [])
        if choices:
            matches.append((loc, sorted(choices)))
    return matches
