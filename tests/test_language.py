"""Run without downloading models or using a microphone."""

from pathlib import Path
import sys, unittest
import tempfile
import threading
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import numpy as np
import recognizer as d
import datafiles as files
import capture


class Language(unittest.TestCase):
    def test_local_names(self):
        for before, expected in [
            ("明天从忙市去瑞里。", "明天从芒市去瑞丽。"),
            ("到章奉镇。", "到章凤镇。"),
            ("从盈江去凉河。", "从盈江去梁河。"),
            ("瑞丽解告口岸", "瑞丽姐告口岸"),
            ("德红忙市机场", "德宏芒市机场"),
            ("明天克芒市。", "明天去芒市。"),
            ("我们克盈江。", "我们去盈江。"),
            ("从瑞丽去碗丁镇。", "从瑞丽去畹町镇。"),
            ("德洪傣族景颇族自治州", "德宏傣族景颇族自治州"),
            ("去遮坊镇", "去遮放镇"),
            ("打开Bledner做个模型。", "打开 Blender 做个模型。"),
            ("这份文件保存成点blend格式。", "这份文件保存成.blend格式。"),
        ]:
            with self.subTest(before=before):
                self.assertEqual(d.normalize(before), expected)

    def test_keep_ordinary_language(self):
        for text in (
            "想要两盒茶。",
            "我得去忙事情了。",
            "这把刀很锐利。",
            "今天吃两盒饼干。",
            "两克芒市产的茶叶。",
            "这家店风评不错。",
            "广东省河源市龙川县。",
            "原文件名是 demo.blend",
            "音频 codecs 和 Python 模块。",
            "我妈妈今天回家。",
            "慢慢走。",
            "麦麦",
            "么么",
        ):
            with self.subTest(text=text):
                self.assertEqual(d.normalize(text), text)

    def test_aligned_hypotheses(self):
        combine = d.reconcile_place
        self.assertEqual(
            combine("从瑞丽去解告口岸。", "从瑞丽去解放口岸。"), "从瑞丽去姐告口岸。"
        )
        for a, b in [
            ("去姐告口岸。", "去解放口岸。"),
            ("从瑞丽去姐告口岸。", "从瑞丽去畹町口岸。"),
            ("德宏的芒市机场", "德宏的北京机场"),
            ("去瑞丽看看。", "去解放路买菜。"),
        ]:
            self.assertEqual(combine(a, b), b)

    def test_dictionary(self):
        words, rules = d.dictionary("芒仕=芒市\n大金塔")
        self.assertEqual(words, ("芒市", "大金塔"))
        self.assertEqual(d.normalize("芒仕", rules), "芒市")
        for bad in (
            "一=两个",
            "没写完=",
            "错误=多=次",
            "x" * 25,
            "\n".join(["太多"] * 26),
        ):
            with self.assertRaises(ValueError):
                d.dictionary(bad)

    def test_audio(self):
        for hz in (16000, 24000, 44100, 48000):
            x = np.arange(hz)
            voice = (np.sin(2 * np.pi * x * 300 / hz) * 5000).astype("<i2")
            mono = capture.to_16k(voice.tobytes(), hz)
            stereo = capture.to_16k(np.repeat(voice, 2).tobytes(), hz, 2)
            self.assertEqual(len(mono), 16000)
            self.assertTrue(np.array_equal(mono, stereo))
            self.assertIsNone(d.features(mono))
        self.assertIsNone(d.features(np.zeros(24000)))
        self.assertIsNone(d.features(np.random.default_rng(5).normal(0, 180, 24000)))

    def test_no_data_on_cancel(self):
        session = capture.Recording()
        session.stop(True)
        with (
            patch.object(
                capture.sd, "query_devices", return_value={"default_samplerate": 16000}
            ),
            patch.object(capture.sd, "check_input_settings"),
            patch.object(capture.sd, "RawInputStream") as start,
        ):
            self.assertEqual(len(session.read()), 0)
            start.assert_not_called()

    def test_bad_model_never_installs(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "demo.tar.bz2"
            p.write_bytes(b"bad")
            target = Path(td) / "models"
            with self.assertRaises(ValueError):
                files.install_plus(p, target, lambda *args: None, threading.Event())
            self.assertFalse(target.exists())

    def test_prefs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with (
                patch.object(files, "USER", root),
                patch.object(files, "PREFS", root / "settings.json"),
            ):
                files.save(dict(files.DEFAULTS, vocab="口岸", transcript="not saved"))
                self.assertEqual(files.prefs()["vocab"], "口岸")
                self.assertNotIn("transcript", files.PREFS.read_text())
                files.PREFS.write_text("[")
                self.assertEqual(files.prefs(), files.DEFAULTS)


if __name__ == "__main__":
    unittest.main()
