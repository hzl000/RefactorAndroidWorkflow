"""Compare source-derived expectations with a Figma readback snapshot."""
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])

def read(name):
    return json.loads((root / name).read_text())

plan = read("checks.json")
snapshot = read("readback.json")
nodes = {item["id"]: item for item in snapshot}
errors = []
pending = []
full = plan.get("finalReview", False)
if full:
    planned = {item["id"] for item in plan["nodes"]}
    if len(planned) != len(plan["nodes"]):
        errors.append("检查清单存在重复 ID")
    for node in snapshot:
        if node["id"] in planned:
            continue
        is_index = node["name"] == "INDEX" and "indexTargets" in plan
        is_design = node.get("type") in ("FRAME", "COMPONENT", "COMPONENT_SET")
        if is_design and not is_index and not node.get("variant"):
            errors.append(f"未登记画面或定义 {node['name']} {node['id']}")
        if None in node["refs"]:
            errors.append(f"{node['name']} 存在失联实例")
    if "indexTargets" in plan:
        indexes = [n for n in snapshot if n["name"] == "INDEX"]
        if len(indexes) != 1:
            errors.append("应有一个 INDEX")
        else:
            index = indexes[0]
            if index["id"] != plan.get("indexId", index["id"]):
                errors.append("INDEX 节点 ID 变更")
            targets = plan["indexTargets"]
            links = index.get("links", [])
            counts = Counter(n.get("parent") for n in snapshot if n["id"] in planned)
            if not targets or Counter(index.get("sections", [])) != Counter(targets.keys()):
                errors.append("分区与目录预期不一致")
            if Counter(link["target"] for link in links) != Counter(targets.keys()):
                errors.append("目录链接缺失、重复或目标错误")
            for link in links:
                target = link["target"]
                if targets.get(target) != link["label"] or ("count" in link and link["count"] != counts[target]):
                    errors.append(f"目录标题或数量错误 {target}")
if not plan["nodes"] or len(nodes) != len(snapshot):
    errors.append("检查清单为空或回读 ID 重复")
for expected in plan["nodes"]:
    label = expected["name"]
    node = nodes.get(expected["id"])
    if not node or node["name"] != label:
        errors.append(f"{label} 缺失或改名")
        continue
    refs = Counter(node["refs"])
    if full:
        for target in refs.keys() - expected["refs"].keys() - {None}:
            errors.append(f"{label} 出现额外引用 {target}")
    if None in refs:
        errors.append(f"{label} 存在失联实例")
    for target, count in expected["refs"].items():
        if refs[target] != count:
            errors.append(f"{label} → {target} 应有 {count} 个，实际 {refs[target]} 个")
    if "screen" in expected:
        width, height = expected["screen"]
        if abs(node["width"] * height / (node["height"] * width) - 1) > 0.02:
            errors.append(f"{label} 首屏比例偏差超过 2%，请复核")
for item in plan["verification"]:
    evidence = item.get("evidence")
    if not evidence or not (root / evidence).is_file():
        pending.append(item["case"])
print(f"核对 {len(plan['nodes'])} 个节点，结构问题 {len(errors)}，待验证 {len(pending)}")
for message in errors + pending:
    print(message)
sys.exit(1 if errors else 2 if pending else 0)
