#!/usr/bin/python3
"""Offline tests for bin/tv-helper. Needs numpy and ffmpeg; plays nothing."""
import importlib.machinery, importlib.util, math, os, tempfile, unittest, wave
import numpy as np

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin/tv-helper")
loader = importlib.machinery.SourceFileLoader("tv_helper", path)
spec = importlib.util.spec_from_loader("tv_helper", loader)
h = importlib.util.module_from_spec(spec)
loader.exec_module(h)
os.path.exists(path + "c") and os.remove(path + "c")

# usual published durations in seconds, without the 0.9 s header
KNOWN = {"martin1": 114, "martin2": 58, "scottie1": 110, "scottie2": 71, "scottiedx": 269, "robot36": 36,
         "robot72": 72, "bw8": 8, "bw12": 12, "bw24": 24, "bw36": 36, "pd50": 50, "pd90": 90, "pd120": 126,
         "pd160": 161, "pd180": 187, "pd240": 248, "pd290": 289, "pasokon3": 203, "pasokon5": 305,
         "pasokon7": 406, "wraase120": 122, "wraase180": 182}


def samples(chunks):
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        h.write_wav(f.name, chunks)
        with wave.open(f.name) as w:
            assert w.getframerate() == h.RATE
            return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)


def frequency(x):
    """Instantaneous frequency from the analytic signal."""
    n = len(x)
    spectrum = np.fft.fft(x)
    spectrum[n // 2 + 1:] = 0
    spectrum[1:(n + 1) // 2] *= 2
    return np.diff(np.unwrap(np.angle(np.fft.ifft(spectrum)))) * h.RATE / 2 / np.pi


class Sstv(unittest.TestCase):
    def test_durations(self):
        rgb = {}
        for mode, (_, _, w, ht, *_) in h.SSTV.items():
            segs = h.sstv_segments(mode, bytes(w * ht * 3))
            total = sum(len(f) * ms for f, ms in segs) / 1000
            self.assertAlmostEqual(total, h.sstv_seconds(mode), 2, mode)
            if mode in KNOWN:
                self.assertAlmostEqual(total - 0.91, KNOWN[mode], delta=1.2, msg=mode)

    def test_audio_matches_segments(self):
        """The first seconds of audio carry the VIS code and picture at the right moments."""
        rng = np.random.default_rng(1)
        for mode, (vis, _, w, ht, *_) in h.SSTV.items():
            rgb = np.kron(rng.integers(0, 256, (ht // 8, w // 8, 3), np.uint8), np.ones((8, 8, 1), np.uint8)).tobytes()
            segs, total = [], 0
            for f, ms in h.sstv_segments(mode, rgb):
                segs.append((f, ms))
                total += len(f) * ms
                if total > 6000:
                    break
            x = samples(h.sstv_audio(segs))
            f = frequency(x)
            at = lambda ms: np.median(f[int((250 + ms - 3) * 48):int((250 + ms + 3) * 48)])
            bits = [at(640 + 15 + 30 * i) < 1200 for i in range(8)]
            self.assertEqual(sum(b << i for i, b in enumerate(bits[:7])), vis, mode)
            self.assertEqual(sum(bits) % 2, 0, mode)
            t, errors = 0, []
            for freqs, ms in segs:
                if len(freqs) == 1 and ms >= 4:
                    errors.append(abs(np.median(f[int((250 + t + 1) * 48):int((250 + t + ms - 1) * 48)]) - freqs[0]))
                t += len(freqs) * ms
            self.assertLess(max(errors), 25, mode)
            self.assertAlmostEqual(len(x) / h.RATE, 0.5 + total / 1000, 3, mode)

    def test_names(self):
        for short, full in {"m1": "martin1", "S2": "scottie2", "sdx": "scottiedx", "r36": "robot36", "P5": "pasokon5",
                            "sc2-180": "wraase180", "Scottie DX": "scottiedx", "PD120": "pd120"}.items():
            self.assertEqual(h.sstv_mode(short), full)
        self.assertRaises(SystemExit, h.sstv_mode, "nope")


class Morse(unittest.TestCase):
    def test_audio(self):
        for hz, wpm in ((600, 15), (1234, 30)):
            x = samples(h.morse_audio(h.morse_words("SOS 5e"), hz, wpm, None))
            unit = 1.2 / wpm * h.RATE
            loud = np.convolve(np.abs(x), np.ones(480) / 480, "same") > 5000
            edges = np.flatnonzero(np.diff(loud.astype(int)))
            runs = np.round(np.diff(edges) / unit).astype(int)
            code = "".join("-" if r == 3 else "." for r in runs[::2])
            gaps = "".join({1: "", 3: " ", 7: "/"}[r] for r in runs[1::2])
            self.assertEqual(code, "...---.........")
            self.assertEqual(gaps, "  / ")
            spectrum = np.abs(np.fft.rfft(x))
            self.assertAlmostEqual(np.argmax(spectrum) * h.RATE / len(x), hz, delta=8)

    def test_flash_matches_audio(self):
        for wpm, farnsworth in ((6, None), (20, 8)):
            words = h.morse_words("SOS TV 5")
            audio = samples(h.morse_audio(words, 600, wpm, farnsworth))
            flashes = h.morse_flashes(words, wpm, farnsworth)
            self.assertAlmostEqual(sum(s for _, s in flashes), len(audio) / h.RATE, 2)
            t = 0
            for on, sec in flashes:
                mid = int((t + sec / 2) * h.RATE)
                self.assertEqual(np.abs(audio[mid - 100:mid + 100]).max() > 5000, on)
                t += sec

    def test_flash_video(self):
        with tempfile.TemporaryDirectory() as d:
            f = d + "/x.mkv"
            h.write_flash_video(f, h.morse_flashes(h.morse_words("SOS"), 6, None), 6, None)
            raw = h.subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                   capture_output=True).stdout
        frames = np.frombuffer(raw, np.uint8).reshape(-1, 36 * 64)
        self.assertTrue((frames.min(1) == frames.max(1)).all())
        self.assertEqual(set(frames[:, 0]), {0, 255})
        edges = np.flatnonzero(np.diff(frames[:, 0].astype(int)))
        runs = np.diff(edges)
        self.assertEqual("".join("-" if r == 18 else "." if r == 6 else "?" for r in runs[::2]), "...---...")

    def test_farnsworth_speed(self):
        x = samples(h.morse_audio(h.morse_words("PARIS " * 10), 600, 20, 10))
        self.assertAlmostEqual(len(x) / h.RATE, 60, delta=1)

    def test_prosign_and_unknown(self):
        self.assertEqual(h.morse_words("<SK> a"), [["...-.-"], [".-"]])
        self.assertRaises(SystemExit, h.morse_words, "漢")


class Playlist(unittest.TestCase):
    LIST = '''#EXTM3U
#EXTINF:-1 tvg-id="a" tvg-logo="http://l/a.png" group-title="News, World",News One, HD
#EXTVLCOPT:http-user-agent=Special/1.0
http://example.com/1.m3u8
#EXTINF:-1 tvg-logo="file:///etc/x",Two
sub/2.ts
#EXTINF:-1,Bad
file:///etc/passwd
#EXTINF:-1,Kodi
https://example.com/3|User-Agent=K%2F1&Referer=http%3A%2F%2Fr%2F
'''

    def test_remote(self):
        items = h.parse_m3u(self.LIST, "http://host/lists/x.m3u", False)
        self.assertEqual([i["title"] for i in items], ["News One, HD", "Two", "Kodi"])
        self.assertEqual((items[0]["group"], items[0]["user-agent"]), ("News, World", "Special/1.0"))
        self.assertEqual(items[0]["logo"], "http://l/a.png")
        self.assertEqual(items[1], {"title": "Two", "url": "http://host/lists/sub/2.ts"})
        self.assertEqual((items[2]["user-agent"], items[2]["referrer"]), ("K/1", "http://r/"))
        self.assertEqual(h.parse_m3u("/etc/passwd\n", "http://host/", False)[0]["url"], "http://host/etc/passwd")

    def test_local(self):
        items = h.parse_m3u("a/../b.mp4\n/x/y.mkv\n", "/base", True)
        self.assertEqual([i["url"] for i in items], ["/base/b.mp4", "/x/y.mkv"])

    def test_find(self):
        items = [{"title": t} for t in ("Sports News", "News 24", "News")]
        self.assertEqual([h.find_channel(items, w) for w in ("news", "news 2", "sport", "2")], [2, 1, 0, 1])
        self.assertRaises(SystemExit, h.find_channel, items, "9")


if __name__ == "__main__":
    unittest.main()
