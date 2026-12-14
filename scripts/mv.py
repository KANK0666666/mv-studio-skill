"""Build a reference sheet, a pilot take or a normal-speed cut. No remote calls."""

import argparse
import csv
import json
import shutil
import tempfile
from pathlib import Path

from common import (ff, identifier, integer, local, main_guard, nearest, output, probe, rate,
                    read, require, slice_audio, stream, validate_pilot, verify, video_info, write)


def board(a):
    src = local(a.source)
    v = video_info(src)
    require(v["cfr"], "参考片为可变帧率，请先统一帧率")
    n = integer(a.tiles, "tiles", 1, 64)
    count = min(v["frames"], n)
    frames = [i * (v["frames"] - 1) // max(count - 1, 1) for i in range(count)]
    selection = "+".join(f"eq(n,{frame})" for frame in frames)
    dst = Path(a.out)
    dst.mkdir(parents=True, exist_ok=False)
    rows = (len(frames) + 3) // 4
    ff("-i", src, "-an", "-vf",
       f"select='{selection}',scale=384:216:force_original_aspect_ratio=decrease,"
       f"pad=384:216:(ow-iw)/2:(oh-ih)/2,tile=4x{rows}:nb_frames={len(frames)}:padding=4",
       "-frames:v", 1, "-q:v", 2, "-update", 1, dst / "board.jpg")
    with (dst / "board.csv").open("x", encoding="utf-8-sig", newline="") as out:
        rows = csv.writer(out)
        rows.writerow(["格号", "参考帧", "秒", "景别 / 机位", "光线", "动作起落", "声音线索", "切镜理由", "原创替换"])
        for i, f in enumerate(frames):
            rows.writerow([i + 1, f, f"{float(f / rate(v['fps'])):.4f}", "", "", "", "", "", ""])
    print(f"{len(frames)} 格，按从左至右、从上至下填写 board.csv。采样格不等于切点。")


def prepare(a):
    p = read(a.plan)
    fps = validate_pilot(p)
    pic, song, dst = local(a.image), local(a.song), Path(a.out).absolute()
    require(stream(probe(pic), "video"), "需要静态参考图")
    require(stream(probe(song), "audio"), "音源没有音轨")
    require(not dst.exists(), "请为试唱选择一个新目录")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as stage:
        take = Path(stage) / "take"
        take.mkdir()
        # Match the final crop before sending the reference. No source metadata.
        w, h = p["width"], p["height"]
        ff("-i", pic, "-map", "0:V:0", "-frames:v", 1, "-an", "-vf",
           f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1",
           "-pix_fmt", "rgb24", "-map_metadata", "-1", "-update", 1, take / "face.png")
        count = slice_audio(song, p["start_frame"], p["start_frame"] + p["frames"], fps, take / "voice.wav")
        write(take / "pilot.json", {k: p[k] for k in (
            "schema", "shot", "fps", "start_frame", "frames", "width", "height", "seed", "prompt", "lyric"
        ) if k in p})
        require(not dst.exists(), "目录已存在")
        take.rename(dst)
    print(f"{p['shot']} · {p['frames']} 帧 / {fps} fps · {count} 采样。先检查 face.png 的嘴和下巴。")


def edit(a):
    spec = local(a.plan)
    p = read(spec)
    require(p.get("schema") == "mv-edit/1", "需要 mv-edit/1 剪辑表")
    fps = rate(p["fps"])
    w, h = [integer(p[k], k, 16, 8192) for k in ("width", "height")]
    require(w % 2 == h % 2 == 0, "输出尺寸必须为偶数")
    music = local(spec.parent / p["music"])
    offset = integer(p.get("music_start", 0), "music_start")
    n = 0
    ids, filters, args, cache = set(), [], [], {}
    require(isinstance(p["shots"], list) and p["shots"], "剪辑表没有镜头")
    for i, shot in enumerate(p["shots"]):
        name = identifier(shot["id"])
        require(name not in ids, "镜号重复")
        ids.add(name)
        src = local(spec.parent / shot["file"])
        if src not in cache:
            cache[src] = video_info(src)
        v = cache[src]
        native = rate(v["fps"])
        require(v["cfr"], f"{name} 为可变帧率，请先转换")
        start = integer(shot["start"], "start")
        end = integer(shot["end"], "end", 1)
        first = integer(shot["source_in"], "source_in")
        require(n == start < end, f"{name} 时间线不连续或镜长为零")
        count = end - start
        require((v["frames"] - first) / native >= count / fps,
                f"{name} 原速素材不足，请换入点或调整镜长")
        if "event" in shot:
            event = shot["event"]
            src_frame = integer(event["source"], "event.source")
            anchor = integer(event["timeline"], "event.timeline")
            projected = start + nearest((src_frame - first) * fps / native)
            require(first <= src_frame < v["frames"] and start <= anchor < end and projected == anchor,
                    f"{name} 动作估计在 F{projected}，目标 F{anchor}。优先调整 source_in。")
        args += ["-i", src]
        # Rebuild timestamps at the original cadence. Convert frame rate without changing speed.
        filters.append(
            f"[{i}:V:0]trim=start_frame={first},setpts=PTS-STARTPTS,"
            f"fps={fps}:start_time=0:round=near:eof_action=pass,trim=end_frame={count},"
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,"
            f"format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v{i}]"
        )
        n = end
    j = len(ids)
    filters.append("".join(f"[v{i}]" for i in range(j)) +
                   f"concat=n={j}:v=1:a=0,settb=expr={fps.denominator}/{fps.numerator},setpts=N[out]")
    require(Path(a.out).suffix.lower() == ".mp4", "请使用 .mp4 输出")
    with output(a.out) as dst:
        mix = dst.parent / "audio.wav"
        slice_audio(music, offset, offset + n, fps, mix)
        ff(*args, "-i", mix, "-filter_complex", ";".join(filters), "-map", "[out]", "-map",
           f"{j}:a:0", "-map_metadata", "-1", "-map_chapters", "-1", "-r", fps, "-c:v", "libx264",
           "-crf", 16, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", dst)
        result = verify(dst, fps, n)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def check(a):
    data = video_info(a.source)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    require(data["cfr"], "发现可变帧率或时间戳异常")
    if a.fps is not None:
        require(rate(a.fps) == rate(data["fps"]), "目标帧率不匹配")
    if a.frames is not None:
        require(data["frames"] == a.frames, "目标总帧数不匹配")
    if a.sound:
        verify(a.source, rate(data["fps"]), data["frames"])


def doctor(_):
    for exe in ("ffmpeg", "ffprobe"):
        require(shutil.which(exe), f"找不到 {exe}")
    from common import run
    encoders = run(["ffmpeg", "-hide_banner", "-encoders"], capture=True)
    require(b"libx264" in encoders and b" aac " in encoders, "FFmpeg 需要 libx264 和 AAC 编码器")
    print("FFmpeg / ffprobe / libx264 / AAC 可用")
    try:
        import cv2
        import numpy
        print("可选返修依赖", cv2.__version__, numpy.__version__)
    except ImportError:
        print("未安装可选返修依赖，其余命令可用")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    sub.add_parser("doctor").set_defaults(func=doctor)
    b = sub.add_parser("board", help="参考片采样网格和 CSV")
    b.add_argument("source")
    b.add_argument("--tiles", type=int, default=16)
    b.add_argument("--out", required=True)
    b.set_defaults(func=board)
    p = sub.add_parser("prepare", help="从试唱参数生成对齐的参考图和歌声切片")
    p.add_argument("plan")
    p.add_argument("--image", required=True)
    p.add_argument("--song", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=prepare)
    e = sub.add_parser("edit", help="按剪辑表原速剪接，统一使用歌曲母带")
    e.add_argument("plan")
    e.add_argument("--out", required=True)
    e.set_defaults(func=edit)
    c = sub.add_parser("check", help="逐帧检查时间戳，可核对交付目标")
    c.add_argument("source")
    c.add_argument("--frames", type=int)
    c.add_argument("--fps")
    c.add_argument("--sound", action="store_true")
    c.set_defaults(func=check)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main_guard(main)
