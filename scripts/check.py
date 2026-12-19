#!/usr/bin/env python3
import json, glob, sys
REQ = ["board","soc","ram","flash","partitions","slots","button","status"]
boards = [p for p in sorted(glob.glob("boards/*/board.json")) if "/_template/" not in p]
if not boards:
    print("FAIL: no boards"); sys.exit(1)
bad = 0
for p in boards:
    try:
        d = json.load(open(p))
    except Exception as e:
        print("FAIL", p, "invalid JSON:", e); bad += 1; continue
    if not isinstance(d, dict):
        print('FAIL', p, 'root not object'); bad += 1; continue
    for f in REQ:
        if f not in d:
            print("FAIL", p, "missing", f); bad += 1
    name = p.split("/")[1]
    if d.get("board") != name:
        print("FAIL", p, "board name mismatch", d.get("board")); bad += 1
    parts = d.get("partitions")
    if not isinstance(parts, list) or not parts:
        print("FAIL", p, "partitions empty"); bad += 1
    else:
        names = [x.get("name") if isinstance(x.get("name"), str) else None for x in parts if isinstance(x, dict)]
        if len(names) != len(parts) or any(not n for n in names):
            print("FAIL", p, "partition without name"); bad += 1
        if len(set(names)) != len(names):
            print("FAIL", p, "duplicate partition names"); bad += 1
        for x in parts:
            if not isinstance(x, dict):
                print('FAIL', p, 'partition not object'); bad += 1; continue
            if not (x.get("size") or x.get("sectors")):
                print("FAIL", p, "partition", x.get("name"), "no size"); bad += 1
    if d.get("status") not in ("verified","unverified","planned"):
        print("FAIL", p, "bad status", d.get("status")); bad += 1
if bad:
    print("FAIL", bad); sys.exit(1)
print("PASS", len(boards), "boards")
