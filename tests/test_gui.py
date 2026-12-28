#!/usr/bin/python3
"""Offline tests for bin/tv-gui: the commands its forms build, and the settings file."""
import importlib.machinery, importlib.util, os, re, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bin")
loader = importlib.machinery.SourceFileLoader("tv_gui", os.path.join(BIN, "tv-gui"))
g = importlib.util.module_from_spec(importlib.util.spec_from_loader("tv_gui", loader))
loader.exec_module(g)


def form(name, **values):
    section = next(s for s in g.sections() if s.name == name)
    for k, v in values.items():
        next(f for f in section.fields if f.key == k).value = v
    return section.command()


class Forms(unittest.TestCase):
    def test_defaults_are_short(self):
        self.assertEqual(form("Test card"), ["test"])
        self.assertEqual(form("SSTV", source="test"), ["sstv", "-m", "martin1", "test"])
        self.assertEqual(form("Morse", text="hi"), ["morse", "--", "hi"])

    def test_all_options(self):
        self.assertEqual(form("Test card", card="color", color="navy", text="-a b", sound="on", freq="700", volume="30",
                              time="5", clock=True, guides="off"),
                         "test -c color:navy -s on -f 700 -v 30 -t 5 -k -G --".split() + ["-a b"])
        self.assertEqual(form("Test card", notext=True), ["test", "--", ""])
        self.assertEqual(form("SSTV", image="a b.png", mode="robot36", crop=True, picture=True, mix=True, loop=True,
                              volume="9"), "sstv -m robot36 -p -c -l --mix -v 9".split() + ["a b.png"])
        self.assertEqual(form("SSTV", image="-x.png", output="o.wav", picture=True, loop=True),
                         ["sstv", "-m", "martin1", "-o", "o.wav", "./-x.png"])
        self.assertEqual(form("Morse", text="-", mode="both", freq="800", wpm="5", farnsworth="4", loop=True, solo=True),
                         "morse -m both -f 800 -w 5 --farnsworth 4 -l -- -".split())
        self.assertEqual(form("Play", files="'a b.mp4' http://x/y", loop=True), ["play", "-l", "a b.mp4", "http://x/y"])
        self.assertEqual(form("Playlist", source="http://x/l", channel="News One"), ["m3u", "http://x/l", "News One"])
        self.assertEqual(form("Text", text="a\\nb"), ["text", "a\nb"])
        self.assertEqual(form("Display", resolution="720x480", shape="other", other="14:9"), ["display", "720x480", "14:9"])

    def test_mistakes(self):
        for name, values in (("Play", {}), ("Play", {"files": "'x"}), ("Text", {}), ("SSTV", {}), ("Morse", {}),
                             ("Morse", {"text": "x", "wpm": "40", "mode": "flash"}), ("Test card", {"volume": "101"}),
                             ("Test card", {"freq": "x"}), ("Display", {"shape": "other", "other": "wide"})):
            self.assertRaises(ValueError, form, name, **values)

    def test_lists_match_tv(self):
        """Every card works in tv, and every option in tv's help is offered here."""
        env = {**os.environ, "XDG_CACHE_HOME": tempfile.mkdtemp()}
        for card, _ in g.CARDS:
            if card != "file":
                args = form("Test card", card=card, color="navy")
                p = subprocess.run([g.TV, args[0], "--dry-run", *args[1:]], env=env, capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
        source = open(os.path.join(BIN, "tv-gui")).read()
        for command in ("test", "sstv", "morse"):
            usage = subprocess.run([g.TV, command, "--help"], env=env, capture_output=True, text=True).stdout
            for short, long in re.findall(r"^  (-\w)?,? *(--[\w-]+)", usage, re.M):
                if long not in ("--list", "--dry-run"):
                    self.assertIn(f'"{short or long}"', source, f"{command} {long}")


class Keys(unittest.TestCase):
    def test_typing_stays_in_its_field(self):
        """Fields that appear or disappear while typing must not move the cursor."""
        for name in ("SSTV", "Morse", "Test card", "Display", "AirPlay"):
            app = g.App.__new__(g.App)
            app.sections, app.in_form = [s for s in g.sections() if s.name == name], True
            app.menu = app.row = 0
            section = app.section
            for f in list(section.fields):
                if f.typing and f in section.visible():
                    f.set("")
                    app.row = section.visible().index(f)
                    for c in "/a b.x":
                        app.form_key(c)
                    self.assertEqual(f.value, "/a b.x", f"{name} {f.key}")
                    f.set("")
                elif isinstance(f, g.Choice) and not callable(f.source) and f in section.visible():
                    app.row = section.visible().index(f)
                    for _ in f.options:
                        app.form_key(g.curses.KEY_RIGHT)
                        self.assertIs(section.visible()[app.row], f)


class Config(unittest.TestCase):
    def test_rename(self):
        """Names set by tv are read back the same, and unsafe ones are refused."""
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(d + "/bin")
            open(d + "/bin/systemctl", "w").write("#!/bin/sh\nexit 1\n")
            os.chmod(d + "/bin/systemctl", 0o755)
            env = {**os.environ, "XDG_CONFIG_HOME": d, "XDG_CACHE_HOME": d, "PATH": d + "/bin:" + os.environ["PATH"]}
            tv = lambda *a: subprocess.run([g.TV, *a], env=env, capture_output=True, text=True)
            g.CONFIG = d + "/tv/config"
            self.assertEqual(tv("airplay", "name", " Café TV & more ").returncode, 0)
            self.assertEqual(g.read_config(), {"AIRPLAY_NAME": "Café TV & more"})
            self.assertEqual(tv("airplay", "name").stdout, "Café TV & more\n")
            for bad in ("$(id)", "a`b", 'a"b', "a'b", "a\\b", "a\nb", "x" * 51, "Café TV & more"):
                self.assertEqual(tv("sound", "name", bad).returncode, 1, bad)
            self.assertEqual(tv("sound", "name", "TV Transmitter").returncode, 0)
            self.assertEqual(tv("airplay", "name", "").returncode, 1)
            tv("sound", "name", "")
            self.assertEqual(tv("airplay", "name", "").returncode, 0)
            self.assertEqual(g.read_config(), {})

    def test_sound_volume(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "XDG_CONFIG_HOME": d, "XDG_CACHE_HOME": d}
            tv = lambda *a: subprocess.run([g.TV, "sound", "vol", *a], env=env, capture_output=True, text=True)
            for arg, result in (("150", 150), ("+10", 160), ("+90", 200), ("-10", 190), ("-500", 0), ("+08", 8), ("100", 100)):
                self.assertEqual(tv(arg).stdout, f"sound-only volume: {result}%\n", arg)
                self.assertEqual(tv().stdout, f"sound-only volume: {result}%\n", arg)
            for bad in ("201", "x", "", "1.5", "-", "9999", "$(id)"):
                self.assertEqual(tv(bad).returncode, 1, bad)

    def test_write(self):
        with tempfile.TemporaryDirectory() as d:
            g.CONFIG = d + "/tv/config"
            g.write_config({"AIRPLAY_NAME": "My TV", "TV_AUDIO": ""})
            open(g.CONFIG, "a").write("# note\nTV_RESOLUTION=720x480\n")
            g.write_config({"AIRPLAY_NAME": "Café", "TV_AUDIO": "x/y"})
            self.assertEqual(g.read_config(), {"TV_RESOLUTION": "720x480", "AIRPLAY_NAME": "Café", "TV_AUDIO": "x/y"})
            self.assertIn("# note", open(g.CONFIG).read())
            shell = subprocess.run(["bash", "-c", '. "$1"; echo "$AIRPLAY_NAME"', "_", g.CONFIG], capture_output=True, text=True)
            self.assertEqual(shell.stdout, "Café\n")
            for bad in ("$(id)", "a`b", 'a"b', "a\\b", "a\nb"):
                self.assertRaises(ValueError, g.write_config, {"AIRPLAY_NAME": bad})


if __name__ == "__main__":
    unittest.main(warnings="ignore")
