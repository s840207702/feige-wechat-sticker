"""用程序画的小人测试本地处理，不需要生图，也不联网。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sticker.py"
sys.path.insert(0, str(SCRIPT.parent))
import sticker  # noqa: E402

GREEN = (0, 255, 0)


def person(d, x, y, lift=0):
    """在 (x, y) 站一个小人，lift 是右手抬起的高度。y 是脚底。"""
    d.ellipse((x - 40, y - 180, x + 40, y - 100), fill=(240, 200, 170))
    d.rectangle((x - 30, y - 105, x + 30, y), fill=(90, 90, 160))
    d.line((x + 25, y - 85, x + 75, y - 60 - lift), fill=(240, 200, 170), width=18)


def grid(path, row_shift=0):
    im = Image.new("RGB", (900, 900), GREEN)
    d = ImageDraw.Draw(im)
    for i, lift in enumerate((0, 20, 40, 60, 80, 60, 40, 20, 0)):
        person(d, i % 3 * 300 + 150, i // 3 * 300 + 250 - (i // 3) * row_shift, lift)
    im.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name) / "作品 目录"      # 中文和空格路径也要能用
        (self.work / "raw").mkdir(parents=True)
        grid(self.work / "raw/01.png")
        self.config()

    def config(self, **extra):
        item = {"id": "01", "text": "收到", "meaning": "收到", "source": "raw/01.png", **extra}
        cfg = {"name": "测试表情", "intro": "一句介绍", "copyright": "作者", "stickers": [item]}
        (self.work / "stickers.json").write_text(json.dumps(cfg, ensure_ascii=False), "utf-8")

    def run_cli(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


class BuildTest(Base):
    def test_gif_meets_spec(self):
        code, log = self.run_cli("build", self.work)
        self.assertEqual(code, 0, log)
        path = self.work / "out/gif/01.gif"
        self.assertLessEqual(path.stat().st_size, 500 * 1024)
        with Image.open(path) as im:
            self.assertEqual(im.size, (240, 240))
            self.assertGreaterEqual(im.n_frames, 5)
            self.assertEqual(im.info["loop"], 0)
            self.assertEqual(im.convert("RGBA").getpixel((0, 0))[3], 0)
        self.assertTrue((self.work / "out/preview.html").exists())
        self.assertTrue((self.work / "out/frames/01.png").exists())

    def test_order_out_of_range(self):
        self.config(order=[1, 2, 10])
        code, log = self.run_cli("build", self.work)
        self.assertNotEqual(code, 0)
        self.assertIn("order 超出范围", log)

    def test_duration_must_match_frames(self):
        self.config(duration=[100, 100])
        code, log = self.run_cli("build", self.work)
        self.assertNotEqual(code, 0)
        self.assertIn("数量要一致", log)

    def test_warns_when_rows_drift(self):
        grid(self.work / "raw/01.png", row_shift=15)
        self.config(anchor="cell")
        self.assertIn("上下飘", self.run_cli("build", self.work)[1])

    def test_missing_glyph_is_reported(self):
        self.config(text="\U0001F600")
        code, log = self.run_cli("build", self.work)
        self.assertNotEqual(code, 0)
        self.assertIn("字体里没有这些字", log)


class ImageTest(Base):
    def test_cutout_removes_background_only(self):
        a = np.asarray(sticker.cutout(Image.open(self.work / "raw/01.png")))
        self.assertEqual(a[2, 2, 3], 0)
        self.assertEqual(a[200, 150, 3], 255)

    def test_cutout_rejects_dull_background(self):
        with self.assertRaises(SystemExit):
            sticker.cutout(Image.new("RGB", (100, 100), (128, 128, 128)))

    def test_bottom_anchor_levels_feet(self):
        grid(self.work / "raw/01.png", row_shift=15)
        frames = sticker.split_grid(Image.open(self.work / "raw/01.png"), 3, 3)
        self.assertGreater(sticker.row_drift(frames, 3), 0.03)
        feet = [sticker.solid_box(f)[3] for f in sticker.align(frames, "bottom")]
        self.assertLessEqual(max(feet) - min(feet), 1)


class SubmitTest(Base):
    def test_assets_and_redpacket_sizes(self):
        cover = Image.new("RGB", (400, 400), GREEN)
        person(ImageDraw.Draw(cover), 200, 350)
        cover.save(self.work / "raw/cover.png")
        Image.new("RGB", (1600, 900), (250, 170, 60)).save(self.work / "raw/banner.png")
        Image.new("RGB", (1200, 1600), (200, 30, 30)).save(self.work / "raw/red.png")
        code, log = self.run_cli("assets", self.work, "--cover", "raw/cover.png", "--banner", "raw/banner.png")
        self.assertEqual(code, 0, log)
        code, log = self.run_cli("redpacket", self.work, "raw/red.png")
        self.assertEqual(code, 0, log)
        for name, size in (("封面.png", (240, 240)), ("聊天图标.png", (50, 50)),
                           ("横幅.jpg", (750, 400)), ("红包封面.jpg", (957, 1278))):
            with Image.open(self.work / "out" / name) as im:
                self.assertEqual(im.size, size, name)

    def test_text_rules(self):
        good = {"name": "测试表情", "intro": "一句介绍", "copyright": "作者", "stickers": []}
        self.assertEqual(sticker.info(self.work, good), [])
        self.assertEqual(len(sticker.info(self.work, {**good, "name": "名字超过了八个字啊", "intro": ""})), 2)

    def test_qa_fails_when_incomplete(self):
        code, log = self.run_cli("qa", self.work)
        self.assertEqual(code, 1)
        self.assertIn("还差", log)


class RepoTest(unittest.TestCase):
    def test_bundled_font(self):
        self.assertTrue(sticker.FONT.exists())

    def test_skill_header(self):
        head = (ROOT / "SKILL.md").read_text("utf-8").split("---")[1]
        self.assertIn("name: wechat-sticker-maker", head)
        self.assertIn("description:", head)


if __name__ == "__main__":
    unittest.main()
