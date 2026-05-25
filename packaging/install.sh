#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
WITH_UINPUT=0
[[ "${1:-}" == "--uinput" ]] && WITH_UINPUT=1

# 1. install the package for the current user (with the tray extra for PySide6)
if command -v pipx >/dev/null 2>&1; then
  pipx install --force --system-site-packages "$ROOT[tray]"
else
  pip install --user "$ROOT[tray]"
fi

# 2. systemd --user unit
mkdir -p "$HOME/.config/systemd/user"
install -m644 "$HERE/cortadod.service" "$HOME/.config/systemd/user/cortadod.service"
systemctl --user daemon-reload
systemctl --user enable --now cortadod.service

# 3. D-Bus session activation file (absolute path required)
mkdir -p "$HOME/.local/share/dbus-1/services"
cat > "$HOME/.local/share/dbus-1/services/org.cortado.Daemon.service" <<EOF
[D-BUS Service]
Name=org.cortado.Daemon
Exec=$HOME/.local/bin/cortadod
SystemdService=cortadod.service
EOF

# 4. tray autostart (%h is a systemd specifier, not a .desktop field code, so
#    substitute the absolute home path when writing the autostart entry)
mkdir -p "$HOME/.config/autostart"
sed "s|%h|$HOME|g" "$HERE/cortado-tray.desktop" \
  > "$HOME/.config/autostart/cortado-tray.desktop"
chmod 644 "$HOME/.config/autostart/cortado-tray.desktop"

# 5. optional uinput access for level-2 injection
if [[ $WITH_UINPUT == 1 ]]; then
  # evdev compiles from sdist; needs python dev headers (e.g. sudo dnf install python3-devel)
  if command -v pipx >/dev/null 2>&1; then
    pipx inject cortado "evdev>=1.6"
  else
    pip install --user "evdev>=1.6"
  fi
  sudo install -m644 "$HERE/99-cortado-uinput.rules" /etc/udev/rules.d/99-cortado-uinput.rules
  sudo udevadm control --reload-rules
  sudo udevadm trigger
  sudo usermod -aG input "$USER"
  echo "Added $USER to 'input' group — log out and back in for uinput injection."
fi

echo "Cortado installed. Try: cortado on --for 1h"
