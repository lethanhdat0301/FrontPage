"""Test phần tạo video, không cần mạng, không tạo giọng: video/.venv/Scripts/python -m unittest discover video"""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs
import kich_ban
import server

PAGE = {"issue": {"week": "2026-W52", "meeting": "Giao ban thứ hai, 28/12/2026"}, "fields": ["AI", "An ninh mạng"],
        "stories": [
            {"id": 1, "field": 1, "short": "Tấn công", "title": "Tấn công tăng", "sources": 5,
             "number": {"value": "31 lần", "meaning": "mức tăng"}, "image": {"url": "https://a/b.jpg", "source": "CNBC"}},
            {"id": 2, "field": 0, "short": "Tác nhân", "title": "Tác nhân AI", "sources": 7}]}
MC = {"title": "Bản tin", "words": {"AI": "ây ai"}, "voice": "Mai Anh", "pitch": 1.06, "music": 1, "shirt": "xanh",
      "hair": "nau", "captions": True, "images": True, "listen": True}
HEYGEN = {"title": "Bản tin", "words": {}, "voice": "Minh Đức", "tts": "vieneu", "model": "heygen-avatar-6",
          "resolution": "1080p", "prompt": "calm", "max_cost": 5, "photo": "a.jpg"}


def request(**changes):
    return {"engine": "mc", "step": "giong", "week": "2026-W52", "settings": MC,
            "parts": [{"id": 1, "lines": ["Một câu."]}], **changes}


class Pronounce(unittest.TestCase):
    words = {"AI": "ây ai", "OpenAI": "âu pần ây ai", "S&P": "ét en pi"}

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

    def test_plain_text_has_no_braces(self):
        self.assertEqual(kich_ban.plain_text([{"id": 1, "lines": ["AI đây.", "Hết."]}], self.words), "ây ai đây. Hết.")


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


class Requests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for patch in (mock.patch.object(kich_ban, "load_issue", lambda path: PAGE),
                      mock.patch.object(jobs, "OUTPUT", root / "output"), mock.patch.object(jobs, "INPUT", root / "input"),
                      mock.patch.object(server, "missing_tools", lambda: [])):
            patch.start()
            self.addCleanup(patch.stop)

    def refuse(self, message, **changes):
        with self.assertRaisesRegex(ValueError, message):
            server.make_job(request(**changes))

    def test_valid_request(self):
        self.assertTrue(server.make_job(request()).folder.name.startswith("tuan-52-mc-"))

    def test_refusals(self):
        self.refuse("số bản tin mới", week="2026-W51")
        self.refuse("ít nhất một tin", parts=[{"id": None, "lines": ["Chào."]}])
        self.refuse("Tải lại trang", parts=[{"id": 99, "lines": ["a"]}])
        self.refuse("voice", settings={**MC, "voice": "Minh Đức"})
        self.refuse("pitch", settings={**MC, "pitch": 9})
        self.refuse("step", step="thu")

    def test_heygen_needs_key_photo_and_consent(self):
        paid = {"engine": "heygen", "step": "video", "settings": HEYGEN}
        with mock.patch.object(server, "has_key", lambda name: False):
            self.refuse("HEYGEN_API_KEY", **paid)
        with mock.patch.object(server, "has_key", lambda name: True):
            self.refuse("Chọn một ảnh", **paid)
            jobs.INPUT.mkdir()
            (jobs.INPUT / "a.jpg").write_bytes(b"x")
            self.refuse("đồng ý", **paid)
            self.refuse("max_cost", **{**paid, "settings": {**HEYGEN, "max_cost": 0}}, agreed=True)
            job = server.make_job(request(**paid, agreed=True))
            job.folder.mkdir(parents=True)
            (job.folder / f"{job.folder.name}.mp4").write_bytes(b"x")
            self.refuse("đã có", **paid, agreed=True)   # không trả tiền hai lần

    def test_photo(self):
        def image(size):
            data = io.BytesIO()
            Image.new("RGB", size).save(data, "PNG")
            return data.getvalue()
        self.assertEqual(server.save_photo(image((600, 800)))["photos"], [server.save_photo(image((600, 800)))["name"]])
        for bad in (image((100, 100)), b"khong phai anh"):
            with self.assertRaises(server.BadRequest):
                server.save_photo(bad)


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
        for path in ("/api/video/file/..%2f..%2fx/video", "/api/video/file/tuan-1/..%2fserver.py", "/api/video/photo/..%2f.env"):
            self.assertEqual(self.call("GET", path)[0].status, 404)

    def test_other_sites_cannot_send_commands(self):
        kind = {"Content-Type": "application/json"}
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", Origin="https://evil.example", **kind)[0].status, 403)
        self.assertEqual(self.call("GET", "/api/video/state", Host="evil.example")[0].status, 403)
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", **{"Content-Type": "text/plain"})[0].status, 415)
        self.assertEqual(self.call("POST", "/api/video/cancel", "{}", **kind)[0].status, 200)


if __name__ == "__main__":
    unittest.main()
