"""Configure MV Studio without reading account stores or sending generation requests."""

import argparse
import json
import os
import shutil

from common import ROOT, main_guard, read, require, write
from settings import (EXAMPLE, SUNO, comfy_url, config_path, credential, key_name, load,
                      planner_url, resource, video_url)


def suno(client, name):
    """These are instructions to the actual MCP host. No OAuth state is stored here."""
    if client == "json":
        print(json.dumps({"mcpServers": {name: {"type": "http", "url": SUNO}}}, indent=2))
        return
    if client == "dsh":
        print("DeepSeek Harness → 插件 → 连接器 → 添加 MCP 服务器 → 远程")
        print("名称", name, "· URL", SUNO, "· 认证 OAuth")
        print("保存并启用，点击连接，在官方页面登录授权，再测试连接。没有连接器时见 references/suno.md。")
    elif client == "codex":
        print("codex mcp add", name, "--url", SUNO)
        print("codex mcp login", name)
    elif client == "claude":
        print("claude mcp add --transport http", name, SUNO)
        print("进入会话运行 /mcp，在该连接上选择登录。")
    print("如已有同名连接，先核对地址，避免重复添加。")
    print("只读验收指令：检查 Suno 账号、用量和曲库是否可读，只报告三项状态。不要生成、下载或发布。")


def check(config):
    print("配置", "已读取" if config_path().exists() else "未找到，使用内置默认值。可运行 python3 scripts/connect.py init")
    print("此检查完全离线，不验证授权，不读取其他应用配置。")
    for cmd in ("ffmpeg", "ffprobe"):
        print(cmd, "已找到" if shutil.which(cmd) else "未找到，请安装 FFmpeg 并加入 PATH")
    issues = []

    def note(name, text):
        issues.append(name)
        print("待补充 ·", name, text)

    def key(mode):
        k = key_name(mode)
        if not os.environ.get(k, "").strip():
            note(k, "未注入。仅在实际调用时需要，支持在本地终端加 --ask 临时输入")
        else:
            print(k, "已设置，未测试")

    p, v, m = config["planner"], config["video"], config["music"]
    print("编导", p["mode"])
    if p["mode"] == "agent":
        print("由当前智能体读取 SKILL.md，无需另配语言模型接口。")
    else:
        try:
            planner_url(p)
        except ValueError as error:
            note("planner.base_url", error)
        key(p["mode"])
    if m["mode"] == "suno":
        print("音乐 · 已选 Suno。连接", m["server"], "需要在当前客户端验收。运行 python3 scripts/connect.py suno")
    else:
        print("音乐 · 导入已有音频，无需音乐接口。")
    print("视频", v["mode"])
    try:
        if v["mode"] == "comfyui":
            import comfy
            c = config["comfyui"]
            comfy.compile_graph(resource(c["workflow"]), read(ROOT / "references/pilot.json"),
                                "face.png", "voice.wav")
            print("工作流 · 示例参数编译通过")
            comfy_url(c)
            if c["auth"] == "bearer":
                key("comfyui")
            print("实例 · 地址格式通过。检查节点请运行 python3 scripts/connect.py probe comfyui")
        else:
            import video
            video_url(v)
            spec = video.mapping(v)
            _, fields = video.payload(v, spec, read(ROOT / "references/pilot.json"))
            key(v["mode"])
            print("视频请求模板 · 通过。实发前需确认这些字段", ", ".join(fields))
    except OSError:
        note("视频", "找不到或无法打开工作流或映射文件，请检查相对技能目录的路径")
    except (TypeError, KeyError, ValueError) as err:
        note("视频", str(err) if type(err) is ValueError else "配置或模板格式不符合要求")
    print("待补充", len(issues), "项。可先运行 python3 scripts/selftest.py，或直接打开 templates 下的网页。")
    return issues


def probe(config, target, ask):
    if target == "deepseek":
        from remote import exchange
        p = config["planner"]
        base = planner_url(p)
        reply = exchange(base + "/models", key=credential(p["mode"], ask))
        models = reply.get("data", [])
        require(isinstance(models, list) and any(isinstance(x, dict) and x.get("id") == p["model"]
                                                 for x in models), "列表里没有配置的模型，请核对 planner.model")
        print("模型列表可读，已找到指定模型。未发送对话。")
    else:
        import comfy
        c = config["comfyui"]
        graph = comfy.compile_graph(resource(c["workflow"]), read(ROOT / "references/pilot.json"),
                                    "face.png", "voice.wav")
        catalog = comfy.Client(ask).request("/object_info")
        require(isinstance(catalog, dict), "未获得节点表")
        comfy.validate_nodes(graph, catalog)
        print("工作流中的节点和可枚举模型已核对。未上传、未排队。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init", help="创建不含密钥的配置，不覆盖已有文件")
    c = sub.add_parser("check", help="本地诊断和下一步提示")
    c.add_argument("--strict", action="store_true", help="缺设置时返回非零状态")
    p = sub.add_parser("probe", help="仅请求模型或节点列表")
    p.add_argument("target", choices=("deepseek", "comfyui"))
    p.add_argument("--ask", action="store_true", help="临时隐藏输入密钥")
    s = sub.add_parser("suno", help="生成客户端连接步骤或通用参数")
    s.add_argument("--client", choices=("dsh", "codex", "claude", "json"), default="dsh")
    a = parser.parse_args()
    if a.action == "init":
        dst = config_path()
        require(not dst.exists(), "配置已存在，未改动。用 connect.py check 检查即可")
        dst.parent.mkdir(exist_ok=True, parents=True)
        write(dst, read(EXAMPLE))
        print("已创建配置。可用 templates/连接设置.html 可视化填写，或编辑配置再运行 check。")
        return
    conf = load()
    if a.action == "check":
        if check(conf) and a.strict:
            raise SystemExit(2)
    elif a.action == "probe":
        probe(conf, a.target, a.ask)
    else:
        suno(a.client, conf["music"]["server"])


if __name__ == "__main__":
    main_guard(main)
