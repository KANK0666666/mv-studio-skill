"""Flag uneven motion and make a conservative, reversible test pass on a short cut."""

import argparse
import csv
import json
import subprocess
from collections import deque
from pathlib import Path

from common import local, main_guard, output, rate, require, verify, video_info

try:
    import cv2 as cv
    import numpy as np
except ImportError:
    raise SystemExit("返修功能需要 numpy 和 opencv-python-headless，请参阅安装说明") from None


def box(text, w, h):
    if not text:
        return 0, 0, w, h
    x, y, width, height = map(int, text.split(","))
    require(0 <= x < x + width <= w and 0 <= y < y + height <= h and min(width, height) >= 16,
            "ROI 用左上角 x,y,宽,高，须在画面内且至少 16×16")
    return x, y, width, height


def frames(path, w, h):
    pipe = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-noautorotate", "-i", str(path),
                             "-map", "0:V:0", "-fps_mode", "passthrough", "-f", "rawvideo",
                             "-pix_fmt", "bgr24", "pipe:1"], stdout=subprocess.PIPE)
    try:
        while data := pipe.stdout.read(w * h * 3):
            require(len(data) == w * h * 3, "视频解码不完整")
            yield np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
        require(pipe.wait() == 0, "视频解码失败")
    finally:
        pipe.stdout.close()
        if pipe.poll() is None:
            pipe.terminate()
        pipe.wait()


def gray(frame):
    return cv.cvtColor(frame, cv.COLOR_BGR2GRAY)


def flow(a, b):
    h, w = a.shape
    ratio = min(1.0, 720 / max(h, w))
    if ratio < 1:
        size = (max(16, round(w * ratio)), max(16, round(h * ratio)))
        a, b = (cv.resize(f, size, interpolation=cv.INTER_AREA) for f in (a, b))
    if min(a.shape) >= 48:
        # Multi-scale matching helps with short displacements larger than one texture period.
        vec = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(a, b, None)
    else:
        vec = cv.calcOpticalFlowFarneback(a, b, None, 0.5, 4, 19, 3, 5, 1.1, 0)
    if ratio < 1:
        vec = cv.resize(vec, (w, h)) * np.float32([w / size[0], h / size[1]])
    return vec


def norm(vec):
    return cv.magnitude(vec[:, :, 0], vec[:, :, 1])


def scan(a, source, v, roi):
    x, y, w, h = roi
    prev, shot, rows = None, 0, []
    for i, frame in enumerate(frames(source, v["width"], v["height"])):
        cur = gray(frame[y:y+h, x:x+w])
        if i in a.cuts:
            shot += 1
        if prev is not None and i not in a.cuts:
            diff = cv.absdiff(cur, prev)
            p = float(np.percentile(norm(flow(prev, cur)), 92))
            rows.append((shot, i, p, float(diff.mean())))
        prev = cur
    require(len(rows) == v["frames"] - 1 - len(a.cuts), "帧数与切点不一致")
    flags = []
    with output(a.out) as dst, dst.open("x", encoding="utf-8-sig", newline="") as f:
        csvout = csv.writer(f)
        csvout.writerow(["shot", "from_frame", "to_frame", "p92_px", "nearby_median_px", "luma_change", "review"])
        for k, (shot, i, p, change) in enumerate(rows):
            nearby = [m for s, j, m, _ in rows[max(0, k-5):k+6] if s == shot and i != j]
            moving = [m for m in nearby if m > 0.5]
            base = float(np.median(moving or nearby)) if nearby else p
            reason = ""
            if change > 32:
                reason = "flash-or-cut"
            elif p > max(2, 2.25 * base):
                reason = "fast"
            elif change < 0.15 and base > 0.8 and k > 0 and rows[k - 1][0] == shot and rows[k - 1][2] > 0.8:
                reason = "hold"
            if reason:
                flags.append(f"F{i} {reason}")
            csvout.writerow([shot + 1, i - 1, i, round(p, 3), round(base, 3), round(change, 3), reason])
    print(f"{len(flags)} 个候选，非自动判错。", " / ".join(flags[:12]))


def feather(w, h):
    y, x = np.mgrid[:h, :w].astype(np.float32)
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    weight = np.clip(edge / max(4, min(32, min(w, h) * 0.15)), 0, 1)
    return x, y, weight * weight * (3 - 2 * weight)


def move(frame, grid, vec, factor):
    x, y, _ = grid
    return cv.remap(frame, x - factor * vec[:, :, 0], y - factor * vec[:, :, 1],
                    cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101)


def fix_one(before, mid, after, grid, jump, shutter):
    """Interpolate only short reliable vectors. Never mix two adjacent RGB frames."""
    current = gray(mid)
    ahead = flow(current, gray(after))
    back = flow(current, gray(before))
    patch = mid.astype(np.float32)
    if jump:
        toward = ahead if jump > 0 else back
        speed = norm(toward)
        # Limit displacements near occlusions and leave still pixels alone.
        weight = np.clip((speed - 0.25) / 1.5, 0, 1) * np.clip((36 - speed) / 12, 0, 1)
        distance = np.minimum(abs(jump), 3.0 / np.maximum(0.01, speed))
        warped = move(mid, grid, toward, distance)
        patch += (warped.astype(np.float32) - patch) * weight[..., None]
    if shutter:
        velocity = (ahead - back) * 0.5
        speed = norm(velocity)
        agreement = np.clip(1 - norm(ahead + back) / (speed * 1.6 + 1.0), 0, 1)
        changed = np.maximum(cv.absdiff(current, gray(before)), cv.absdiff(current, gray(after)))
        motion = np.clip(cv.GaussianBlur(changed, (7, 7), 0).astype(np.float32) / 16, 0, 1)
        mask = np.clip((speed - 1.0) / 3.0, 0, 1) * agreement * motion
        scale = np.minimum(shutter * 0.5, 6.0 / np.maximum(0.01, speed))
        samples = sum(move(patch, grid, velocity, t * scale) for t in np.linspace(-1, 1, 9, dtype=np.float32)) / 9
        patch += (samples - patch) * mask[..., None]
    mixed = mid + (patch - mid) * grid[2][..., None]
    return np.rint(mixed).clip(0, 255).astype(np.uint8)


def fix(a, source, v, roi):
    require(Path(a.out).suffix.lower() == ".mp4", "返修输出需为 .mp4")
    require(a.roi and (a.jump or a.blur), "请给出 --roi 和至少一种操作")
    require(0 < a.shutter <= 1 and 0 < a.strength <= 0.33, "快门比例应在 (0,1]，位移比例在 (0,0.33]")
    n, fps = v["frames"], rate(v["fps"])
    start, end = a.blur if a.blur else (0, 0)
    require(not a.blur or 0 <= start < end <= n, "模糊区间越界")
    require(all(0 <= i < n for i in a.protect), "保护帧越界")
    require(all(1 < j < n - 1 and j not in a.cuts and j-1 not in a.cuts and j+1 not in a.cuts
                for j in a.jump), "微跳必须位于镜头内部，不能跨切点")
    require(all(j + 1 not in a.jump for j in a.jump), "相邻跳点需要逐个检查")
    x, y, w, h = roi
    area = np.s_[y:y+h, x:x+w]
    grid = feather(w, h)
    buf = deque(maxlen=3)
    touched = 0
    with output(a.out) as dst:
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "bgr24",
               "-video_size", f"{v['width']}x{v['height']}", "-framerate", str(fps), "-i", "pipe:0",
               "-i", str(source), "-map", "0:v:0", "-map", "1:a:0?", "-map_metadata", "-1", "-map_chapters",
               "-1", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "copy",
               "-movflags", "+faststart", str(dst)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for i, frame in enumerate(frames(source, v["width"], v["height"])):
                buf.append(frame)
                if i == 0:
                    encoder.stdin.write(frame.tobytes())
                elif i >= 2:
                    j = i - 1
                    now = buf[1]
                    jump = a.strength if i in a.jump else (-a.strength if j in a.jump else 0)
                    shutter = a.shutter if start <= j < end else 0
                    if (jump or shutter) and j not in a.protect and j not in a.cuts and i not in a.cuts:
                        fixed = fix_one(*(b[area] for b in buf), grid, jump, shutter)
                        if not np.array_equal(fixed, now[area]):
                            now = now.copy()
                            now[area] = fixed
                            touched += 1
                    encoder.stdin.write(now.tobytes())
            if n > 1:
                encoder.stdin.write(buf[-1].tobytes())
            encoder.stdin.close()
            require(encoder.wait() == 0, "返修编码失败，检查音频是否兼容 MP4")
        require(touched, "没有像素符合条件。先检查 ROI、动作方向与保护帧，不导出空改动")
        result = verify(dst, fps, n, sound=v["audio"])
    print(json.dumps({"processed": touched, **result}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for name, func in (("scan", scan), ("fix", fix)):
        p = sub.add_parser(name)
        p.add_argument("source")
        p.add_argument("--out", required=True)
        p.add_argument("--cuts", nargs="+", type=int, default=[], help="各新镜头首帧，不含 0")
        p.add_argument("--roi", help="x,y,w,h")
        p.set_defaults(func=func)
        if name == "fix":
            p.add_argument("--jump", type=int, nargs="+", default=[], help="跳变后一帧的编号")
            p.add_argument("--protect", type=int, nargs="+", default=[], help="不得形变的帧")
            p.add_argument("--blur", type=int, nargs=2, metavar=("START", "END"))
            p.add_argument("--strength", type=float, default=0.18)
            p.add_argument("--shutter", type=float, default=0.45)
    a = parser.parse_args()
    src = local(a.source)
    v = video_info(src)
    require(v["cfr"], "请先转为固定帧率")
    a.cuts = set(a.cuts)
    require(all(0 < c < v["frames"] for c in a.cuts), "切点超界")
    a.func(a, src, v, box(a.roi, v["width"], v["height"]))


if __name__ == "__main__":
    main_guard(main)
