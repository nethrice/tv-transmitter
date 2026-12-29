#!/bin/bash
# Installs for the current user. ./install.sh --uninstall removes it again.
set -euo pipefail
cd "$(dirname "$0")"
BIN=$HOME/.local/bin UNITS=$HOME/.config/systemd/user CONF=$HOME/.config/tv

if [ "${1:-}" = --uninstall ]; then
  systemctl --user disable --now tv-airplay.service tv-airplay-sound.service 2>/dev/null || true
  systemctl --user stop tv-display.service tv-sound.service tv-web.service 2>/dev/null || true
  rm -f "$BIN/tv" "$BIN/tv-airplay" "$BIN/tv-helper" "$BIN/tv-gui" "$BIN/tv-web" "$BIN/tv-channels.lua" "$UNITS/tv-airplay.service" "$UNITS/tv-airplay-sound.service"
  systemctl --user daemon-reload
  echo "Removed. Your settings are still in $CONF."
  exit
fi

missing=()
for c in mpv ffmpeg python3; do command -v "$c" >/dev/null || missing+=("$c"); done
if [ ${#missing[@]} -gt 0 ]; then
  echo "Missing: ${missing[*]}. On Debian/Ubuntu:"
  echo "  sudo apt install mpv ffmpeg python3 python3-numpy fonts-dejavu-core"
  exit 1
fi

mkdir -p "$BIN" "$UNITS" "$CONF"
install -m 755 bin/tv bin/tv-airplay bin/tv-helper bin/tv-gui bin/tv-web "$BIN/"
install -m 644 bin/tv-channels.lua "$BIN/"
install -m 644 systemd/tv-airplay.service systemd/tv-airplay-sound.service "$UNITS/"
[ -e "$CONF/config" ] || install -m 644 config.example "$CONF/config"
systemctl --user daemon-reload
echo "Installed. Try: tv test"

case ":$PATH:" in *":$BIN:"*) ;; *) echo "Note: $BIN is not in your PATH; log in again or add it." ;; esac
id -nG | grep -qw video || echo "Note: you need display access: sudo usermod -aG video,render $USER, then log in again."
[ "$(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null)" = yes ] ||
  echo "Note: to keep playing after logout and start AirPlay at boot: sudo loginctl enable-linger $USER"
/usr/bin/python3 -Ic "import numpy" 2>/dev/null || echo "Note: SSTV needs numpy: sudo apt install python3-numpy"
command -v uxplay >/dev/null || echo "Note: AirPlay needs UxPlay; see the README."
