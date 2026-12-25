"""Run guard.js against a Figma design through the official Figma MCP tools."""

import argparse
import base64
import hashlib
import json
import pathlib
import re
from urllib.parse import parse_qs, urlsplit

from figma_mcp import FigmaMCP


def file(link):
    m=re.match(r'https://(?:www\.)?figma\.com/(?:design|file)/([^/?#]+)',link)
    return m[1] if m else None


def pack_json(text):
    dictionary = {}
    data = bytearray()
    next_code = 129
    codes = iter(text.encode("ascii"))
    phrase = next(codes)

    def emit(code):
        if code < 128:
            data.append(code)
        else:
            data.extend((128 | (code >> 8), code & 255))

    for char in codes:
        key = (phrase, char)
        code = dictionary.get(key)
        if code is not None:
            phrase = code
            continue
        emit(phrase)
        if next_code == 32768:
            emit(128)
            dictionary.clear()
            next_code = 129
        else:
            dictionary[key] = next_code
            next_code += 1
        phrase = char
    emit(phrase)
    return base64.b64encode(data).decode("ascii")


class FigmaGuard:
    def __init__(self, mcp):
        self.mcp = mcp
        self.pages = {}
        scripts = pathlib.Path(__file__).parent
        guard = (scripts / "guard.js").read_text(encoding="utf-8")
        sha256 = (scripts / "sha256.js").read_text(encoding="utf-8")
        transport = (scripts / "figma_transport.js").read_text(encoding="utf-8")
        self.code = "async function runRedesignGuard(request) {\n" + guard + "\n}\n" + sha256 + "\n" + transport

    def call(self, file_key, target, op):
        code = "const target = " + json.dumps(target, separators=(",", ":")) + ";\n" + self.code
        return self.mcp.run(file_key, code, f"执行 Android Figma 改版保护检查（{op}）")

    def read_result(self, file_key, target, op, response):
        expected_hash = response["hash"]
        length = response["length"]
        parts = []
        offset = 0
        while True:
            chunk = response["slice"]
            if (response["offset"] != offset or response["hash"] != expected_hash
                    or response["length"] != length or not chunk or offset + len(chunk) > length):
                raise RuntimeError("分段读取的 Figma 数据不一致，请重新检查。")
            parts.append(chunk)
            offset += len(chunk)
            if offset == length:
                break
            response = self.call(file_key, {
                **target, "nodeId": response["pageId"], "offset": offset, "resultHash": expected_hash,
            }, op)
        raw = "".join(parts)
        if hashlib.sha256(raw.encode("ascii")).hexdigest() != expected_hash:
            raise RuntimeError("Figma 返回的数据不完整，请重新检查。")
        return json.loads(raw)

    def run(self, link, op="inspect", **params):
        file_key = file(link)
        if not file_key:
            raise ValueError("需要有效的 Figma 文件链接")
        query = parse_qs(urlsplit(link).query)
        anchor = (query.get("page-id") or query.get("node-id") or [""])[0]
        node_id = self.pages.get(link) or re.sub(r"(?<=\d)-(?=\d)", ":", anchor)
        target = {"fileKey": file_key, "nodeId": node_id}
        request = {"op": op, **params}
        serialized = json.dumps(request, separators=(",", ":"))
        if len(serialized) > 30000:
            packed = pack_json(serialized)
            if len(packed) < len(serialized):
                target["packedRequest"] = packed
            else:
                target["request"] = request
        else:
            target["request"] = request
        response = self.call(file_key, target, op)
        if "slice" in response:
            response = self.read_result(file_key, target, op, response)
        result = response["result"]
        if op == "inspect" and result["file"] != file_key:
            raise ValueError("文件身份异常")
        self.pages[link] = response["pageId"]
        return result


from contextlib import ExitStack
from figma_mcp import channel
import mini, sys

class Connection(ExitStack):
    def __init__(self):
        super().__init__()
        self.mode=channel()
        self.backend=None

    def official(self):
        if not isinstance(self.backend,FigmaMCP):
            self.backend=self.enter_context(FigmaMCP())
            print("使用官方 Figma MCP",file=sys.stderr)
        return self.backend

    def doctor(self):
        if self.mode!="official":
            try:
                return mini.doctor()
            except (RuntimeError,ValueError,KeyError):
                if self.mode=="mini":raise
        self.official()
        print("已发现 use_figma，请用 inspect 验证文件权限。")

    def run(self,key,code,description):
        if self.backend is None and self.mode!="official":
            try:
                result=mini.Mini().run(key,code,description)
            except (RuntimeError,ValueError,KeyError):
                if self.mode=="mini" or not description.endswith("（inspect）"):raise
                print("EX Mini 首次读取失败，尝试官方 MCP",file=sys.stderr)
            else:
                self.backend=mini.Mini()
                return result
        return (self.backend or self.official()).run(key,code,description)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('op',choices=['doctor','inspect','init','migrate','check','repair','save'])
    parser.add_argument('link',nargs='?')
    parser.add_argument('--original')
    parser.add_argument('--progress',type=pathlib.Path)
    parser.add_argument('--rev',type=int)
    parser.add_argument('--reopen',action='append',default=[])
    args=parser.parse_args()
    if args.op != 'doctor' and not args.link:
        parser.error('需要 Figma 文件链接')
    with Connection() as mcp:
        if args.op == 'doctor':
            mcp.doctor()
            return
        execute(args, FigmaGuard(mcp))


def execute(args, guard):
    b=file(args.link)
    current=guard.run(args.link,summary=args.op!='inspect')
    state=current['state']
    if args.op=='inspect':
        print(json.dumps(dict(needsMigration=current['needsMigration'],motions=current['motions'],progress=state and state['progress'],rev=state and state['rev'],counts=current['counts'],errors=current['errors'],missing=current['missing']),ensure_ascii=False))
        return
    params={'b':b}
    if args.op in ('init','migrate'):
        a=file(args.original or '')
        if not a or a==b:raise ValueError('需要不同的原稿和副本')
        if args.op=='init' and state:raise ValueError('已初始化')
        if args.op=='migrate' and (not current['needsMigration'] or state['a']!=a or state['b']!=b):
            raise ValueError('仅允许用原始 A 迁移旧版 B')
        src=guard.run(args.original,summary=True)
        if src['state'] or src['errors'] or src['missing'] or src['signatureHash']!=current['signatureHash']:raise ValueError('原稿异常或副本不匹配')
        params.update(a=a,baselineHash=src['signatureHash'])
    else:
        if not state or state['b']!=b:raise ValueError('未初始化或文件不一致')
        params.update(a=state['a'])
        if args.op=='save':
            if args.rev!=state['rev'] or not args.progress:raise ValueError('重新读取进度和版本')
            progress=json.loads(args.progress.read_text())
            if not isinstance(progress,dict) or not {'done','style','issues','next'}<=progress.keys():raise ValueError('进度字段不完整')
            params.update(rev=args.rev,progress=progress,reopen=args.reopen)
    result=guard.run(args.link,args.op,**params)
    if args.op=='check':
        result['sections']={'必须修改':result.get('errors',[])+result.get('missing',[]),
                            '待核实':[], '优化建议':[]}
    print(json.dumps(result,ensure_ascii=False))
    if not result['ok']:raise SystemExit(1)
if __name__=='__main__':main()
