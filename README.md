# tv-transmitter

Put video, text, test cards and AirPlay on the HDMI output of a headless Linux
machine. Made for a home server feeding a low-power analog TV transmitter
through an HDMI-to-analog converter, but any screen on the HDMI port works.
No desktop is needed: it draws straight to the display, and works over SSH.

```
tv play movie.mp4            # video, audio, image or direct stream URL
tv play -l a.mp4 b.png       # loop a playlist
tv text "Dinner's ready"     # big centred text
uptime | tv text             # show a command's output
tv test                      # test card with overscan guides and a tone
tv airplay on                # AirPlay receiver for iPhone, iPad and Mac
tv stop                      # back to the console
```

## Install

You need Linux with systemd, a kernel display driver (KMS) and, for sound,
PipeWire or PulseAudio. On Debian or Ubuntu:

```
sudo apt install mpv ffmpeg python3 fonts-dejavu-core
git clone https://github.com/nethrice/tv-transmitter
cd tv-transmitter
./install.sh
```

It installs for your user only and prints a note if you still need display
access or lingering (which keeps things playing after you log out).
`./install.sh --uninstall` removes it.

Nothing else may be using the display, so stop any desktop running on it.

## Test cards

```
tv test "Channel 5"                        # default card, your text
tv test -c motion -s off "Hello"           # moving card, silent
tv test -c bounce -t 30 "MY TV"            # bouncing text, stops after 30s
tv test -c smpte -s on -v 30 -k "On air"   # constant quiet tone and a clock
tv test -c card.png ""                     # your own picture, no text
```

| Type | Cards |
|---|---|
| Still | `bars` (default), `smpte`, `pal`, `grid`, `ramp`, `color:NAME` |
| Moving | `classic`, `motion`, `zone`, `plasma`, `noise`, `life`, `fractal`, `bounce` |
| Timing | `sync`: flash and beep together, once a second |
| Your own | path to an image or video |

`tv test --help` lists every option. On the default card, the red, yellow and
green boxes show how much of the edge your TV cuts off, and the circle looks
like an egg if the converter stretches the picture.

`zone`, `plasma` and `fractal` are drawn by the CPU and use about one core each.

## AirPlay

AirPlay uses [UxPlay](https://github.com/FDH2/UxPlay). On Debian or Ubuntu:

```
sudo apt install uxplay avahi-daemon gstreamer1.0-libav gstreamer1.0-pulseaudio \
  gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
tv airplay on
```

Then choose **TV Transmitter** under Screen Mirroring. Other `tv` commands pause
AirPlay, and it comes back when they finish.

- There is no PIN: anyone on your network can cast to it.
- Copy-protected video (Netflix, Apple TV+ and so on) does not work.
- It listens on TCP and UDP ports 7100-7102; discovery uses UDP 5353.
- If a Docker container such as Scrypted already runs avahi on the host network,
  leave the host's avahi off and set `AIRPLAY_MDNS_CONTAINER`. The container
  needs Python 3, and your user needs access to Docker.

## Settings

The display and sound output are detected automatically. To override them, edit
`~/.config/tv/config`; see [config.example](config.example).

## Troubleshooting

- `tv log` shows the player's log; `journalctl --user -u tv-airplay` shows AirPlay's.
- No picture on the TV: check the channel, and PAL/NTSC on the converter.
- AirPlay needs an output that accepts 1280x720.
- With more than one graphics card, the player picks the card itself.
- `tests/render-cards.sh` renders every card to a file without using the display.

Tested on Debian 13 with an NVIDIA GeForce 210 (nouveau) and a MacroSilicon
HDMI-to-analog converter. Reports from other hardware are welcome.

Rules for transmitting, even at low power, differ by country; check yours.

## License

[MIT](LICENSE)
