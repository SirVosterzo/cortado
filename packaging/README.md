# Packaging Cortado

Cortado ships as **two packages from one source tree**, mirroring the Qt-free
seam the codebase already enforces:

| Package        | Contents                                | Notable deps                     |
|----------------|-----------------------------------------|----------------------------------|
| `cortado`      | `cortado` CLI + headless `cortadod` daemon, systemd user unit, udev rule | `dbus-fast`, `tomli-w` (no Qt); `evdev` recommended |
| `cortado-tray` | `cortado-tray` Qt frontend + autostart entry | `cortado` (same version) + `PySide6` |

Installing the daemon on a headless box never pulls in Qt. `cortado-tray` is a
thin D-Bus client of `cortadod` and depends on the base package.

Source files in this directory (`cortadod.service`, `99-cortado-uinput.rules`,
`cortado-tray.desktop`) target a **per-user** install (`~/.local/bin`, correct
for `pipx`). The system package builds below rewrite those paths to `/usr/bin`
at build time and leave the committed files untouched.

## RPM (Fedora / openSUSE / RHEL)

```bash
# from a release tarball named cortado-0.1.0.tar.gz in ~/rpmbuild/SOURCES/
rpmbuild -ba packaging/rpm/cortado.spec
```

Produces `cortado` and `cortado-tray` RPMs. The `%exclude` of
`cortado/tray/` keeps the base RPM's filesystem free of Qt-importing modules,
not just free of the Qt dependency.

## Debian / Ubuntu

```bash
# build the upstream tarball the 3.0 (quilt) format expects, then build
git archive --format=tar.gz --prefix=cortado-0.1.0/ \
    -o ../cortado_0.1.0.orig.tar.gz HEAD
dpkg-buildpackage -us -uc -b
```

Produces `cortado_*.deb` and `cortado-tray_*.deb` in the parent directory.
For quick local iteration you can switch `debian/source/format` to
`3.0 (native)` and use version `0.1.0` (no `-1`), which skips the orig tarball.

## Recommended: one source, many distros via OBS

The [openSUSE Build Service](https://build.opensuse.org) consumes the spec +
tarball (and the `debian/` dir) and builds **both** `.rpm` and `.deb` for
Fedora, openSUSE, Debian, and Ubuntu from a single project. This is the
lowest-maintenance way to cover the mainstream distros without running separate
pipelines.

## Dependency caveat

`python3-pyside6` and `python3-tomli-w` are widely packaged, but
`python3-dbus-fast` availability varies by distro/release. If a target lacks
it, either request/vendor it, or build a self-contained package with
[`fpm`](https://github.com/jordansissel/fpm) that bundles a virtualenv:

```bash
fpm -s python -t rpm --python-bin python3 .   # or -t deb
```

`fpm` sidesteps the dependency-availability problem at the cost of a larger
package and no shared-with-distro Python libs.

## What is NOT packaged this way

- **AppImage / Flatpak** are a poor fit: Cortado is a systemd user daemon that
  must reach logind over D-Bus and write `/dev/uinput`. The single-binary and
  sandbox models fight that, and can't install the udev rule or systemd unit.
- **pipx / PyPI** is the per-user path and needs no packaging here:
  `pipx install cortado` (or `cortado[tray]`) matches the committed
  `~/.local/bin` unit paths directly.

## Post-install steps for users

The systemd **user** unit is intentionally not force-enabled for every user.
After install:

```bash
systemctl --user enable --now cortadod          # start the daemon
```

For level-2 presence simulation (`/dev/uinput`), the udev rule grants the
`input` group access. Ensure your user is in that group and re-log:

```bash
sudo usermod -aG input "$USER"                  # then log out / back in
sudo udevadm control --reload && sudo udevadm trigger   # or reboot
```
