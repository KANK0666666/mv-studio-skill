"""Shared media arithmetic. Frame numbers are zero based. Ranges exclude their end."""

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

RATE = 48000
ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(n, key, lo=0, hi=2**53 - 1):
    require(type(n) is int and lo <= n <= hi, f"{key} 必须是 {lo} 到 {hi} 的整数")
    return n


def rate(value):
    try:
        f = Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("fps 应为正数或分数，例如 24 或 24000/1001") from exc
    require(1 <= f <= 120 and f.denominator <= 1000000, "fps 超出范围")
    return f


def nearest(n):
    return math.floor(n + Fraction(1, 2))


def sample(frame, fps):
    return nearest(frame * RATE / fps)


def read(path):
    with Path(path).open(encoding="utf-8-sig") as file:
        obj = json.load(file)
    require(isinstance(obj, dict), "需要 JSON 对象")
    return obj


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def local(path):
    p = Path(path).resolve(strict=True)
    require(p.is_file(), "找不到输入文件")
    return p


def identifier(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name),
            "镜号限 1–48 个英文字母、数字、下划线或短横线")
    return name


def validate_pilot(p):
    require(p.get("schema") == "mv-pilot/1", "需要 mv-pilot/1 参数文件")
    identifier(p["shot"])
    fps = rate(p["fps"])
    integer(p["start_frame"], "start_frame")
    integer(p["frames"], "frames", 1, 8192)
    integer(p["seed"], "seed")
    for k in ("width", "height"):
        require(integer(p[k], k, 16, 8192) % 2 == 0, f"{k} 应为偶数")
    require(isinstance(p["prompt"], str) and 0 < len(p["prompt"].strip()) <= 6000,
            "请填写镜头描述，最多 6000 字")
    return fps


def run(args, capture=False):
    result = subprocess.run([str(a) for a in args], check=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout


def ff(*args):
    run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-n", *args])


@contextmanager
def output(path):
    """Render to a sibling first. Never overwrite an existing deliverable."""
    dst = Path(path).absolute()
    require(not os.path.lexists(dst), f"{dst.name} 已存在，请使用新文件名")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as work:
        temp = Path(work) / dst.name
        yield temp
        require(temp.is_file() and temp.stat().st_size > 0, "输出为空")
        require(not os.path.lexists(dst), "目标文件已存在")
        temp.rename(dst)


def probe(path):
    data = run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                "-print_format", "json", local(path)], capture=True)
    return json.loads(data)


def stream(info, kind):
    return next((s for s in info["streams"] if s["codec_type"] == kind
                 and not s.get("disposition", {}).get("attached_pic")), None)


def video_info(path):
    info = probe(path)
    v = stream(info, "video")
    require(v, "缺少视频轨")
    fps = rate(v["avg_frame_rate"])
    pts = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "V:0",
                          "-show_frames", "-show_entries", "frame=best_effort_timestamp",
                          "-of", "json", local(path)], capture=True))["frames"]
    ticks = [int(p["best_effort_timestamp"]) for p in pts]
    require(ticks, "无法读取视频帧")
    unit = Fraction(v["time_base"])
    # Matroska and some capture devices round timestamps to the nearest tick.
    drift = max(abs((t - ticks[0]) * unit - i / fps) for i, t in enumerate(ticks))
    cfr = drift <= max(unit, Fraction(1, 1000)) and all(b > a for a, b in zip(ticks, ticks[1:]))
    a = stream(info, "audio")
    duration = float(a["duration"]) if a and "duration" in a else None
    return dict(fps=str(fps), frames=len(ticks), width=v["width"], height=v["height"],
                cfr=cfr, seconds=float(len(ticks) / fps), max_drift_ms=round(float(drift * 1000), 3),
                video_start=float(v.get("start_time", 0)), audio=bool(a), audio_seconds=duration,
                audio_start=float(a.get("start_time", 0)) if a else None)


def verify(path, fps, count, sound=True):
    v = video_info(path)
    require(v["cfr"] and rate(v["fps"]) == fps and v["frames"] == count, f"帧数或帧率不符 {v}")
    if sound:
        require(v["audio"] and v["audio_seconds"] is not None, "缺少可计时音轨")
        require(abs(v["audio_start"] - v["video_start"]) <= 1 / fps
                and abs(v["audio_seconds"] - v["seconds"]) <= 1 / fps, "音画起点或时长偏差超过一帧")
    return v


def slice_audio(path, first, last, fps, dst):
    start, end = sample(first, fps), sample(last, fps)
    require(end > start >= 0, "音频区间为空")
    ff("-i", local(path), "-map", "0:a:0", "-vn", "-af",
       f"aresample={RATE},atrim=start_sample={start}:end_sample={end},asetpts=PTS-STARTPTS",
       "-ac", 2, "-ar", RATE, "-c:a", "pcm_s16le", "-map_metadata", "-1", dst)
    with wave.open(str(dst), "rb") as audio:
        require(audio.getnframes() == end - start, "音源太短，请提前起点或缩短区间，不自动补静音")
    return end - start


def main_guard(func):
    try:
        func()
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.CalledProcessError,
            wave.Error, EOFError, RuntimeError) as exc:
        print(f"未完成 · {exc}", file=sys.stderr)
        raise SystemExit(1) from None
