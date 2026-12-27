"""Test phần tạo video, không cần mạng, không tạo giọng: video/.venv/Scripts/python -m unittest discover video"""
import argparse
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from PIL import Image

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "gpu")]
import jobs
import kich_ban
import server
import gpu_tu_xa   # jobs đã thêm thư mục mc/ vào đường dẫn
import nguoi_that
import gpu
import kho_git
import nhan_viec
import viec

PAGE = {"issue": {"week": "2026-W52", "meeting": "Giao ban thứ hai, 28/12/2026"}, "fields": ["AI", "An ninh mạng"],
        "stories": [
            {"id": 1, "field": 1, "short": "Tấn công", "title": "Tấn công tăng", "sources": 5,
             "number": {"value": "31 lần", "meaning": "mức tăng"}, "image": {"url": "https://a/b.jpg", "source": "CNBC"}},
            {"id": 2, "field": 0, "short": "Tác nhân", "title": "Tác nhân AI", "sources": 7}]}
MC = {"presenter": "hoat-hinh", "photo": "mc-ao.jpg", "mode": "fast", "title": "Bản tin", "words": {"AI": "ây ai"}, "voice": "Mai Anh", "pitch": 1.06, "music": 1, "shirt": "xanh",
      "hair": "nau", "captions": True, "images": True, "listen": True}


def request(**changes):
    return {"step": "giong", "week": "2026-W52", "settings": MC,
            "parts": [{"id": 1, "lines": ["Một câu."]}], **changes}


class Pronounce(unittest.TestCase):
    words = {"AI": "ây ai", "OpenAI": "âu pần ây ai", "S&P": "ét en pi"}

    def test_english_words_are_not_spelled_in_vietnamese(self):
        import dung
        words = json.loads((Path(kich_ban.__file__).parent / "phat-am.json").read_text("utf-8"))
        line = kich_ban.pronounce("Anthropic, OpenAI ra GPT-6.2 Cyber, EIM-1.", words)
        self.assertEqual(line, "Anthropic, {OpenAI|open A I} ra {GPT-6.2|G P T 6.2} Cyber, {EIM-1|E I M 1}.")
        self.assertEqual(kich_ban.shown(line), "Anthropic, OpenAI ra GPT-6.2 Cyber, EIM-1.")
        self.assertEqual(dung.doc_loi(line), "Anthropic, open <en>a i</en> ra <en>g p t</en> 6.2 Cyber, <en>e i m</en> 1.")

    def test_whole_words_only(self):
        self.assertEqual(kich_ban.pronounce("OpenAI dùng AI, S&P hạ. EIM-1, AI-x", self.words),
                         "{OpenAI|âu pần ây ai} dùng {AI|ây ai}, {S&P|ét en pi} hạ. EIM-1, AI-x")

    def test_leading_quote_goes_inside(self):
        self.assertEqual(kich_ban.pronounce('gọi ("AI") là', self.words), 'gọi {("AI|ây ai}") là')

    def test_user_reading_is_kept(self):
        self.assertEqual(kich_ban.pronounce('"{AI|trí tuệ nhân tạo}" và AI', self.words),
                         '{"AI|trí tuệ nhân tạo}" và {AI|ây ai}')

    def test_broken_braces(self):
        for line in ("{AI|ây", "a|b", "{AI}"):
            with self.assertRaises(kich_ban.ScriptError):
                kich_ban.pronounce(line, {})


class Build(unittest.TestCase):
    def scenes(self, story, lines, images=None):
        return kich_ban.build(PAGE, [{"id": story, "lines": lines}], MC, images or {})["canh"]

    def test_image_number_and_sources(self):
        lines = ["Tấn công tăng.", "Mở đầu.", "Số cuộc gọi gấp 31 lần năm trước.", "Tin do 5 nguồn đưa."]
        scenes = self.scenes(1, lines, {1: "tin-1.jpg"})
        self.assertEqual([s["bang"]["loai"] for s in scenes], ["anh", "chu", "so"])
        self.assertEqual([x for s in scenes for x in s["loi"]], lines)
        self.assertEqual(scenes[0]["bang"]["muc"][0]["chu"], "Ảnh: CNBC")
        self.assertEqual(scenes[1]["bang"]["muc"][0]["khi"], "31 lần")
        self.assertEqual(scenes[2]["bang"]["muc"][0]["so"], 5)

    def test_number_written_in_words(self):
        page = json.loads(json.dumps(PAGE))
        page["stories"][0]["number"]["value"] = "6 tháng"
        lines = ["Một.", "Hai.", "Gia hạn thêm sáu tháng nữa."]
        scenes = kich_ban.build(page, [{"id": 1, "lines": lines}], MC, {})["canh"]
        self.assertEqual((scenes[1]["loi"], scenes[1]["bang"]["muc"][0]["khi"]), (lines[2:], "sáu tháng"))

    def test_two_digit_number(self):
        self.assertEqual(kich_ban._find("Tăng 23 triệu máy.", "23 triệu"), "23 triệu")
        self.assertIsNone(kich_ban._find("Không có số.", "12 tháng"))

    def test_edited_source_count_is_not_shown_as_ours(self):
        scenes = self.scenes(1, ["Một.", "Hai.", "Tin do 9 nguồn đưa."])
        self.assertNotIn("so", [s["bang"]["loai"] for s in scenes])

    def test_single_line_and_no_number(self):
        self.assertEqual(len(self.scenes(1, ["Chỉ một câu."])), 1)
        self.assertEqual(len(self.scenes(2, ["Một.", "Hai."])), 1)

    def test_real_issue_builds(self):
        page = kich_ban.load_issue(jobs.ISSUE)
        parts = [{"id": s["id"], "lines": [s["title"] + ".", s["what"], f"Tin do {s['sources']} nguồn đưa."]}
                 for s in page["stories"]]
        for scene in kich_ban.build(page, parts, MC, {})["canh"]:
            self.assertTrue(scene["loi"] and scene["bang"]["muc"])


class News(unittest.TestCase):
    settings = {**MC, "presenter": "that", "photo_file": "nguoi-dan.jpg", "studio": True, "title": "Bản tin công nghệ tuần 52"}

    def test_full_text_is_read_but_only_the_title_is_shown(self):
        lines = ["Tấn công tăng.", "Tóm tắt một.", "Tóm tắt hai.", "Tin do 5 nguồn đưa."]
        parts = [{"id": None, "lines": ["Chào."]}, {"id": 1, "lines": lines}, {"id": 2, "lines": ["AI."]}]
        script = kich_ban.build(PAGE, parts, self.settings, {1: "tin-1.jpg"})
        hello, first, second = script["canh"]
        self.assertEqual(first["loi"], lines)
        self.assertNotIn("Tóm tắt", json.dumps(first["bang"], ensure_ascii=False))
        self.assertEqual([s["bang"].get("dem") for s in script["canh"]], [None, "Tin 1/2", "Tin 2/2"])
        self.assertEqual((first["bang"]["tep"], first["bang"]["nguon_anh"]), ("tin-1.jpg", "Ảnh: CNBC"))
        self.assertNotIn("tep", second["bang"])
        self.assertEqual((script["ten"], script["tuan"], script["ngay"]), ("Bản tin công nghệ", "Tuần 52", "Từ ngày 21 đến ngày 27 tháng 12"))
        self.assertEqual(len(script["chay"]), 2)

    def test_daily_issue(self):
        page = {"issue": {"week": "2026-12-27", "day": "2026-12-27", "meeting": "Chủ nhật, 27/12/2026"}, "fields": ["AI"],
                "stories": [{"id": 1, "field": 0, "short": "Ngắn", "title": "Ngắn", "headline": "Tiêu đề đủ", "source": "VnExpress"}]}
        parts = [{"id": None, "lines": ["Chào."]}, {"id": 1, "lines": ["Một."]}]
        script = kich_ban.build(page, parts, {**self.settings, "title": "Bản tin công nghệ ngày 27/12"}, {})
        self.assertEqual((script["ten"], script["tuan"], script["ngay"], script["nhan_chay"], script["chay"]),
                         ("Bản tin công nghệ", "Ngày 27/12", "Chủ nhật, 1 tin trong ngày", "Tin trong ngày", ["Tiêu đề đủ"]))
        self.assertEqual((script["canh"][0]["bang"]["phu"], script["canh"][1]["bang"]["phu"]), ("Chủ nhật, 27/12/2026", "Nguồn: VnExpress"))
        self.assertNotIn("Tuần", json.dumps(script, ensure_ascii=False))
        self.assertTrue(kich_ban.build(page, parts, MC, {})["canh"])               # kiểu hoạt hình cũng dựng được
        self.assertEqual(kich_ban.slug(page["issue"]), "ngay-2026-12-27")

    def test_week_across_two_months(self):
        self.assertEqual(kich_ban.week_days({"week": "2026-W53"}), "Từ ngày 28 tháng 12 đến ngày 3 tháng 1")

    def test_photo_fills_the_screen_only_while_the_title_is_read(self):
        import dung
        import numpy as np
        import soundfile
        parts = [{"id": None, "lines": ["Chào."]}, {"id": 1, "lines": ["Tăng.", "Tóm tắt."]}, {"id": 2, "lines": ["AI.", "Hết."]}]
        script = kich_ban.build(PAGE, parts, self.settings, {1: "tin-1.jpg"})
        times = [(0, 4.3, 5), (1, 6.1, 8), (1, 8.4, 12), (2, 13.1, 14), (2, 14.4, 16)]
        lines = [x for c in script["canh"] for x in c["loi"]]
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder); work = folder / "lam-viec"; work.mkdir()
            Image.new("RGB", (64, 36)).save(folder / "tin-1.jpg")
            Image.new("RGB", (64, 36), "red").save(folder / "nguoi-dan.jpg")
            soundfile.write(work / "giong.wav", np.full(48000 * 16, .3), 48000)
            (work / "giong.id").write_text(dung.giong_id(script), "utf-8")
            (work / "moc.json").write_text(json.dumps([
                {"canh": c, "cau": line, "start": a, "end": b, "tu": [[line, a, b, 0]]} for (c, a, b), line in zip(times, lines)]), "utf-8")
            data = dung.du_lieu(folder, work, script); hello, first, second = data["canh"]
            self.assertEqual(data["nen"], dung.nhung(folder / "nguoi-dan.jpg"))          # nền là chính ảnh có người dẫn ngồi sẵn
        self.assertEqual((first["a"], first["thu"], first["cat"]), (5.2, 7.9, 5.8))       # hiện khi tin trước vừa dứt, thu về khi hết tiêu đề
        self.assertEqual(hello["b"], first["a"])
        self.assertNotIn("thu", second)                                                  # tin không có ảnh
        self.assertNotIn("thu", hello)

    def test_presenter_goes_back_to_the_same_place(self):
        """Dựng thật bước ghép với một server GPU giả: hình bắt đầu sau cảnh mở đầu, đủ khung, đúng tỉ lệ vùng cắt."""
        import imageio_ffmpeg
        import numpy as np
        import soundfile
        sent = {}

        def gpu_gia(ma, photo, doan, options, ra):
            sent.update(size=Image.open(io.BytesIO(photo)).size, doan=doan, prompt=options["prompt"])
            for name, _, frames in doan:
                w = imageio_ffmpeg.write_frames(str(ra / f"{name}.mkv"), (224, 256), fps=25, macro_block_size=1)
                w.send(None)
                for _ in range(frames):
                    w.send(np.full((256, 224, 3), 90, np.uint8).tobytes())
                w.close()
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"), \
                mock.patch.object(gpu_tu_xa, "cau_hinh", lambda: {"gpus": 2}), mock.patch.object(gpu_tu_xa, "chay", gpu_gia):
            W = Path(folder)
            soundfile.write(W / "giong.wav", np.zeros(48000 * 6, np.float32), 48000)
            data = {"dai": 8.0, "mo": 3.2, "canh": [{"a": 0}], "cau": [{"start": 4.3, "end": 6}]}
            nguoi_that.tao(W, data, jobs.photo_path(jobs.STUDIO_PHOTO), "fast", True)
            names = sorted(p.name for p in (W / "nguoi").iterdir())
            with Image.open(W / "nguoi" / names[0]) as image:
                self.assertAlmostEqual(image.width / image.height, nguoi_that.VUNG[2] / nguoi_that.VUNG[3], 2)
                alpha = image.convert("RGBA").getchannel("A")
                self.assertEqual((alpha.getpixel((0, 128)), alpha.getpixel((112, 0)), alpha.getpixel((112, 255))), (0, 255, 255))
        self.assertEqual((names[0], names[-1], len(names)), ("00080.webp", "00199.webp", 120))
        self.assertEqual((sent["size"], sum(d[2] for d in sent["doan"])), ((896, 1024), 120))


class Requests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for patch in (mock.patch.object(kich_ban, "load_issue", lambda path: PAGE),
                      mock.patch.object(jobs, "OUTPUT", root / "output"), mock.patch.object(jobs, "INPUT", root / "input"),
                      mock.patch.object(jobs, "WEEKLY", root / "khong-co.js"),
                      mock.patch.object(server, "missing_tools", lambda: [])):
            patch.start()
            self.addCleanup(patch.stop)

    def refuse(self, message, **changes):
        with self.assertRaisesRegex(ValueError, message):
            server.make_job(request(**changes))

    def test_valid_request(self):
        self.assertTrue(server.make_job(request()).folder.name.startswith("tuan-52-"))

    def test_daily_and_weekly_issue(self):
        daily = {**PAGE, "issue": {"week": "2026-12-27", "day": "2026-12-27", "meeting": ""}}
        with mock.patch.object(kich_ban, "load_issue", lambda path: daily if path == jobs.DAILY else PAGE), \
                mock.patch.object(jobs, "DAILY", jobs.ISSUE.with_name("issue.js").parent / "video" / "app.js"):   # file nào cũng được, miễn là có
            self.assertTrue(server.make_job(request(week="2026-12-27")).folder.name.startswith("ngay-2026-12-27-"))
            self.assertTrue(server.make_job(request()).folder.name.startswith("tuan-52-"))

    def test_newer_weekly_file_wins(self):
        def page(week, name):
            return {**PAGE, "issue": {"week": week, "meeting": name}}
        with mock.patch.object(jobs, "WEEKLY", jobs.ISSUE), mock.patch.object(jobs, "DAILY", Path("khong-co")):
            for own, base, expect in (("2026-W52", "2026-W52", "own"), ("2026-W52", "2026-W53", "base"), ("2027-W01", "2026-W53", "own")):
                with mock.patch.object(kich_ban, "load_issue", mock.Mock(side_effect=[page(base, "base"), page(own, "own")])):
                    self.assertEqual([p["issue"]["meeting"] for p in server.pages()], [expect])

    def test_refusals(self):
        self.refuse("số bản tin mới", week="2026-W51")
        self.refuse("ít nhất một tin", parts=[{"id": None, "lines": ["Chào."]}])
        self.refuse("Tải lại trang", parts=[{"id": 99, "lines": ["a"]}])
        self.refuse("voice", settings={**MC, "voice": "Minh Đức"})
        self.refuse("pitch", settings={**MC, "pitch": 9})
        self.refuse("step", step="thu")

    def test_missing_tools_block_pictures_only(self):
        with mock.patch.object(server, "missing_tools", lambda: ["Node.js"]):
            self.refuse("Node.js", step="video")
            server.make_job(request(step="giong"))

    def test_real_presenter(self):
        real = {**MC, "presenter": "that", "voice": "Minh Đức"}
        with mock.patch.object(server, "server_problem", lambda: "chưa có GPU_HOST"):
            self.refuse("GPU_HOST", step="video", settings=real)
            server.make_job(request(step="xem", settings=real))
        with mock.patch.object(server, "server_problem", lambda: ""):
            server.make_job(request(step="video", settings=real))
        self.refuse("photo", settings={**real, "photo": "../.env"})

    def test_photo(self):
        def image(size):
            data = io.BytesIO()
            Image.new("RGB", size).save(data, "PNG")
            return data.getvalue()
        name = server.save_photo(image((600, 800)))["name"]
        self.assertEqual(server.save_photo(image((600, 800)))["photos"], [*jobs.PHOTOS, name])
        for bad in (image((100, 100)), b"khong phai anh"):
            with self.assertRaises(server.BadRequest):
                server.save_photo(bad)


class Gpu(unittest.TestCase):
    def test_segments_cover_everything_and_cut_at_pauses(self):
        lines = [(i * 6 + .5, i * 6 + 5.8) for i in range(30)]
        scenes = [0, *(i * 6 + .2 for i in range(3, 30, 3))]
        parts = nguoi_that.chia_doan(4500, scenes, lines)
        self.assertEqual((parts[0][0], parts[-1][1]), (0, 4500))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(parts, parts[1:])))
        self.assertTrue(all(100 <= b - a <= 1000 for a, b in parts))
        self.assertTrue(all(a in [round(t * 25) for t in scenes] for a, _ in parts))

    def test_short_or_unbroken_speech_is_one_segment(self):
        self.assertEqual(nguoi_that.chia_doan(200, [0], [(.5, 7)]), [(0, 200)])
        self.assertEqual(nguoi_that.chia_doan(2000, [0], [(.5, 79)]), [(0, 2000)])

    def test_share_out(self):
        queues = viec.share_out([{"frames": f} for f in (900, 500, 400, 100)], 2)
        self.assertEqual([sum(s["frames"] for s in q) for q in queues], [1000, 900])

    def test_ram_limits_gpus(self):
        for free, count in ((500, 4), (250, 2), (60, 1)):
            self.assertEqual(viec.fit_ram(4, f"MemTotal: 1 kB\nMemAvailable: {free * 2**20} kB\n"), count)

    def test_busy_node(self):
        used = (45273, 53239, 35801, 29997, 63845, 51129, 78575, 78575)

        def smi(*args):
            if "compute-apps" in args[0]:
                return [[f"u{i}", "1"] for i in range(8)]
            if "ecc" in args[0]:
                return [[f"u{i}", "0"] for i in range(8)]
            if "memory.total" in args[0]:
                return [[str(i), f"u{i}", "81920", str(m)] for i, m in enumerate(used)]
            return [[str(i), f"u{i}", str(m), "95"] for i, m in enumerate(used)]
        with mock.patch.object(gpu, "_smi", smi):
            self.assertEqual(gpu.candidates(), [])
            self.assertEqual(gpu.candidates(share=True), [(3, "u3", 45), (2, "u2", 40)])
            self.assertEqual(gpu.candidates([3], True), [(3, "u3", 45)])
            with gpu.acquire(4, [3, 2], True) as cards:
                self.assertEqual([c[0] for c in cards], [3, 2])

    def test_settings(self):
        def read(**values):
            with mock.patch.object(gpu_tu_xa, "VIDEO", Path("khong-co")), mock.patch.dict(os.environ, values, clear=True):
                return gpu_tu_xa.cau_hinh()
        self.assertEqual(read(GPU_HOST="me@10.0.0.1", GPU_ALLOWED="0, 2")["allowed"], [0, 2])
        for bad in ({}, {"GPU_HOST": "-oProxyCommand=x"}, {"GPU_HOST": "a", "GPU_DIR": "~/x; rm -rf ~"},
                    {"GPU_HOST": "a", "GPU_DIR": "/"}, {"GPU_HOST": "a", "GPU_COUNT": "x"}):
            with self.assertRaises(gpu_tu_xa.LoiMayChu):
                read(**bad)


class QuaGitHub(unittest.TestCase):
    """Chạy thật cả hai đầu qua một kho git trên đĩa, chỉ thay bước tạo hình."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.goc = Path(folder.name)
        self.kho = str(self.goc / "kho.git")
        for repo, bare in ((self.goc / "may", []), (Path(self.kho), ["--bare"])):
            subprocess.run(["git", "init", "-q", *bare, str(repo)], check=True)
        (self.goc / "ra").mkdir()
        self.server = argparse.Namespace(kho=self.kho, gpu=[3, 2], so_gpu=0, chung=True, models="")
        for patch in (mock.patch.object(kho_git, "REPO", self.goc / "may"), mock.patch.object(kho_git, "PHAN", 1000),
                      mock.patch.object(gpu_tu_xa, "cau_hinh", lambda: {"git": self.kho, "gpus": 2, "allowed": [3, 2], "share": True}),
                      mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)

    def gui(self, server):
        """Bấm Dựng video; `server` là việc xảy ra trong lúc máy này chờ."""
        with mock.patch.object(gpu_tu_xa.time, "sleep", lambda _: server()):
            gpu_tu_xa.chay(self.MA, b"anh", [("doan-000", b"w" * 2500, 100)], {"mode": "fast"}, self.goc / "ra")

    MA = "0123456789abcdef"

    def lam(self, code):
        def chay(goc, ma, _):
            folder = goc / "viec" / ma
            self.viec = json.loads((folder / "viec.json").read_text("utf-8"))
            self.assertEqual((folder / "doan-000.wav").read_bytes(), b"w" * 2500)
            (folder / "doan-000.mkv").write_bytes(bytes(range(256)) * 20)
            return code
        with mock.patch.object(nhan_viec, "chay", chay):
            nhan_viec.lam(self.goc / "server", self.MA, self.server)

    def test_round_trip_leaves_nothing_behind(self):
        self.gui(lambda: self.lam(0))
        self.assertEqual((self.goc / "ra" / "doan-000.mkv").read_bytes(), bytes(range(256)) * 20)
        self.assertEqual((self.viec["allowed"], self.viec["share"], self.viec["gpus"]), ([3, 2], True, 2))
        self.assertEqual(kho_git.cac_nhanh(self.kho), set())
        self.assertFalse((self.goc / "server" / "viec" / self.MA).exists())

    def test_failure_then_retry(self):
        with self.assertRaisesRegex(gpu_tu_xa.LoiMayChu, "không thành công"):
            self.gui(lambda: self.lam(1))
        self.gui(lambda: self.lam(0))
        self.assertTrue((self.goc / "ra" / "doan-000.mkv").is_file())

    def test_broken_download_is_retried(self):
        that, lan = kho_git.nhan, []

        def nhan(remote, nhanh, thu_muc):
            if nhanh.startswith(kho_git.XONG):
                lan.append(nhanh)
                if len(lan) < 3:
                    raise kho_git.LoiGit("fatal: early EOF")
            return that(remote, nhanh, thu_muc)
        with mock.patch.object(kho_git, "nhan", nhan):
            self.gui(lambda: None if lan else self.lam(0))
        self.assertEqual(len(lan), 3)
        self.assertTrue((self.goc / "ra" / "doan-000.mkv").is_file())
        self.assertEqual(kho_git.cac_nhanh(self.kho), set())

    def test_stop_removes_the_job(self):
        with self.assertRaisesRegex(gpu_tu_xa.LoiMayChu, "bị gỡ"):
            self.gui(lambda: gpu_tu_xa.dung_viec(self.MA))
        self.assertFalse(nhan_viec.con_viec(self.kho, self.MA))

    def test_unknown_files_are_refused(self):
        with mock.patch.object(kho_git, "TEN", kho_git.re.compile("(.*)[.](...)")):
            kho_git.gui(self.kho, "gpu-xong-x", [("la.sh", b"x")])
        with self.assertRaises(kho_git.LoiGit):
            kho_git.nhan(self.kho, "gpu-xong-x", self.goc / "ra")


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        output = Path(cls.folder.name)
        (output / "tuan-1").mkdir()
        (output / "tuan-1" / "tuan-1.mp4").write_bytes(b"0123456789")
        cls.patch = mock.patch.object(jobs, "OUTPUT", output)
        cls.patch.start()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.patch.stop()
        cls.folder.cleanup()

    def call(self, method, path, body=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        link.request(method, path, body, headers)
        reply = link.getresponse()
        data = reply.read()
        link.close()
        return reply, data

    def test_page_and_state(self):
        self.assertEqual(self.call("GET", "/video/")[0].status, 200)
        self.assertIn("voices", json.loads(self.call("GET", "/api/video/state")[1]))

    def test_range(self):
        path = "/api/video/file/tuan-1/video"
        for wanted, status, body in (("bytes=2-4", 206, b"234"), ("bytes=7-", 206, b"789"), ("bytes=-3", 206, b"789"),
                                     ("bytes=50-", 416, b"")):
            reply, data = self.call("GET", path, Range=wanted)
            self.assertEqual((reply.status, data), (status, body))

    def test_no_escape_from_output(self):
        for path in ("/api/video/file/..%2f..%2fx/video", "/api/video/file/tuan-1/..%2fserver.py", "/api/video/file/tuan-1/khac"):
            self.assertEqual(self.call("GET", path)[0].status, 404)

    def test_other_sites_cannot_send_commands(self):
        kind = {"Content-Type": "application/json"}
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", Origin="https://evil.example", **kind)[0].status, 403)
        self.assertEqual(self.call("GET", "/api/video/state", Host="evil.example")[0].status, 403)
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", **{"Content-Type": "text/plain"})[0].status, 415)
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", **kind)[0].status, 200)


if __name__ == "__main__":
    unittest.main()
