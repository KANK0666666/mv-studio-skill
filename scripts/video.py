"""Route a prepared take to ComfyUI, Wan S2V on Bailian, or a mapped JSON job API."""

import argparse
import hashlib
import ipaddress
import json
import os
import re
import time
import urllib.parse
from pathlib import Path

import comfy
from common import main_guard, output, read, require, validate_pilot, video_info, write
from remote import exchange
from settings import credential, load, resource, video_url

BAILIAN = {
    "schema": "mv-video-api/1",
    "create": "/services/aigc/image2video/video-synthesis",
    "query": "/tasks/{id}",
    "body": {"model": "{{model}}", "input": {"image_url": "{{image_url}}", "audio_url": "{{audio_url}}"},
             "parameters": {"resolution": "{{resolution}}"}},
    "id_field": "output.task_id", "state_field": "output.task_status",
    "url_field": "output.results.video_url",
    "success": ["SUCCEEDED"], "pending": ["PENDING", "RUNNING"], "download_hosts": []
}
MEDIA_ENV = {"image_url": "MV_IMAGE_URL", "audio_url": "MV_AUDIO_URL"}


def lookup(obj, path):
    for key in path.split("."):
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        elif isinstance(obj, list) and key.isdigit() and int(key) < len(obj):
            obj = obj[int(key)]
        else:
            raise ValueError("找不到响应字段，请检查映射 " + path)
    return obj


def mapping(v):
    spec = BAILIAN if v["mode"] == "bailian" else read(resource(v["mapping"]))
    require(spec.get("schema") == BAILIAN["schema"] and set(spec) == set(BAILIAN),
            "请按 references/video-api.example.json 配置任务映射")
    for name in ("create", "query"):
        path = spec[name]
        require(isinstance(path, str) and re.fullmatch(r"/[A-Za-z0-9_./:-]+", path.replace("{id}", "id"))
                and ".." not in path and "//" not in path
                and path.count("{id}") == int(name == "query"), "请检查创建与查询的相对路径")
    for name in ("id_field", "state_field", "url_field"):
        require(isinstance(spec[name], str) and re.fullmatch(r"[\w.-]+", spec[name]), "请检查字段路径")
    for name in ("success", "pending", "download_hosts"):
        require(isinstance(spec[name], list) and all(isinstance(x, str) and x for x in spec[name]),
                f"{name} 应为字符串数组")
    require(spec["success"] and not set(spec["success"]) & set(spec["pending"]), "请区分成功和等待状态")
    for host in spec["download_hosts"]:
        require(re.fullmatch(r"[a-z0-9.-]+", host) and "." in host, "下载白名单请填完整小写域名")
    require(isinstance(spec["body"], dict) and spec["body"], "需要 JSON 请求体模板")
    return spec


def media_url(url, *, download=False, config=None, spec=None):
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname or ""
        port = parts.port
    except (ValueError, TypeError):
        raise ValueError("媒体链接格式错误") from None
    require(isinstance(url, str) and url.isascii() and not re.search(r"[\s\\]", url)
            and host and "." in host and not parts.fragment and "@" not in parts.netloc
            and re.fullmatch(r"[a-z0-9.-]+", host), "请提供服务可读的 HTTPS 媒体链接，不得含账户信息")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    require(ip is None or ip.is_global, "请勿使用私有网络媒体地址")
    if download:
        official = config["mode"] == "bailian" and host.endswith(".aliyuncs.com") and port in (None, 443)
        same = parts.netloc.lower() == urllib.parse.urlsplit(config["base_url"]).netloc.lower()
        require(official or same or (host in spec["download_hosts"] and port in (None, 443)),
                "结果域名未获准。核对厂商的下载域名后再单独执行 receive")
        if official and parts.scheme == "http":
            url = parts._replace(scheme="https").geturl()
    require(url.startswith("https://"), "素材与下载均要求 HTTPS")
    return url


def payload(v, spec, p, live=False):
    fps = validate_pilot(p)
    if v["mode"] == "bailian":
        require(p["frames"] / fps < 20 and all(400 <= p[k] <= 7000 for k in ("width", "height")),
                "此预设要求试唱短于 20 秒，图片宽高在 400–7000 像素内")
    params = {k: p[k] for k in ("width", "height", "frames", "prompt", "seed")}
    params.update(fps=float(fps), seconds=round(float(p["frames"] / fps), 6), model=v["model"],
                  resolution=v["resolution"])
    used = set()

    def replace(value):
        if isinstance(value, dict):
            return {key: replace(val) for key, val in value.items()}
        if isinstance(value, list):
            return [replace(x) for x in value]
        if isinstance(value, str) and ("{{" in value or "}}" in value):
            m = re.fullmatch(r"\{\{([a-z_]+)\}\}", value)
            require(m and (m[1] in params or m[1] in MEDIA_ENV), "映射中有未知占位符，请使用完整占位符")
            name = m[1]
            used.add(name)
            if name in MEDIA_ENV:
                env = MEDIA_ENV[name]
                if live:
                    require(os.environ.get(env), f"请在本地设置 {env}，脚本不会代为公开素材")
                    return media_url(os.environ[env])
                return f"<{env}>"
            return params[name]
        return value

    body = replace(spec["body"])
    require("model" in used and ("prompt" in used or "image_url" in used),
            "请求体至少需要 model 和 prompt 或 image_url")
    return body, sorted(used)


def job_id(value):
    require(type(value) in (int, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,180}", str(value)),
            "任务编号格式不支持，请先核对服务端历史")
    return str(value)


def identity(base, spec, config):
    raw = json.dumps([base, config["mode"], spec["create"], spec["query"]])
    return hashlib.sha256(raw.encode()).hexdigest()


def submit(take, config, spec, pilot, ask):
    lock = take / "submission.json"
    require(not lock.exists() and not (take / "job.json").exists(),
            "此目录已有任务或已尝试提交，请查原任务，不自动再发")
    base = video_url(config)
    body, _ = payload(config, spec, pilot, True)
    key = credential(config["mode"], ask)
    headers = {"X-DashScope-Async": "enable"} if config["mode"] == "bailian" else {}
    info = {"instance": identity(base, spec, config), "provider": config["mode"]}
    json.dumps(body, allow_nan=False)
    write(lock, info)
    try:
        reply = exchange(base + spec["create"], key=key, body=body, extra=headers)
        number = job_id(lookup(reply, spec["id_field"]))
        write(take / "job.json", dict(info, id=number))
    except Exception:
        print("已尝试提交。先在服务端核对任务，不能通过再次提交来检查结果。")
        raise
    print("已记录任务。使用 video.py receive 查询，不会重复下单。")


def receive(take, config, spec, ask, wait):
    require(0 <= wait <= 86400, "等待时间应为 0–86400 秒")
    base = video_url(config)
    job = read(take / "job.json")
    require(job.get("instance") == identity(base, spec, config), "请切回提交时的服务和查询路径")
    path = take / "result-01.mp4"
    if path.exists():
        print("已有结果，未重复下载")
        return
    key = credential(config["mode"], ask)
    route = spec["query"].replace("{id}", job_id(job["id"]))
    deadline = time.monotonic() + wait
    while True:
        obj = exchange(base + route, key=key)
        state = lookup(obj, spec["state_field"])
        if state in spec["success"]:
            break
        require(state in spec["pending"], "任务失败、已取消或状态未知，请核对服务端任务和映射")
        remain = deadline - time.monotonic()
        require(remain > 0, "仍在等待，稍后再执行 receive，无需重新生成")
        time.sleep(min(remain, 5))
    url = lookup(obj, spec["url_field"])
    require(isinstance(url, str), "下载字段必须指向单个视频地址")
    url = media_url(url, download=True, config=config, spec=spec)
    with output(path) as temp:
        exchange(url, dest=temp)
        with temp.open("rb") as f:
            require(f.read(12)[4:8] == b"ftyp", "接口未返回 MP4 视频，请核对协议或链接有效期")
        meta = video_info(temp)
    print("result-01.mp4", json.dumps(meta, ensure_ascii=False))
    print("请核对返回片长、动作帧和口型，云端帧率可能不同。")


def main():
    conf = load()["video"]
    if conf["mode"] == "comfyui":
        return comfy.main()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "submit", "receive"])
    parser.add_argument("take", type=Path)
    parser.add_argument("--wait", type=int, default=0)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--ask", action="store_true")
    args = parser.parse_args()
    require(not args.send or args.action == "submit", "--send 仅用于 submit")
    spec = mapping(conf)
    take = args.take.resolve(strict=True)
    if args.action == "receive":
        return receive(take, conf, spec, args.ask, args.wait)
    pilot = read(take / "pilot.json")
    video_url(conf)
    _, fields = payload(conf, spec, pilot)
    print("视频接口", conf["mode"], conf["model"], "· 请求字段", ", ".join(fields))
    if args.action != "submit" or not args.send:
        for field, env in MEDIA_ENV.items():
            if field in fields:
                print(env, "已设置" if os.environ.get(env) else "发送前需在本地提供可访问的短时链接")
        print("仅本地预览，未提交。")
        return
    submit(take, conf, spec, pilot, args.ask)


if __name__ == "__main__":
    main_guard(main)
