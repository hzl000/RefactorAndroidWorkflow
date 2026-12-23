"""Compare a fresh Figma audit with the private action map without node IDs."""
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
mapping = json.loads((root / "ACTION_MAP.json").read_text())
audit = json.loads((root / "action-readback.json").read_text())
expected = Counter(tuple(row[:4]) for row in mapping["bindings"])
observed = Counter(tuple(row) for row in audit["observed"])
errors = list(audit["errors"]) + list(audit["missing"])
if not expected or any(count != 1 for count in expected.values()):
    errors.append("基准为空或槽位重复")
if expected != observed:
    errors.append({"缺失": list((expected - observed).elements()), "多出": list((observed - expected).elements())})
if {row[2] for row in expected} != set(mapping["actions"]):
    errors.append("标识与源码映射键不一致")
pending = []
for key, action in mapping["actions"].items():
    source = action["source"]
    file = Path(source["path"])
    if not file.is_file():
        errors.append([key, "缺失源码"])
        continue
    lines = file.read_text().splitlines()
    if not 1 <= source["line"] <= len(lines) or not source.get("symbol"):
        errors.append([key, "源码位置无效"])
    if action.get("review") != "verified":
        pending.append(key)
print(f"功能 ID {len(mapping['actions'])}，绑定 {len(observed)}，异常 {len(errors)}，待核实事件 {len(pending)}")
for error in errors:
    print(error)
sys.exit(1 if errors else 2 if pending else 0)
