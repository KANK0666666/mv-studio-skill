"""Use existing music or a replacement shot, or invoke a trusted Python adapter."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from common import identifier, local, main_guard, output, probe, read, require, stream, video_info


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=("music", "retake"))
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="已取得的成品")
    source.add_argument("--adapter", type=Path, help="可信的外部 Python 脚本")
    cli.add_argument("--request", type=Path)
    cli.add_argument("--run", action="store_true", help="实际运行外部适配器，可能产生费用")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    require(not args.out.exists(), "输出已存在")
    if args.adapter:
        adapter = local(args.adapter)
        require(adapter.suffix == ".py" and args.request, "请选择 Python 适配器并指定 --request")
        data = read(args.request)
        require(data.get("schema") == "mv-request/1" and data.get("kind") == args.kind, "请求类型不符")
        identifier(data["id"])
        require(isinstance(data.get("brief"), str) and data["brief"].strip(), "需要 brief")
        if not args.run:
            print("请求格式通过。未调用适配器，也未提交任务。")
            return
        result = subprocess.run([sys.executable, str(adapter)], input=json.dumps(data), text=True,
                                encoding="utf-8", cwd=local(args.request).parent, capture_output=True)
        require(result.returncode == 0, "外部适配器失败，请先核对上游状态，不自动重试")
        obj = json.loads(result.stdout)
        require(isinstance(obj, dict) and obj.get("id") == data["id"], "适配器回执编号不符")
        src = local(local(args.request).parent / obj["file"])
    else:
        src = local(args.file)
    require(src.suffix.lower() == args.out.suffix.lower(), "此步骤无损复制，请保持扩展名一致")
    allowed = (".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg") if args.kind == "music" else (
        ".mp4", ".mov", ".mkv", ".webm")
    require(src.suffix.lower() in allowed, "不支持该媒体格式")
    if args.kind == "music":
        require(stream(probe(src), "audio"), "成品缺少音轨")
    else:
        meta = video_info(src)
        require(meta["cfr"], "补镜需要固定帧率")
        print(json.dumps(meta, ensure_ascii=False))
    with output(args.out) as dst:
        shutil.copyfile(src, dst)
    print("已导入", args.out.name)


if __name__ == "__main__":
    main_guard(main)
