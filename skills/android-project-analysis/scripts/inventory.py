"""Generate Kotlin candidate definitions and call sites. Review before publishing."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
if not args.source.is_dir():
    parser.error("missing source directory")

definition = re.compile(r"\bfun\s+(?:<[^>]+>\s+)?(?:\w+\.)?(\w+)\s*\(")
invocation = re.compile(r"\b(\w+)\s*[(\{]")
ignored = re.compile(r'//[^\n]*|/\*.*?\*/|""".*?"""|"(?:\\.|[^"\\])*"', re.S)
entries = []
calls = defaultdict(list)
for path in sorted(args.source.rglob("*.kt")):
    code = ignored.sub(lambda m: "\n" * m.group().count("\n"), path.read_text())
    for number, line in enumerate(code.splitlines(), 1):
        location = {"path": str(path), "line": number}
        declarations = set()
        for match in definition.finditer(line):
            name = match[1]
            declarations.add(match.start(1))
            if name.endswith(("Screen", "Dialog", "Sheet", "Popup")):
                entries.append(dict(location, symbol=name))
        for match in invocation.finditer(line):
            if match.start(1) not in declarations:
                calls[match[1]].append(location)

for entry in entries:
    entry["candidateCalls"] = calls[entry["symbol"]]
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
print(f"{len(entries)} candidates in {args.output}")
