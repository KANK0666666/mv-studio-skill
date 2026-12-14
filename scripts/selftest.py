"""Offline rehearsal. Generate throwaway test patterns, never upload or queue a job."""

import argparse
import importlib.util
import sys
import tempfile
import wave
from pathlib import Path

from common import ROOT, ff, main_guard, read, require, run, verify, write
from comfy import compile_graph


def call(name, *args):
    run([sys.executable, "-B", ROOT / "scripts" / name, *args])


def clip(out, source):
    ff("-f", "lavfi", "-i", source, "-an", "-c:v", "libx264", "-crf", 16, "-pix_fmt", "yuv420p", out)


def audio_packets(path):
    return run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-c:a", "copy",
                "-f", "hash", "-hash", "sha256", "-"], capture=True)


def check_contact(path):
    """The block reaches y=271 immediately above the line, first at F84."""
    # Probe a single row, avoiding internal grid lines and background.
    row = run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf",
               "trim=start_frame=83:end_frame=86,setpts=PTS-STARTPTS,format=gray,crop=8:1:276:271",
               "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture=True)
    require(len(row) == 24 and max(row[:8]) < 120 and min(row[8:]) > 140,
            "测试方块没有在 F84 首次触线，请核对剪辑入点或帧率")


def exercise(work, skip_repair):
    print("① 生成测试信号，不使用真实人物或歌曲", flush=True)
    call("mv.py", "doctor")
    ff("-f", "lavfi", "-i",
       "aevalsrc=0.15*sin(2*PI*440*t)*exp(-32*mod(t\\,0.5)):s=48000:d=8",
       "-c:a", "pcm_s16le", work / "mix.wav")
    clip(work / "voice.mp4", "testsrc2=size=640x360:rate=16:duration=5")
    clip(work / "wide.mp4", "testsrc2=size=640x360:rate=24:duration=3,hflip")
    # A moving block has one deliberate displacement, then reaches the line at source F18.
    clip(work / "detail.mp4",
         "color=c=0x202821:s=640x360:r=24:d=2,drawgrid=w=40:h=40:t=1:c=0x374137,"
         "drawbox=x=230:y=272:w=180:h=4:c=0xf37350:t=fill[bg];"
         "color=c=0xcbee75:s=96x64:r=24:d=2,drawgrid=w=16:h=16:t=2:c=0x506131[block];"
         "[bg][block]overlay=x=272:y='52+min(192*t,144)+if(gte(t,0.57),12,0)':shortest=1")
    ff("-i", work / "voice.mp4", "-frames:v", 1, "-update", 1, work / "test.png")
    print("② 检查采样、裁切、音频采样点和两份节点表", flush=True)
    call("mv.py", "board", work / "detail.mp4", "--out", work / "board", "--tiles", 8)
    take = work / "pilot"
    call("mv.py", "prepare", ROOT / "references/pilot.json", "--image", work / "test.png",
         "--song", work / "mix.wav", "--out", take)
    with wave.open(str(take / "voice.wav"), "rb") as audio:
        require(audio.getnframes() == 231000 and audio.getframerate() == 48000, "切片时长有误")
    for template in ("wan-s2v", "check"):
        graph = compile_graph(ROOT / "workflows" / f"{template}.json", read(take / "pilot.json"),
                              "face.png", "voice.wav")
        require("{{" not in str(graph), "存在未展开的参数")
        for node in graph.values():
            for value in node["inputs"].values():
                if isinstance(value, list):
                    require(value[0] in graph, "存在断开的节点连线")
        write(take / f"{template}.json", graph)
    print("③ 混合两种源帧率，核对原速事件 F18 → F84", flush=True)
    plan = read(ROOT / "references/edit.json")
    plan.update(width=640, height=360)
    write(work / "edit.json", plan)
    film = work / "cut.mp4"
    call("mv.py", "edit", work / "edit.json", "--out", film)
    verify(film, 24, 168)
    check_contact(film)
    if not skip_repair and all(importlib.util.find_spec(x) for x in ("numpy", "cv2")):
        print("④ 普查和局部返修，保留 F84 和音轨", flush=True)
        fixed = work / "fixed.mp4"
        common = [film, "--cuts", 72, 108, "--roi", "240,70,160,230"]
        call("repair.py", "scan", *common, "--out", work / "motion.csv")
        call("repair.py", "fix", *common, "--jump", 80, "--blur", 75, 86, "--protect", 84, "--out", fixed)
        verify(fixed, 24, 168)
        check_contact(fixed)
        require(audio_packets(film) == audio_packets(fixed), "返修前后音轨发生变化")
        print("已核对音轨内容一致")
    else:
        print("跳过可选返修。可安装 numpy、opencv-python-headless 后重试。")
    print("离线测试通过。未连接生成实例，也未验证演唱质量。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo", type=Path, help="保存供网页练习的素材，必须是新目录")
    p.add_argument("--skip-repair", action="store_true")
    a = p.parse_args()
    if a.demo:
        a.demo.mkdir(parents=True, exist_ok=False)
        exercise(a.demo.resolve(), a.skip_repair)
    else:
        with tempfile.TemporaryDirectory() as name:
            exercise(Path(name), a.skip_repair)


if __name__ == "__main__":
    main_guard(main)
