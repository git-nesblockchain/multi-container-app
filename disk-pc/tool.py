import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import time

MAX_BYTES = 4 * 1024 * 1024
DEFAULT_PATH = Path("/input/health.jsonl")

def load_report(path, max_age=2400):
    with path.open("rb") as stream:
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(max(0, size - MAX_BYTES))
        raw = stream.read(MAX_BYTES)
    if size > MAX_BYTES:
        raw = raw.split(b"\n", 1)[-1]
    for line in reversed(raw.splitlines()):
        try:
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get("disks"), list):
                continue
            stamp = dt.datetime.fromisoformat(row["time"])
            if stamp.tzinfo is None:
                raise ValueError("naive timestamp")
            age = (dt.datetime.now(dt.timezone.utc) - stamp).total_seconds()
            if age < -120 or age > max_age:
                return None, "stale"
            return row, "fresh"
        except (ValueError, KeyError, TypeError):
            continue
    return None, "invalid"

def storage(row, limit):
    disks = []
    for item in row["disks"]:
        if not isinstance(item, dict):
            continue
        drive = item.get("drive")
        value = item.get("used_percent")
        if not isinstance(drive, str) or len(drive) != 1 or not drive.isascii() or not drive.isalpha():
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 100:
            disks.append({"drive":drive.upper(), "state":"unavailable"})
            continue
        free = item.get("free_gib")
        disks.append({"drive":drive.upper(), "used_percent":value,
                      "free_gib":free if isinstance(free,(int,float)) and not isinstance(free,bool) and math.isfinite(free) and free >= 0 else None,
                      "state":"over_limit" if value > limit else "ok"})
    return {"threshold_percent":limit,"disks":disks,
            "state":"attention" if not disks or any(d["state"]!="ok" for d in disks) else "ok"}

def health(row):
    engine = row.get("engine") or {}
    wsl = row.get("wsl") or {}
    ctr = row.get("containers") or {}
    def check(key):
        obj = row.get(key)
        return obj.get("ok") is True if isinstance(obj, dict) else False
    def version(obj):
        value = obj.get("version") if isinstance(obj,dict) else None
        return value if isinstance(value,str) and len(value) <= 40 and all(c in "0123456789.-+" for c in value) else None
    def count(obj,key):
        v = obj.get(key) if isinstance(obj,dict) else None
        return v if type(v) is int and v >= 0 else None
    running = count(ctr,"running")
    unhealthy = count(ctr,"unhealthy")
    engine_ok = isinstance(engine,dict) and engine.get("exit") == 0
    wsl_ok = isinstance(wsl,dict) and wsl.get("exit") == 0
    ok = engine_ok and wsl_ok and check("compose") and check("buildx") and running is not None and unhealthy == 0
    return {"state":"ok" if ok else "attention", "engine":version(engine), "wsl":version(wsl),
            "engine_ok":engine_ok,"wsl_ok":wsl_ok,"compose_ok":check("compose"),
            "buildx_ok":check("buildx"),"running":running,"unhealthy":unhealthy}

def evaluate(mode, path, threshold, max_age):
    try:
        row, freshness = load_report(path, max_age)
    except OSError:
        row, freshness = None, "unavailable"
    if row is None:
        return {"state":freshness}, False
    if mode == "probe":
        return {"state":"fresh"}, True
    if mode == "policy":
        return storage(row,threshold), True
    if mode == "health":
        return health(row), True
    if mode == "hash":
        # Hash the selected report record, not the disk or its data.
        data = json.dumps(row, sort_keys=True, separators=(",",":"), allow_nan=False).encode()
        return {"state":"fresh", "record_sha256":hashlib.sha256(data).hexdigest()}, True
    return {"freshness":"fresh", "storage":storage(row,threshold), "docker":health(row)}, True

def main():
    p = argparse.ArgumentParser(description="Read-only disk report toolbox")
    p.add_argument("mode", choices=["policy","health","report","hash","probe"])
    p.add_argument("--file",type=Path,default=DEFAULT_PATH)
    p.add_argument("--threshold",type=float,default=75)
    p.add_argument("--max-age",type=int,default=2400)
    p.add_argument("--interval",type=int,default=1800)
    p.add_argument("--once",action="store_true")
    args = p.parse_args()
    if not 0 < args.threshold <= 100 or args.max_age < 60 or args.interval < 60:
        p.error("invalid threshold or interval")
    while True:
        record, valid = evaluate(args.mode,args.file,args.threshold,args.max_age)
        print(json.dumps(record,allow_nan=False),flush=True)
        if args.once or args.mode in ("probe","hash"):
            return 0 if valid else 2
        time.sleep(args.interval)

if __name__=="__main__":
    raise SystemExit(main())
