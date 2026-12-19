#!/usr/bin/env python3
import json, glob, sys
REQ = ["board","model","soc","upstream_target","status"]
fail = 0
files = sorted(glob.glob("boards/*/board.json"))
if not files:
    print("FAIL: no boards"); sys.exit(1)
for f in files:
    d = json.load(open(f))
    for k in REQ:
        if k not in d:
            print(f"FAIL {f}: missing {k}"); fail = 1
    if d.get("board") != f.split("/")[1]:
        print(f"FAIL {f}: board name mismatch"); fail = 1
print("FAIL" if fail else f"PASS {len(files)} boards")
sys.exit(fail)
