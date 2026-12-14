"""Offline contract tests. Only synthetic metadata and mocked services are used."""

import io
import json
import os
import sys
import tempfile
import unittest
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import comfy
import connect
import director
import remote
import settings
import video
from common import read


def invoke(entry, *args):
    stdout = io.StringIO()
    with redirect_stdout(stdout), patch.object(sys, "argv", ["test", *map(str, args)]):
        entry()
    return stdout.getvalue()


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.take = Path(tmp.name)
        self.path = self.take / settings.CONFIG
        self.start_patch(patch.dict(os.environ, {"MV_STUDIO_CONFIG": str(self.path)}, clear=True))
        self.start_patch(patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("network")))
        self.config = read(settings.EXAMPLE)
        self.pilot = read(ROOT / "references/pilot.json")
        self.word = uuid.uuid4().hex
        self.brief = self.take / "brief.txt"
        self.brief.write_text("唱到第二个字时望向镜头", encoding="utf-8")
        self.out = self.take / "new.json"
        self.spec = self.take / "pilot.json"
        self.spec.write_text(json.dumps(self.pilot), encoding="utf-8")
        self.save()

    def start_patch(self, p):
        p.start()
        self.addCleanup(p.stop)

    def save(self):
        self.path.write_text(json.dumps(self.config), encoding="utf-8")

    def cloud(self, mode="custom"):
        v = self.config["video"]
        base = ("https://studio.example/api" if mode == "custom"
                else "https://sample.cn-beijing.maas.aliyuncs.com/api/v1")
        v.update(mode=mode, base_url=base)
        self.save()
        os.environ[settings.key_name(mode)] = self.word
        os.environ.update(MV_IMAGE_URL="https://assets.example/face.png",
                          MV_AUDIO_URL="https://assets.example/voice.wav")
        return v

    def test_init_is_exclusive_and_missing_fields_have_hints(self):
        self.path.unlink()
        invoke(connect.main, "init")
        self.assertEqual(read(self.path), self.config)
        with self.assertRaises(ValueError):
            invoke(connect.main, "init")
        self.assertIn("COMFYUI_URL", invoke(connect.main, "check"))
        with self.assertRaises(SystemExit):
            invoke(connect.main, "check", "--strict")
        os.environ["COMFYUI_URL"] = "https://studio.example"
        self.assertIn("待补充 0 项", invoke(connect.main, "check", "--strict"))

    def test_reject_unknown_config_fields_and_bad_names(self):
        self.config["planner"]["extra"] = self.word
        self.save()
        with self.assertRaises(ValueError) as ctx:
            settings.load()
        self.assertNotIn(self.word, str(ctx.exception))
        self.config = read(settings.EXAMPLE)
        self.config["music"]["server"] = "--option"
        self.save()
        with self.assertRaises(ValueError):
            settings.load()

    def test_suno_host_snippets(self):
        data = json.loads(invoke(connect.main, "suno", "--client", "json"))
        self.assertEqual(data["mcpServers"]["suno"], {"type": "http", "url": settings.SUNO})
        for host in ("dsh", "codex", "claude"):
            self.assertIn(settings.SUNO, invoke(connect.main, "suno", "--client", host))

    def test_planner_preserves_timing_and_limits_payload(self):
        self.config["planner"]["mode"] = "deepseek"
        self.save()
        os.environ[settings.key_name("deepseek")] = self.word
        self.assertNotIn(self.word, invoke(connect.main, "check"))
        with patch.object(director, "exchange") as api:
            invoke(director.main, self.brief, "--base", self.spec)
            api.assert_not_called()
            api.return_value = {"choices": [{"message": {"content": '{"prompt":"看向镜头"}'}}]}
            invoke(director.main, self.brief, "--base", self.spec, "--out", self.out, "--send")
            with self.assertRaises(ValueError):
                invoke(director.main, self.brief, "--base", self.spec, "--out", self.out, "--send")
            api.assert_called_once()
            self.assertEqual(api.call_args.args[0], "https://api.deepseek.com/chat/completions")
            request = api.call_args.kwargs["body"]
            sent = json.loads(request["messages"][1]["content"])
            self.assertEqual(set(sent), {"brief", "seconds", "aspect"})
            self.assertEqual(sent["seconds"], 4.8125)
            self.assertEqual(read(self.out), dict(self.pilot, prompt="看向镜头"))
            self.assertNotIn(self.word, self.out.read_text(encoding="utf-8"))

    def test_local_direction_rejects_changed_timing(self):
        reply = self.take / "reply.json"
        reply.write_text('{"prompt":"soft light","fps":32}', encoding="utf-8")
        args = [self.brief, "--reply", reply, "--out", self.out]
        with self.assertRaises(ValueError):
            invoke(director.main, *args)
        self.assertFalse(self.out.exists())
        reply.write_text('{"prompt":"soft light"}', encoding="utf-8")
        invoke(director.main, *args)
        self.assertEqual(read(self.out), dict(self.pilot, prompt="soft light"))

    def test_protected_endpoints_and_download(self):
        with self.assertRaises(ValueError):
            settings.planner_url({"mode": "deepseek", "base_url": "https://studio.example"})
        with self.assertRaises(ValueError):
            settings.video_url({"mode": "bailian", "base_url": "https://studio.example"})
        with self.assertRaises(ValueError):
            settings.comfy_url({"auth": "bearer", "url": "http://studio.example"})
        with self.assertRaises(ValueError):
            settings.endpoint("https://studio.example/?q=" + self.word)
        with self.assertRaises(ValueError):
            remote.exchange("https://media.example/movie.mp4", key=self.word, dest=self.out)
        self.assertIsNone(remote.NoRedirect().redirect_request(None))

    def test_read_only_probes(self):
        self.config["planner"]["mode"] = "deepseek"
        self.save()
        os.environ[settings.key_name("deepseek")] = self.word
        with patch.object(remote, "exchange") as api:
            api.return_value = {"data": [{"id": self.config["planner"]["model"]}]}
            invoke(connect.main, "probe", "deepseek")
            api.assert_called_once_with("https://api.deepseek.com/models", key=self.word)
        os.environ["COMFYUI_URL"] = "https://studio.example"
        graph = read(ROOT / "workflows/wan-s2v.json")
        with patch.object(comfy.Client, "request") as api:
            api.return_value = {node["class_type"]: {} for node in graph.values()}
            invoke(connect.main, "probe", "comfyui")
            api.assert_called_once_with("/object_info")

    def test_cloud_plan_and_unconfirmed_submit_are_local(self):
        for mode in ("bailian", "custom"):
            self.cloud(mode)
            with patch.object(video, "exchange") as api:
                for action in ("plan", "submit"):
                    text = invoke(video.main, action, self.take)
                    self.assertNotIn(self.word, text)
                    self.assertNotIn(os.environ["MV_IMAGE_URL"], text)
                api.assert_not_called()
                self.assertFalse((self.take / "submission.json").exists())

    def test_bailian_shape_and_pending(self):
        v = self.cloud("bailian")
        spec = video.mapping(v)
        with self.assertRaises(ValueError):
            video.payload(v, spec, dict(self.pilot, frames=320))
        with patch.object(video, "exchange") as api:
            api.return_value = {"output": {"task_id": "shot-a"}}
            invoke(video.main, "submit", self.take, "--send")
            self.assertEqual(api.call_args.kwargs["extra"], {"X-DashScope-Async": "enable"})
            body = api.call_args.kwargs["body"]
            self.assertEqual(set(body), {"model", "input", "parameters"})
            self.assertEqual(set(body["input"]), {"image_url", "audio_url"})
            api.return_value = {"output": {"task_status": "RUNNING"}}
            with self.assertRaisesRegex(ValueError, "receive"):
                invoke(video.main, "receive", self.take)
            self.assertEqual(api.call_args.args, (v["base_url"] + "/tasks/shot-a",))
            self.assertEqual(api.call_count, 2)

    def test_timeout_keeps_submission_guard(self):
        self.cloud()
        with patch.object(video, "exchange", side_effect=ValueError("timeout")) as api:
            for _ in range(2):
                with self.assertRaises(ValueError):
                    invoke(video.main, "submit", self.take, "--send")
            api.assert_called_once()
        self.assertTrue((self.take / "submission.json").exists())
        self.assertFalse((self.take / "job.json").exists())

    def test_receive_once_no_credentials_on_download(self):
        v = self.cloud()
        with patch.object(video, "exchange", return_value={"data": {"id": 15}}) as api:
            invoke(video.main, "submit", self.take, "--send")
            self.assertEqual(api.call_args.kwargs["body"]["duration"], 4.8125)
        for name in ("job.json", "submission.json"):
            receipt = (self.take / name).read_text(encoding="utf-8")
            self.assertNotIn(self.word, receipt)
            self.assertNotIn(os.environ["MV_AUDIO_URL"], receipt)

        def reply(url, **kwargs):
            if "dest" in kwargs:
                self.assertEqual(set(kwargs), {"dest"})
                kwargs["dest"].write_bytes(b"\x00\x00\x00\x0cftypisom")
                return
            self.assertEqual(url, v["base_url"] + "/jobs/15")
            return {"data": {"status": "succeeded", "video_url": "https://studio.example/show.mp4"}}

        with patch.object(video, "exchange", side_effect=reply) as api, \
                patch.object(video, "video_info", return_value={"frames": 77}):
            invoke(video.main, "receive", self.take)
            invoke(video.main, "receive", self.take)
            self.assertEqual(api.call_count, 2)
        self.assertTrue((self.take / "result-01.mp4").is_file())

    def test_download_host_and_mapping(self):
        v = self.cloud()
        spec = video.mapping(v)
        url = "https://media.example/movie.mp4"
        with self.assertRaises(ValueError):
            video.media_url(url, download=True, config=v, spec=spec)
        spec["download_hosts"] = ["media.example"]
        self.assertEqual(video.media_url(url, download=True, config=v, spec=spec), url)
        self.assertEqual(video.lookup({"data": [{"file": url}]}, "data.0.file"), url)
        spec["body"]["extra"] = "{{unknown}}"
        with self.assertRaises(ValueError):
            video.payload(v, spec, self.pilot)

    def test_release_review_marks(self):
        marks = read(ROOT / "references/play-it-louder.review.json")
        self.assertEqual(marks["schema"], "mv-review/1")
        self.assertEqual((marks["frames"], marks["fps"]), (3290, "24"))
        self.assertEqual(len(marks["notes"]), 6)
        for n in marks["notes"]:
            self.assertTrue(0 <= n["frame"] < marks["frames"])
            self.assertAlmostEqual(n["frame"] / 24, n["seconds"], places=6)


if __name__ == "__main__":
    unittest.main()
