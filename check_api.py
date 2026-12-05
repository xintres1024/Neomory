"""Probe the configured Messages endpoint. Never prints or stores the key.

Run with the same environment variables the game uses:

    py -3 -B check_api.py

Exit code 0 means the endpoint answered with a valid strict-JSON message.
"""
import os
import urllib.parse

from neomory_api import APIError, Client

PROBE_SYSTEM = "你是连通性检查。"
PROBE_USER = '只返回 {"ok":"yes"}。'
GUIDE_403 = """\
403 表示服务端拒绝了这次请求，属于鉴权或端点不匹配，不是网络抖动。
常见原因，按可能性排序：
1. 密钥无效、已过期、无该模型权限，或账户地区/额度受限。
2. 端点与协议格式不匹配：OpenAI 兼容服务需要 Authorization: Bearer 与
   /chat/completions 端点；Anthropic 服务需要 x-api-key 与 /messages 端点。
   格式用 NEOMORY_API_FORMAT 选择（openai 或 anthropic）。
3. NEOMORY_API_URL 写成了 base URL；应填到具体接口路由。
4. 网关/代理另有自定义鉴权头或 IP 白名单要求。
排查建议：先用服务商自己的 curl 或控制台示例跑通同一地址、模型和密钥，
确认它接受哪种请求格式，再回填本游戏。
"""

ENDPOINT_HINT = {
    "openai": ("/chat/completions", "https://服务商地址/v1/chat/completions"),
    "anthropic": ("/messages", "https://api.anthropic.com/v1/messages"),
}


def describe(url, model, key, fmt):
    if url:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or "(无法解析)"
        port = ":" + str(parts.port) if parts.port else ""
        shown = "{}://{}{}{}".format(parts.scheme, host, port, parts.path or "/")
    else:
        shown = "(未设置)"
    print("协议：", fmt)
    print("端点：", shown)
    print("模型：", model or "(未设置)")
    print("密钥：", "已设置，{} 个字符".format(len(key)) if key else "(未设置)")
    suffix, example = ENDPOINT_HINT.get(fmt, ENDPOINT_HINT["openai"])
    if url:
        path = (urllib.parse.urlsplit(url).path or "").rstrip("/")
        if not path.endswith(suffix):
            print("提醒：{} 格式的端点路径应以 {} 结尾，例如 {}".format(fmt, suffix, example))
    else:
        print("提示：可直接设置 NEOMORY_API_BASE（如 https://api.openai-next.com/v1），"
              "程序会自动补上 {}".format(suffix))


def probe(client):
    return client.generate(PROBE_SYSTEM, PROBE_USER, {"ok": str})


def main():
    url = os.getenv("NEOMORY_API_URL", "")
    base = os.getenv("NEOMORY_API_BASE", "")
    model = os.getenv("NEOMORY_MODEL", "")
    key = os.getenv("NEOMORY_API_KEY", "")
    print("== 接口检查（不会显示密钥，也不会改动游戏进度）==")
    try:
        client = Client()
    except (APIError, ValueError) as exc:
        fmt = (os.getenv("NEOMORY_API_FORMAT", "openai") or "openai").strip().lower()
        describe(url or base, model, key, fmt)
        print("配置错误：", exc)
        return 2
    describe(client.endpoint, model, key, client.protocol)
    try:
        result = probe(client)
        if result != {'ok': 'yes'}:
            raise APIError('接口已响应，但连通性检查内容不符合预期。')
    except APIError as exc:
        print("调用失败：", exc)
        detail = str(exc)
        if "1010" in detail or "banned" in detail.lower():
            print("Cloudflare 1010：服务端按浏览器指纹拒绝了请求。"
                  "可用 NEOMORY_USER_AGENT 换一个客户端标识后重试。")
        elif "403" in detail:
            print(GUIDE_403)
        elif "429" in detail:
            print("429 表示限流或额度不足；等待后重试，或检查账户额度。")
        elif "401" in detail:
            print("401 表示请求已到达服务商，但密钥未被接受；核对密钥与模型权限。")
        return 1
    print("调用成功，返回：", result)
    print("该探针使用最小请求，未改动存档。可以开始游玩。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
