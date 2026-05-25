# RPM spec for Cortado — one source build, two output packages:
#   cortado       CLI + headless daemon (no Qt)
#   cortado-tray  optional Qt tray frontend, depends on the base
#
# Build:  rpmbuild -ba packaging/rpm/cortado.spec   (with the source tarball in SOURCES)
# Or feed this spec + tarball to the openSUSE Build Service for deb+rpm across distros.
# See packaging/README.md.

Name:           cortado
Version:        0.1.0
Release:        1%{?dist}
Summary:        Keep your Linux computer active while you're away
License:        GPL-3.0-or-later
URL:            https://github.com/claudio-lavacca/cortado
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  systemd-rpm-macros

# main package = CLI + headless daemon, deliberately Qt-free
Requires:       python3-dbus-fast
Requires:       python3-tomli-w
# level-2 presence simulation needs evdev, but it's lazily imported -> weak dep
Recommends:     python3-evdev

%description
Cortado holds sleep/idle/lock inhibitor locks and can optionally simulate user
presence so application-level idle detection also sees activity. This package
provides the cortado CLI and the headless cortadod user daemon (no Qt).

%package tray
Summary:        System tray frontend for Cortado
Requires:       %{name} = %{version}-%{release}
Requires:       python3-pyside6
%description tray
Qt system tray for Cortado. A thin client of the cortadod D-Bus API; requires
the cortado package and a running cortadod --user service.

%prep
%autosetup -n %{name}-%{version}

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel

%install
%pyproject_install
# The wheel installs all three console scripts into %{_bindir} but knows nothing
# about the system unit / udev / desktop files, so place those by hand. The seds
# rewrite the per-user ~/.local/bin paths (correct for pipx) to /usr/bin (correct
# for a system package); the committed source files are left untouched.

# systemd USER unit
install -Dm0644 packaging/cortadod.service \
        %{buildroot}%{_userunitdir}/cortadod.service
sed -i 's|%%h/.local/bin/cortadod|%{_bindir}/cortadod|' \
        %{buildroot}%{_userunitdir}/cortadod.service

# udev rule for /dev/uinput (level-2 injection)
install -Dm0644 packaging/99-cortado-uinput.rules \
        %{buildroot}%{_udevrulesdir}/99-cortado-uinput.rules

# tray autostart entry
install -Dm0644 packaging/cortado-tray.desktop \
        %{buildroot}%{_sysconfdir}/xdg/autostart/cortado-tray.desktop
sed -i 's|%%h/.local/bin/cortado-tray|%{_bindir}/cortado-tray|' \
        %{buildroot}%{_sysconfdir}/xdg/autostart/cortado-tray.desktop

%post
%systemd_user_post cortadod.service

%preun
%systemd_user_preun cortadod.service

%postun
%systemd_user_postun cortadod.service

%files
%license LICENSE
%doc README.md
%{_bindir}/cortado
%{_bindir}/cortadod
%{_userunitdir}/cortadod.service
%{_udevrulesdir}/99-cortado-uinput.rules
%{python3_sitelib}/cortado/
# the tray Python package ships in the subpackage, keeping base free of Qt code
%exclude %{python3_sitelib}/cortado/tray/
%{python3_sitelib}/cortado-%{version}.dist-info/

%files tray
%{_bindir}/cortado-tray
%{python3_sitelib}/cortado/tray/
%{_sysconfdir}/xdg/autostart/cortado-tray.desktop

%changelog
* Mon May 25 2026 Claudio Lavacca <lavacca.c@gmail.com> - 0.1.0-1
- Initial packaging: cortado (CLI + daemon) and cortado-tray subpackages.
