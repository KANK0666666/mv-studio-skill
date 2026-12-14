"""Non-secret settings for MV Studio. Never read another application's config."""

import getpass
import os
import re
import sys
import urllib.parse
from pathlib import Path

from common import ROOT, read, require

EXAMPLE = ROOT / "references" / "connections.example.json"
SUNO = "https://api.suno.com/mcp"
CONFIG = "mv.config.json"


def config_path():
    return Path(os.environ.get("MV_STUDIO_CONFIG") or ROOT / CONFIG).expanduser()


def endpoint(value, *, local=False):
    require(isinstance(value, str) and value.isascii() and not re.search(r"[\s\\?#@%]", value),
            "服务根地址不能含账户、查询参数、转义字符或空白")
    try:
        u = urllib.parse.urlsplit(value)
        valid = u.hostname and u.port != 0 and u.scheme in (("http", "https") if local else ("https",))
    except ValueError:
        valid = False
    require(valid and ".." not in u.path.split("/") and not u.netloc.endswith(":"),
            "请核对根地址和端口。远端 API 必须用 HTTPS")
    require(not u.hostname.endswith(".example.org"), "请把演示域名换成自己的服务地址")
    return value.rstrip("/")


def load():
    config = read(EXAMPLE)
    path = config_path()
    if path.exists():
        try:
            supplied = read(path)
        except (ValueError, OSError):
            raise ValueError("无法读取 mv.config.json，请检查文件权限、JSON 格式和英文标点") from None
        require(supplied.get("schema") == config["schema"] and not supplied.keys() - config.keys(),
                "配置版本或字段错误。请对照 references/connections.example.json")
        for section in ("planner", "music", "video", "comfyui"):
            fields = supplied.get(section, {})
            require(isinstance(fields, dict) and not fields.keys() - config[section].keys()
                    and all(isinstance(v, str) for v in fields.values()),
                    f"{section} 字段错误，只接受模板中的字符串字段，禁止写入密钥")
            config[section].update(fields)
    elif os.environ.get("MV_STUDIO_CONFIG"):
        raise ValueError("MV_STUDIO_CONFIG 指定的文件不存在，请先运行 connect.py init")
    for section, key, env in [
        ("comfyui", "url", "COMFYUI_URL"), ("comfyui", "workflow", "COMFYUI_WORKFLOW"),
        ("planner", "model", "MV_PLANNER_MODEL"), ("video", "base_url", "MV_VIDEO_URL"),
        ("video", "model", "MV_VIDEO_MODEL")
    ]:
        if os.environ.get(env, "").strip():
            config[section][key] = os.environ[env].strip()
    for k, choices in [("planner", ("agent", "deepseek", "compatible")),
                       ("music", ("file", "suno")), ("video", ("comfyui", "bailian", "custom"))]:
        require(config[k]["mode"] in choices, f"请核对 {k}.mode，可选 " + " / ".join(choices))
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", config["music"]["server"]), "音乐连接名称格式不正确")
    require(config["comfyui"]["auth"] in ("none", "bearer"), "ComfyUI 认证方式只支持 none 或 bearer")
    for section in ("planner", "video"):
        require(re.fullmatch(r"[\w./:-]{1,128}", config[section]["model"], re.ASCII)
                and not config[section]["model"].lower().startswith("sk-"), f"请核对 {section}.model")
    return config


def planner_url(p):
    require(p["mode"] != "agent", "已选用当前智能体。仅在需要独立请求时改为 deepseek 或 compatible")
    base = endpoint(p["base_url"])
    if p["mode"] == "deepseek":
        require(base in ("https://api.deepseek.com", "https://api.deepseek.com/v1"),
                "DeepSeek 模式只向官方站点发送密钥。其他服务请选 compatible，并单独设置凭据")
    return base


def comfy_url(c):
    require(c["url"], "未填 ComfyUI 地址。请复制编辑器根地址到 comfyui.url 或设置 COMFYUI_URL")
    base = endpoint(c["url"], local=True)
    require(not base.endswith(("/prompt", "/view", "/object_info", "/history")),
            "请填写 ComfyUI 根地址，去掉末尾的接口名")
    if c["auth"] == "bearer":
        require(base.startswith("https://"), "带认证的 ComfyUI 请使用 HTTPS")
    return base


def video_url(v):
    require(v["mode"] != "comfyui", "当前视频后端为 ComfyUI")
    base = endpoint(v["base_url"])
    if v["mode"] == "bailian":
        require(re.fullmatch(r"https://[A-Za-z0-9-]+\.cn-beijing\.maas\.aliyuncs\.com/api/v1", base)
                and "workspaceid" not in base.lower(),
                "请从百炼北京地域复制实际业务空间根地址，保留 /api/v1")
        require(v["model"] == "wan2.2-s2v" and v["resolution"] in ("480P", "720P"),
                "百炼预设使用 wan2.2-s2v，分辨率支持 480P 或 720P")
    return base


def key_name(section):
    return {"deepseek": "DEEPSEEK_API_KEY", "compatible": "MV_PLANNER_KEY",
            "bailian": "DASHSCOPE_API_KEY", "custom": "MV_VIDEO_KEY",
            "comfyui": "MV_COMFY_KEY"}[section]


def credential(section, ask=False):
    name = key_name(section)
    value = os.environ.get(name, "").strip()
    if not value and ask:
        require(sys.stdin.isatty(), "请在自己的交互式终端使用 --ask，或由宿主安全注入环境变量")
        value = getpass.getpass(f"仅本次使用 {name}（不回显） ").strip()
    require(value and value.isascii() and value.isprintable() and not re.search(r"\s", value),
            f"本进程缺少有效的 {name}。请在本地终端设置，或在支持的命令上加 --ask")
    return value


def resource(value):
    return ROOT / Path(value).expanduser()
