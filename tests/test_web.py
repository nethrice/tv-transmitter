#!/usr/bin/python3
"""Offline tests for bin/tv-web, with a stand-in for tv that only records its arguments."""
import base64, http.client, importlib.machinery, importlib.util, json, os, re, sys, tempfile, threading, unittest
from html import unescape
from urllib.parse import quote, urlencode

sys.dont_write_bytecode = True
DIR = tempfile.TemporaryDirectory()
os.environ.update(XDG_CONFIG_HOME=DIR.name, XDG_CACHE_HOME=DIR.name, XDG_RUNTIME_DIR=DIR.name)
BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin")
loader = importlib.machinery.SourceFileLoader("tv_web", os.path.join(BIN, "tv-web"))
w = importlib.util.module_from_spec(importlib.util.spec_from_loader("tv_web", loader))
loader.exec_module(w)
CALLS = DIR.name + "/calls"
w.gui.TV = DIR.name + "/fake-tv"
with open(w.gui.TV, "w") as f:
    f.write(f"#!/usr/bin/python3\nimport json,sys\nopen({CALLS!r},'a').write(json.dumps(sys.argv[1:])+'\\n')\nprint('<b>ran</b>')\n")
os.chmod(w.gui.TV, 0o755)


class Pages(unittest.TestCase):
    def setUp(self):
        self.server = w.serve("127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        open(CALLS, "w").close()

    def tearDown(self):
        w.PASSWORD = ""
        self.server.shutdown()
        self.server.server_close()

    def ask(self, path, sent=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        body = None if sent is None else urlencode({"token": w.TOKEN, **sent})
        c.request("GET" if sent is None else "POST", path, body, headers)
        r = c.getresponse()
        return r.status, r.read().decode(), r.getheader("Location")

    def press(self, section, label, sent={}):
        """Press the button with this label, as shown on the page. Returns what tv was asked to do."""
        page = self.ask("/" + quote(section))[1]
        value = re.search(rf'name="b" value="([^"]*)">{re.escape(label)}<', page)
        self.assertTrue(value, f"no button {label} in {section}")
        open(CALLS, "w").close()
        self.assertEqual(self.ask("/" + quote(section), {**sent, "b": unescape(value[1])})[0], 303)
        return [json.loads(l) for l in open(CALLS) if '"display", "list"' not in l]

    def test_everything_is_there(self):
        """Every field of the terminal menu is on its page."""
        for s in w.gui.sections():
            code, page, _ = self.ask("/" + quote(s.name))
            self.assertEqual(code, 200, s.name)
            for f in s.fields:
                self.assertIn(w.escape(f.label.strip()), page, s.name)
                if isinstance(f, w.gui.Choice) and not callable(f.source):
                    self.assertEqual(page.count("<option"), sum(len(x.options) for x in w.APP.section.fields if isinstance(x, w.gui.Choice)))

    def test_actions(self):
        self.assertEqual(self.press("Remote", "Stop everything"), [["stop"]])
        self.assertEqual(self.press("Remote", "+"), [["vol", "+5"]])
        self.assertEqual(self.press("Text", "Next"), [["next"]])
        self.assertEqual(self.press("Text", "Show", {"text": "a\\n<b> $(id) é"}), [["text", "a\n<b> $(id) é"]])
        page = self.ask("/Text")[1]
        self.assertIn('value="a\\n&lt;b&gt; $(id) é"', page)
        self.assertIn("&lt;b&gt;ran", page)
        self.assertNotIn("<b>ran", page)
        self.assertEqual(self.press("Test card", "Show", {"card": "color", "color": "navy", "sound": "off", "clock": "on", "text": "x"}),
                         [["test", "-c", "color:navy", "-s", "off", "-k", "--", "x"]])
        self.assertEqual(self.press("SSTV", "Send", {"source": "test", "mode": "robot36", "loop": "on"}),
                         [["sstv", "-m", "robot36", "-l", "test"]])
        self.assertEqual(self.press("Morse", "Send", {"text": "SOS", "mode": "flash"}), [["morse", "-m", "flash", "--", "SOS"]])
        self.assertEqual(self.press("Display", "Apply", {"shape": "4:3"}), [["display", "default", "4:3"]])
        self.assertEqual(self.press("AirPlay", "+"), [["sound", "vol", "+10"]])
        self.assertEqual(self.press("Morse", "Send", {"text": ""}), [])
        self.assertIn("type a message", self.ask("/Morse")[1])

    def test_enter_key(self):
        """Browsers press the first button of a form when Enter is hit in a text field."""
        for s in w.gui.sections():
            if s.name == "Channels":
                continue
            for f in re.findall(r"<form method.*?</form>", self.ask("/" + quote(s.name))[1], re.S):
                keys = re.findall(r'<input name="(\w+)"', f)
                if keys:
                    first = int(re.search(r'name="b" value="(\d+)"', f)[1])
                    fields = w.APP.section.fields
                    self.assertTrue(fields[first].key == keys[0] or first == len(fields) - 1, s.name)

    def test_rename_and_settings(self):
        page = self.ask("/AirPlay")[1]
        n = re.search(r'<input name="AIRPLAY_SOUND_NAME".*?name="b" value="(\d+)"', page)[1]
        self.ask("/AirPlay", {"b": n, "AIRPLAY_SOUND_NAME": "Hall"})
        self.assertIn('["sound", "name", "Hall"]', open(CALLS).read())
        self.press("Settings", "Save", {"AIRPLAY_MDNS_CONTAINER": "box"})
        self.assertEqual(w.gui.read_config(), {"AIRPLAY_MDNS_CONTAINER": "box"})
        self.press("Settings", "Save", {"AIRPLAY_MDNS_CONTAINER": ""})

    def test_files(self):
        d = DIR.name + "/a b&"
        os.makedirs(d, exist_ok=True)
        open(d + "/it's <1>.mp4", "w").close()
        goto = self.ask("/Play", {"b": "browse:files", "files": "http://x/y", "loop": "on"})[2]
        self.assertIn("browse=files", goto)
        page = self.ask("/Play?" + urlencode({"browse": "files", "dir": d}))[1]
        name = unescape(re.search(r'name="file" value="([^"]*)"', page)[1])
        self.ask("/Play", {"b": "pick:files", "file": name})
        shown = unescape(re.search(r'name="files".*? value="([^"]*)"', self.ask("/Play")[1])[1])
        self.assertEqual(self.press("Play", "Play", {"files": shown, "loop": "on"}), [["play", "-l", "http://x/y", d + "/it's <1>.mp4"]])
        self.assertEqual(self.ask("/Play?browse=files&dir=/nonexistent/x")[0], 200)

    def upload(self, section, button, fields, files, token=None):
        """files: [(field, file name, data)]"""
        parts = [("token", None, (token or w.TOKEN).encode())] + [(k, None, v.encode()) for k, v in {**fields, "b": button}.items()]
        parts += [("upload:" + k, n, d) for k, n, d in files]
        body = b"".join(b"--XyZ\r\nContent-Disposition: form-data; name=\"" + k.encode() + b'"' + (b'; filename="' + n.encode() + b'"\r\n'
                        b"Content-Type: video/mp4" if n is not None else b"") + b"\r\n\r\n" + d + b"\r\n" for k, n, d in parts) + b"--XyZ--\r\n"
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        c.request("POST", "/" + quote(section), body, {"Content-Type": "multipart/form-data; boundary=XyZ"})
        r = c.getresponse()
        return r.status, r.read().decode()

    def test_upload(self):
        saved = lambda: sorted(os.path.join(d, f) for d, _, fs in os.walk(w.UPLOADS) for f in fs)
        calls = lambda: [json.loads(l) for l in open(CALLS)]
        # bigger than one read, and full of things that look like the end
        big = (b"\r\n--Xy" + os.urandom(1000) + b"\r\n--XyY\r\n\r\n--") * 900
        self.assertIn('type="file" name="upload:files" multiple', self.ask("/Play")[1])
        self.assertEqual(self.upload("Play", "2", {"files": "http://x/y"}, [("files", "my film's.mp4", big), ("files", "é $(id).png", b"")])[0], 303)
        self.assertEqual(calls()[0][:2], ["play", "http://x/y"])
        first, second = calls()[0][2:]
        self.assertEqual([os.path.basename(first), os.path.basename(second)], ["my film's.mp4", "é $(id).png"])
        self.assertEqual(open(first, "rb").read(), big)
        self.assertEqual(os.stat(w.UPLOADS).st_mode & 0o777, 0o700)
        # the next upload takes the place of the earlier one in the field, and goes next to the rest
        open(CALLS, "w").close()
        self.upload("Play", "2", {"files": w.shlex.join(["http://x/y", first])}, [("files", "../../b.mp4", b"b")])
        self.assertEqual([calls()[0][1], os.path.basename(calls()[0][2]), len(calls()[0])], ["http://x/y", "b.mp4", 3])
        self.assertTrue(all(os.path.dirname(os.path.dirname(p)) == w.UPLOADS for p in saved()))
        # nothing chosen
        open(CALLS, "w").close()
        self.upload("Play", "2", {"files": "http://x/y"}, [("files", "", b"")])
        self.assertEqual(calls(), [["play", "http://x/y"]])
        # choosing a file also chooses "a picture file"
        open(CALLS, "w").close()
        n = str(len(w.gui.sections()[6].fields) - 1)
        self.upload("SSTV", n, {"source": "test", "mode": "robot36"}, [("image", "a.png", b"x")])
        self.assertEqual(calls()[0][:3] + [os.path.basename(calls()[0][3])], ["sstv", "-m", "robot36", "a.png"])
        # refused, cut off or unwanted uploads leave nothing behind
        before = saved()
        self.assertEqual(self.upload("Play", "2", {}, [("files", "a", big)], token="wrong")[0], 403)
        self.assertEqual(self.upload("Play", "99", {}, [("files", "a", b"x")])[0], 400)
        keep, w.KEEP_FREE = w.KEEP_FREE, 1 << 60
        self.assertEqual(self.upload("Play", "2", {}, [("files", "a", big)])[0], 507)
        w.KEEP_FREE = keep
        self.assertEqual(saved(), before)
        # old ones go, new ones stay
        os.utime(os.path.dirname(first), (0, 0))
        self.upload("Play", "2", {}, [("files", "c.mp4", b"c")])
        self.assertNotIn(first, saved())
        self.assertIn(second, saved())
        for name, safe in (("C:\\x\\a.mp4", "a.mp4"), ("..", "file"), ("", "file"), ("-l.png", "l.png"), (".hidden", "hidden"), ("a\x1b\nb", "a__b"),
                           ("é" * 300 + ".mp4", "é" * 100 + ".mp4")):
            self.assertEqual(w.file_name(name), safe)

    def test_channels(self):
        saved = w.gui.helper.saved_channels
        w.gui.helper.saved_channels = lambda: [{"title": f"News <{n}>", "url": f"http://x/{n}"} for n in range(600)]
        try:
            page = self.ask("/Channels?q=news+599")[1]
            self.assertEqual(re.findall(r'name="b" value="(\d+)"', page), ["599"])
            self.assertEqual(self.ask("/Channels")[1].count("<li"), w.MOST)
            self.ask("/Channels", {"b": "599"})
            self.assertEqual(open(CALLS).read(), '["m3u", "", "600"]\n')
            self.assertEqual(self.ask("/Channels", {"b": "600"})[0], 400)
        finally:
            w.gui.helper.saved_channels = saved

    def test_protection(self):
        stop = {"b": "key:stop"}
        self.assertEqual(self.ask("/Remote", {**stop, "token": "x"})[0], 403)
        for host, code in (("evil.example", 403), ("evil.example:80", 403), ("192.168.1.5:8090", 200), ("[::1]:8090", 200),
                           ("server", 200), ("server.local", 200), ("[bad", 403), ("", 403)):
            self.assertEqual(self.ask("/", Host=host)[0], code, host)
        for bad in ({"b": "99"}, {"b": ""}, {"b": "key"}, {"b": "browse:x"}, {"b": "pick:source"}, {}):
            self.assertEqual(self.ask("/Remote", bad)[0], 400, bad)
        self.assertEqual(self.ask("/nothing")[0], 404)
        for address, local in (("127.0.0.1", 1), ("192.168.1.5", 1), ("10.0.0.1", 1), ("100.100.1.1", 1), ("8.8.8.8", 0), ("::1", 1),
                               ("fe80::1%eno1", 1), ("::ffff:192.168.1.5", 1), ("::ffff:8.8.8.8", 0), ("2606:4700::1", 0)):
            self.assertEqual(w.is_local(address), bool(local), address)
        w.PASSWORD = "pässword"
        login = lambda p: {"Authorization": "Basic " + base64.b64encode(b"me:" + p.encode()).decode()}
        self.assertEqual(self.ask("/")[0], 401)
        self.assertEqual(self.ask("/Remote", stop)[0], 401)
        self.assertEqual(self.ask("/", **login("wrong"))[0], 401)
        self.assertEqual(self.ask("/", Authorization="Basic !")[0], 401)
        self.assertEqual(open(CALLS).read(), "")
        self.assertEqual(self.ask("/", Host="tv.example.com", **login("pässword"))[0], 200)
        self.ask("/Remote", stop, **login("pässword"))
        self.assertEqual(open(CALLS).read(), '["stop"]\n')


if __name__ == "__main__":
    unittest.main(warnings="ignore")
