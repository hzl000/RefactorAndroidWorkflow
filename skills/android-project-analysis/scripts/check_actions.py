"""Compare a fresh Figma audit with the private action map without node IDs."""
import hashlib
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
motion_path = root / "ANIMATION_MAP.json"
if motion_path.exists() or audit.get("motions"):
    private = json.loads(motion_path.read_text()) if motion_path.exists() else []
    public = [{k: row[k] for k in ("id","format","title","play","uses")} for row in private]
    if public != audit.get("motions") or len(audit.get("motionNodes", {})) != sum(1+len(r["uses"]) for r in public):
        errors.append("动画清单与回读不符")
    for row in private:
        if row["format"] != "code":
            asset = Path(row["asset"])
            if not asset.is_file() or hashlib.sha256(asset.read_bytes()).hexdigest() != row["sha256"]:
                errors.append([row["id"], "动画原件异常"])
        if not row["source"] or any(not Path(s["path"]).is_file() or not 1 <= s["line"] <= len(Path(s["path"]).read_text().splitlines()) for s in row["source"]):
            errors.append([row["id"], "动画源码定位异常"])
    print(f"动画定义 {len(public)}，引用 {sum(len(r['uses']) for r in public)}")
pending = []
for key, action in mapping["actions"].items():
    evidence=action.get('evidence')
    if not isinstance(evidence,list) or not evidence:
        errors.append([key,'缺少源码证据，待核实'])
    else:
        for ref in evidence:
            try:
                path=Path(ref['path']).resolve()
                if not path.is_relative_to(Path.cwd().resolve()):
                    raise ValueError('证据路径超出项目目录')
                lines=path.read_text(encoding='utf-8').splitlines()
                start,end=ref['line'],ref['end']
                if type(start)!=int or type(end)!=int or not 1<=start<=end<=len(lines):
                    raise ValueError('源码行段无效')
                raw='\n'.join(lines[start-1:end]).encode('utf-8')
                if hashlib.sha256(raw).hexdigest()!=ref['sha256']:
                    raise ValueError('源码内容已变化')
            except (KeyError,TypeError,ValueError,OSError) as exc:
                errors.append([key,'源码证据待核实',str(exc)])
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
