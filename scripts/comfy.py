"""Compile an API graph locally. Only submit --send queues a job. receive never queues."""

import argparse
import hashlib
import http.client
import json
import re
import uuid
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

from common import local, main_guard, output, rate, read, require, validate_pilot, video_info, write

from remote import NoRedirect, http_error
from settings import comfy_url, credential, load, resource

PLACE = re.compile(r"\{\{([a-z_]+)\}\}")
MEDIA = {".mp4", ".webm", ".mkv", ".mov"}
MODELS = {"unet_name", "audio_encoder_name", "clip_name", "vae_name", "ckpt_name", "lora_name"}


def input_name(name):
    require(isinstance(name, str) and name and not PurePosixPath(name).is_absolute()
            and ".." not in name.split("/") and not any(c in name for c in "\\:\r\n\0"),
            "输入名应是实例 input 目录内的相对文件名")
    return name


def compile_graph(workflow, pilot, image, audio):
    fps = validate_pilot(pilot)
    graph = read(workflow)
    require(graph and "nodes" not in graph and "prompt" not in graph, "请使用 API 格式的扁平节点表")
    params = {k: pilot[k] for k in ("width", "height", "frames", "prompt", "seed")}
    params.update(image=input_name(image), audio=input_name(audio), fps=float(fps),
                  prefix="mv_" + pilot["shot"])
    used = set()

    def replace(val):
        if isinstance(val, dict):
            return {k: replace(v) for k, v in val.items()}
        if isinstance(val, list):
            return [replace(v) for v in val]
        if isinstance(val, str) and ("{{" in val or "}}" in val):
            match = PLACE.fullmatch(val)
            require(match and match[1] in params, f"未知占位符或混合文本 {val}")
            used.add(match[1])
            return params[match[1]]
        return val

    types = set()
    result = {}
    for key, node in graph.items():
        require(isinstance(node, dict) and isinstance(node.get("class_type"), str)
                and isinstance(node.get("inputs"), dict), f"节点 {key} 格式错误")
        types.add(node["class_type"])
        result[key] = {"class_type": node["class_type"], "inputs": replace(node["inputs"])}
    require({"image", "audio"} <= used, "工作流必须接入参考图和歌声")
    if "WanSoundImageToVideo" in types:
        require(fps == 16 and pilot["frames"] % 4 == 1, "此演唱节点要求 16 fps、帧数为 4n+1")
        require(all(pilot[k] % 16 == 0 for k in ("width", "height")), "宽高需为 16 的倍数")
    return result


def validate_nodes(graph, catalog):
    missing = sorted({n["class_type"] for n in graph.values()} - set(catalog))
    require(not missing, "实例缺少节点 " + ", ".join(missing))
    for node in graph.values():
        spec = catalog[node["class_type"]].get("input", {}).get("required", {})
        for field, value in node["inputs"].items():
            if field not in MODELS or field not in spec:
                continue
            field_info = spec[field]
            choices = field_info[0]
            if choices == "COMBO" and len(field_info) > 1 and isinstance(field_info[1], dict):
                choices = field_info[1].get("options")
            if isinstance(choices, list) and isinstance(value, str):
                require(value in choices, f"实例未列出模型 {value}，请先匹配节点的文件名")


class Client:
    def __init__(self, ask=False):
        c = load()["comfyui"]
        self.base = comfy_url(c)
        self.key = credential("comfyui", ask) if c["auth"] == "bearer" else None
        self.fingerprint = hashlib.sha256(self.base.encode()).hexdigest()
        self.http = urllib.request.build_opener(NoRedirect())

    def request(self, route, body=None, kind="application/json", dest=None):
        headers = {"Content-Type": kind} if body is not None else {}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(self.base + route, data=body, headers=headers)
        try:
            with self.http.open(req, timeout=90) as response:
                if dest is None:
                    return json.load(response)
                with dest.open("xb") as target:
                    while chunk := response.read(1024 * 1024):
                        target.write(chunk)
        except urllib.error.HTTPError as e:
            raise http_error(e.code) from None
        except (OSError, ValueError, http.client.HTTPException):
            raise ValueError("无法取得 ComfyUI 响应。请检查地址、网络和网关配置") from None

    def upload(self, file, name):
        require(file.stat().st_size <= 64 * 1024 * 1024, "单个输入超过 64 MiB，请缩短试唱或用 --preloaded")
        boundary = uuid.uuid4().hex
        mime = "image/png" if file.suffix == ".png" else "audio/wav"
        head = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                f'Content-Type: {mime}\r\n\r\n').encode()
        data = head + file.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        reply = self.request("/upload/image", data, f"multipart/form-data; boundary={boundary}")
        return input_name(str(PurePosixPath(reply.get("subfolder", "")) / reply["name"]))


def collect(client, take, wait):
    job = read(take / "job.json")
    require(job["instance"] == client.fingerprint, "请连接提交时的同一实例")
    job_id = job["prompt_id"]
    require(re.fullmatch(r"[A-Za-z0-9_-]+", job_id), "任务编号无效")
    end = time.monotonic() + wait
    while True:
        history = client.request("/history/" + job_id).get(job_id)
        if history:
            status = history.get("status", {})
            require(status.get("status_str") != "error", "实例执行失败，请查看实例历史，不会自动重投")
            if status.get("completed", True):
                break
        if time.monotonic() >= end:
            raise ValueError("尚未完成，稍后再运行 receive。任务编号已保留")
        time.sleep(min(3, max(0, end - time.monotonic())))
    found = []
    for entry in history.get("outputs", {}).values():
        for key in ("videos", "gifs", "images", "video"):
            files = entry.get(key, [])
            if isinstance(files, dict):
                files = [files]
            for item in files:
                if not isinstance(item, dict) or "filename" not in item:
                    continue
                name = input_name(item["filename"])
                ext = PurePosixPath(name).suffix.lower()
                if ext not in MEDIA or item.get("type", "output") != "output":
                    continue
                folder = item.get("subfolder") or ""
                if folder:
                    input_name(folder)
                ref = (name, folder, ext)
                if ref not in found:
                    found.append(ref)
    require(found, "找不到视频输出，请确认工作流包含保存视频的节点")
    for index, (name, folder, ext) in enumerate(found, 1):
        url = "/view?" + urllib.parse.urlencode({"filename": name, "subfolder": folder, "type": "output"})
        path = take / f"result-{index:02d}{ext}"
        if path.exists():
            print("已存在，跳过", path.name)
            continue
        with output(path) as dst:
            client.request(url, dest=dst)
            data = video_info(dst)
        print(path.name, json.dumps(data, ensure_ascii=False))
        plan = read(take / "pilot.json")
        if not data["cfr"] or data["frames"] != plan["frames"] or rate(plan['fps']) != rate(data['fps']):
            print("注意：实际节拍或帧数与计划不同，请按实测值复核口型。")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan", "submit", "receive"):
        p = sub.add_parser(cmd)
        p.add_argument("take", type=Path)
        if cmd != "plan":
            p.add_argument("--ask", action="store_true", help="本次在终端隐藏输入密钥")
        if cmd != "receive":
            p.add_argument("--workflow", type=Path)
            p.add_argument("--preloaded", nargs=2, metavar=("IMAGE", "AUDIO"))
        if cmd == "plan":
            p.add_argument("--out", type=Path, help="保存可在 ComfyUI 中检查的 API 节点表")
        if cmd == "submit":
            p.add_argument("--send", action="store_true", help="实际上传并提交一次")
        if cmd == "receive":
            p.add_argument("--wait", type=int, default=0, help="最多等待秒数")
    a = cli.parse_args(argv)
    take = a.take.resolve(strict=True)
    if a.cmd == "receive":
        require(0 <= a.wait <= 86400, "wait 范围为 0–86400 秒")
        return collect(Client(a.ask), take, a.wait)
    pilot = read(take / "pilot.json")
    workflow = local(a.workflow or resource(load()["comfyui"]["workflow"]))
    names = a.preloaded or ["face.png", "voice.wav"]
    graph = compile_graph(workflow, pilot, *names)
    if not a.preloaded:
        files = [local(take / n) for n in names]
    if a.cmd == "plan" or not a.send:
        print(f"仅本地检查 · {len(graph)} 个节点 · {pilot['shot']} · 未连接实例")
        if getattr(a, "out", None):
            write(a.out, graph)
        return
    lock = take / "submission.json"
    require(not lock.exists() and not (take / "job.json").exists(),
            "此目录已尝试提交。先查实例队列或使用 receive，避免重复计费")
    client = Client(a.ask)
    validate_nodes(graph, client.request("/object_info"))
    if not a.preloaded:
        prefix = "mv_" + uuid.uuid4().hex[:12] + "_"
        names = [client.upload(file, prefix + file.name) for file in files]
        graph = compile_graph(workflow, pilot, *names)
    payload = json.dumps({"prompt": graph}, allow_nan=False).encode()
    write(lock, {"instance": client.fingerprint, "digest": hashlib.sha256(payload).hexdigest()})
    try:
        reply = client.request("/prompt", payload)
        job = reply["prompt_id"]
        require(isinstance(job, str) and re.fullmatch(r"[A-Za-z0-9_-]+", job), "没有有效的任务编号")
        write(take / "job.json", {"instance": client.fingerprint, "prompt_id": job})
    except Exception:
        print("提交结果不确定。请在实例中核对队列，切勿重复提交。")
        raise
    print("已提交一次，任务编号写入 job.json。用 receive 取回。")


if __name__ == "__main__":
    main_guard(main)
