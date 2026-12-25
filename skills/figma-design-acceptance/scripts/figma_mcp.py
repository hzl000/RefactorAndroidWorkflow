"""Call the authenticated Figma MCP tools through the Codex app server."""

import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread


class FigmaMCP:
    def __enter__(self):
        try:
            self.process = subprocess.Popen(
                ["codex", "app-server"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
            )
        except FileNotFoundError as exc:
            raise RuntimeError("找不到 codex 命令。请在已连接 Figma 插件的 Codex 环境运行。") from exc

        self.responses = Queue()
        self.request_id = 0
        self.session_id = None
        self.link_id = None
        self.reader = Thread(target=self.read_responses, daemon=True)
        self.reader.start()
        try:
            self.request("initialize", {"clientInfo": {"name": "figma-redesign", "version": "1.0"}})
            self.send({"method": "initialized"})
            thread = self.request("thread/start", {"cwd": str(Path.cwd()), "ephemeral": True})
            self.thread_id = thread["thread"]["id"]
            status = self.request(
                "mcpServerStatus/list",
                {"serverName": "codex_apps", "threadId": self.thread_id, "detail": "toolsAndAuthOnly"},
            )
            tools = next((server["tools"] for server in status["data"] if server["name"] == "codex_apps"), {})
            if not {"figma.create_session", "figma.use_figma"} <= tools.keys():
                raise RuntimeError("Figma 插件未连接或未提供 use_figma。请检查 Codex 中的 Figma 连接。")
            self.accounts = tools["figma.use_figma"].get("_meta", {}).get("link_accounts", [])
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.reader.join()
        self.process.stdout.close()

    def read_responses(self):
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if "id" in message and "method" not in message:
                self.responses.put(message)
        self.responses.put(None)

    def send(self, message):
        try:
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise RuntimeError("Codex Figma 连接已关闭。") from exc

    def request(self, method, params):
        self.request_id += 1
        self.send({"id": self.request_id, "method": method, "params": params})
        try:
            response = self.responses.get(timeout=90)
        except Empty as exc:
            raise RuntimeError(f"{method} 超时。如涉及写入，请先 inspect 确认结果。") from exc
        if response is None or response.get("id") != self.request_id:
            raise RuntimeError("Codex Figma 连接中断或返回了意外的请求编号。")
        if "error" in response:
            raise RuntimeError(response["error"]["message"])
        return response["result"]

    def select_account(self):
        configured = os.environ.get("FIGMA_ACCOUNT")
        if configured:
            matches = [
                account for account in self.accounts
                if configured in (account.get("profile_name"), account.get("profile_email"), account["link_id"])
            ]
            if len(matches) != 1:
                raise ValueError("FIGMA_ACCOUNT 必须唯一匹配已连接的 Figma 账户。")
            return matches[0]["link_id"]
        if len(self.accounts) <= 1:
            return self.accounts[0]["link_id"] if self.accounts else None
        names = [account.get("profile_name") or account.get("profile_email") or account["link_id"]
                 for account in self.accounts]
        if not sys.stdin.isatty():
            raise ValueError("请设置 FIGMA_ACCOUNT 选择本次使用的 Figma 账户：" + "、".join(names))
        for number, name in enumerate(names, 1):
            print(f"{number}. {name}", file=sys.stderr)
        print("选择本次使用的 Figma 账户：", file=sys.stderr)
        choice = input().strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(names):
            raise ValueError("Figma 账户编号无效。")
        return self.accounts[int(choice) - 1]["link_id"]

    def call(self, tool, arguments):
        if self.link_id:
            arguments = {**arguments, "link_id": self.link_id}
        result = self.request(
            "mcpServer/tool/call",
            {"threadId": self.thread_id, "server": "codex_apps", "tool": tool, "arguments": arguments},
        )
        if result.get("isError"):
            details = " ".join(block["text"] for block in result["content"] if block.get("type") == "text")
            raise RuntimeError(f"{tool}：{details or 'Figma 返回错误'}")
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"]
        for block in result["content"]:
            if block.get("type") == "text":
                try:
                    data = json.loads(block["text"])
                except ValueError:
                    continue
                if isinstance(data, dict):
                    return data
        raise RuntimeError(f"{tool} 未返回完整的 JSON 对象。")

    def run(self, file_key, code, description):
        if getattr(self,"session_file",None) != file_key:
            if not self.link_id: self.link_id = self.select_account()
            session = self.call(
                "figma.create_session",
                {"fileKey": file_key, "description": "执行或验证 Android Figma 改版保护流程"},
            )
            self.session_id = session["sessionId"]
            self.session_file = file_key
        if len(code) > 50_000:
            raise ValueError("Figma use_figma 请求超过代码大小上限。")
        return self.call("figma.use_figma", {
            "fileKey": file_key,
            "code": code,
            "description": description,
            "sessionId": self.session_id,
            "skillNames": "figma-use",
        })

def channel():
    mode=os.environ.get("FIGMA_CHANNEL","auto")
    if mode not in ("auto","mini","official"):
        raise ValueError("FIGMA_CHANNEL 应为 auto、mini 或 official")
    return mode
