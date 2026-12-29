# tv-transmitter

Put video, IPTV playlists, text, test cards, SSTV, Morse code and AirPlay on the HDMI output of a headless Linux
machine. Made for a home server feeding a low-power analog TV transmitter
through an HDMI-to-analog converter, but any screen on the HDMI port works.
No desktop is needed: it draws straight to the display, and works over SSH.

```
tv play movie.mp4            # video, audio, image or direct stream URL
tv play -l a.mp4 b.png       # loop a playlist
tv text "Dinner's ready"     # big centred text
uptime | tv text             # show a command's output
tv test                      # test card with overscan guides and a tone
tv m3u list.m3u news         # open a playlist at a channel
tv sstv photo.jpg            # send a picture as SSTV sound
tv morse "CQ CQ"             # Morse code beeps
tv airplay on                # AirPlay receiver for iPhone, iPad and Mac
tv stop                      # back to the console
tv gui                       # all of it in a menu
tv web                       # the same menu as a web page
```

## Menu

`tv gui` opens a keyboard-driven menu in the terminal, made for use over SSH.
Nothing of it appears on the TV. It covers every command and option: playing
files and playlists, searching channels, test cards, SSTV, Morse, resolution,
AirPlay, settings and logs, with live status at the top. Use the arrow keys, Tab
and Enter; F1 lists all keys. It also shows the `tv` command each form would run.

### Web page

`tv web` serves the same menu as web pages for phones and computers, with a player
bar on top and the whole playlist to search and pick from. The pages also work
without scripts. Channel logos are loaded from wherever the playlist says.

```
tv web                                    # port 8090, for everyone on your network
tv web --password                         # asks you for a password to set
tv web --bind 127.0.0.1 --port 8000       # this machine only, another port
tv web stop
```

Files to play can be chosen on the server or on the computer or phone showing the
page. Those are copied to `~/.cache/tv/uploads` and removed when something else is
uploaded a day or more later.

It runs in the background until you stop it or reboot. Without a password, anyone
on your network can control the TV, browse file names and play or overwrite files
your user can; visitors from the internet are refused. The connection is not encrypted, so do not open it
to the internet; use a VPN or an HTTPS proxy for that.

## Install

You need Linux with systemd, a kernel display driver (KMS) and, for sound,
PipeWire or PulseAudio. On Debian or Ubuntu:

```
sudo apt install mpv ffmpeg python3 python3-numpy fonts-dejavu-core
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

## Playlists

```
tv m3u channels.m3u                 # a file or an http(s) link
tv m3u https://example.com/tv.m3u "news"   # start at a channel, by name or number
tv channels                         # list the channels; add words to search
tv next      tv prev      tv goto 12      tv goto "news"
tv pause     tv resume    tv seek +30     tv vol 60     tv mute     tv now
```

`tv play list.m3u` works too, and the controls also work on ordinary videos.
`tv goto` reopens the last playlist if nothing is playing. A channel that does
not respond is skipped. User agents and referrers set in the playlist are used.
Bring your own playlist: none are included.

## SSTV

`tv sstv photo.jpg` sends a picture as slow-scan television sound, over whatever
is on screen. Point an SSTV app's microphone at the TV to receive it.

```
tv sstv -m robot36 photo.jpg     # choose a mode
tv sstv -p photo.jpg             # show the picture on the TV too
tv sstv -o out.wav photo.jpg     # save the sound instead
tv sstv --list                   # all modes, sizes and durations
```

Modes: Martin 1-4, Scottie 1-4 and DX, Robot 36 and 72, Robot black and white
8/12/24/36, PD 50/90/120/160/180/240/290, Pasokon P3/P5/P7, Wraase SC2-120/180.

The sound of a playing video is muted meanwhile, since it would spoil the
picture; `--mix` keeps it. AirPlay sound is not muted.

## Morse code

```
tv morse "CQ CQ DE TV"           # beeps, over whatever is on screen
tv morse -f 800 -w 20 "HELLO"    # pitch in Hz (default 600), words per minute (15)
tv morse -m flash "HELLO"        # the screen flashes white on black, no sound
tv morse -m both -l "SOS"        # flashes and beeps together, repeating
tv stop sound                    # stop SSTV or Morse beeps, keep the picture
```

**Flashing lights can trigger seizures in people with photosensitive epilepsy.**
Flashing therefore defaults to 6 words per minute, which stays under 3 flashes a
second. `-w` can go faster; `tv` warns when it passes that limit.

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

### Sound only

`tv sound on` adds a second, sound-only AirPlay device called **TV Sound**. It
never touches the screen, so a picture, video or test card stays up meanwhile.

```
tv sound on
tv play -l picture.png       # keep a picture on the TV
tv sound mix                 # other sounds play too (default)
tv sound solo                # mute what tv is playing while a phone is connected
tv sound vol 150             # louder: 0-200, 100 is normal; also +10 and -10
```

Use it for music, podcasts, radio or anything else with sound. On the phone, tap
the AirPlay button in the player and pick **TV Sound**.
Volume changes apply within a second or two (this needs WirePlumber; elsewhere,
after `tv sound restart`). Above 100 it can distort if the HDMI output itself is
already near full volume.
Do not use Screen Mirroring for this. It uses ports 7200-7202.

### Names

```
tv airplay name "Living room TV"    # the mirroring device
tv sound name "Living room sound"   # the sound-only device
tv sound name ""                    # back to the default name
```

## Resolution and screen shape

One setting changes the HDMI signal for everything: video, cards, text, Morse
and AirPlay.

```
tv display                  # show the current setting
tv display list             # resolutions the display or converter accepts
tv display 720x480 4:3      # NTSC-style signal for a 4:3 TV
tv display 720x576 4:3      # PAL-style signal for a 4:3 TV
tv display 4:3              # change only the shape
tv display default          # back to 1280x720
```

The shape is that of the screen itself. If the circle on `tv test` looks like an
egg, the shape is wrong. The setting applies from the next `tv` command. The text
console keeps its own resolution.

## Settings

The display and sound output are detected automatically. To override them, edit
`~/.config/tv/config`; see [config.example](config.example).

## Troubleshooting

- `tv log` shows the player's log; `journalctl --user -u tv-airplay` shows AirPlay's.
- No picture on the TV: check the channel, and PAL/NTSC on the converter.
- The default signal is 1280x720. If your display does not accept that, choose
  another with `tv display`.
- Old graphics cards can hang when the screen changes hands many times in a few
  seconds. `journalctl -k` then shows driver timeouts, and a reboot is needed.
- With more than one graphics card, the player picks the card itself.
- `tests/render-cards.sh` renders every card to a file, and `tests/test_helper.py`,
  `tests/test_gui.py` and `tests/test_web.py` check the rest. None of them use the display.

Tested on Debian 13 with an NVIDIA GeForce 210 (nouveau) and a MacroSilicon
HDMI-to-analog converter. Reports from other hardware are welcome.

Rules for transmitting, even at low power, differ by country; check yours.

## License

[MIT](LICENSE)
