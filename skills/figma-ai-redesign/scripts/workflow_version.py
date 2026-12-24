"""Standalone update helper for one installed workflow skill. Python 3.9+."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

REMOTE = "https://github.com/hzl000/RefactorAndroidWorkflow.git"
ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home() / ".local/share/RefactorAndroidWorkflow" / ROOT.name / hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]


def version(value):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError("版本号无效")
    return tuple(map(int, value.split(".")))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, timeout=15,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip()


def files(root):
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("含符号链接，请人工检查")
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def replace(root, source, state):
    if not (source / "SKILL.md").is_file() or not (source / "scripts/workflow_version.py").is_file():
        raise ValueError("安装文件不全")
    files(source)
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp) / "new"
        shutil.copytree(source, stage)
        backups = state / "backups"
        backups.mkdir(parents=True, exist_ok=True)
        target = backups / datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        shutil.copytree(root, target)
        if files(target) != files(root):
            raise ValueError("备份校验失败")
        old = Path(tmp) / "old"
        root.rename(old)
        try:
            stage.rename(root)
        except BaseException:
            old.rename(root)
            raise
        print("已备份至", target)


def run(args, root=ROOT, state=STATE, remote=REMOTE):
    today = datetime.date.today().isoformat()
    cache = state / "check.json"
    state.mkdir(parents=True, exist_ok=True)
    if args.action == "rollback":
        if not args.confirm:
            raise ValueError("回滚需要确认")
        backups = sorted((state / "backups").glob("*/SKILL.md"))
        if not backups:
            raise ValueError("没有可用备份")
        replace(root, backups[-1].parent, state)
        cache.unlink(missing_ok=True)
        return
    local = read(root / "version.json")["version"]
    if args.action == "check" and not args.force:
        if cache.exists() and read(cache).get("date") == today:
            return
    if args.action == "update":
        item = read(cache)
        if not args.confirm or args.commit != item["commit"] or item["local"] != local:
            raise ValueError("请重新检查并确认具体版本")
    else:
        cache.write_text(json.dumps({"date": today}), encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        git(tmp, "init", "-q")
        git(tmp, "fetch", "-q", "--depth=1", remote, "refs/heads/main")
        commit = git(tmp, "rev-parse", "FETCH_HEAD")
        rel = "skills/" + root.name
        git(tmp, "checkout", "-q", commit, "--", rel)
        source = Path(tmp) / rel
        info = read(source / "version.json")
        if version(info["version"]) <= version(local):
            return
        if args.action == "check":
            item = dict(date=today, local=local, latest=info["version"], notes=info["notes"],commit=commit)
            cache.write_text(json.dumps(item,ensure_ascii=False), encoding="utf-8")
            print(json.dumps(item,ensure_ascii=False))
            return
        if commit != args.commit or item["latest"] != info["version"]:
            raise ValueError("远端已变化，请重新检查")
        installed = files(root)
        installed.pop("version.json")
        if installed != read(root / "version.json")["files"]:
            raise ValueError("发现本地修改，已停止覆盖，请先合并")
        incoming = files(source)
        incoming.pop("version.json")
        if incoming != info["files"]:
            raise ValueError("发布清单不一致")
        replace(root, source, state)
        print("已更新到", info["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check", "update", "rollback"])
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--commit")
    args = parser.parse_args()
    try:
        run(args)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        if args.action == "check":
            print("版本检查暂不可用，继续使用本地版本。")
        else:
            raise SystemExit(str(exc))
