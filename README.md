# PrintCTL — Linux desktop 3D printer monitor (early prototype)

PrintCTL is an English-language Linux desktop application. It opens in its own Qt window; it does not launch or require an external browser. Its interface uses an embedded Qt WebEngine and a local HTTP server bound to a random localhost port for the lifetime of the application. The server has no authentication: do not expose it to a network. A normal graphical Linux desktop and compatible system graphics libraries/drivers are required.

This is **not yet a full Pronterface replacement**. It provides live temperature monitoring, firmware capability reporting, raw serial console, basic simulator and offline G-code inspector. No real RAMPS hardware has been tested.

## AppImage on Linux x86_64

Download the AppImage and matching SHA-256 file from the project Releases page, then:

```sh
sha256sum -c PrintCTL-x86_64.AppImage.sha256
chmod +x PrintCTL-x86_64.AppImage
./PrintCTL-x86_64.AppImage
```

The AppImage includes Python, pyserial and Qt; you do not need a Python installation or separate browser. You still need an x86_64 graphical Linux environment, compatible glibc, graphics libraries/drivers and serial-device permissions. Some systems need FUSE support for AppImages; alternatively use `APPIMAGE_EXTRACT_AND_RUN=1 ./PrintCTL-x86_64.AppImage`. It does not install a menu entry or update itself. To update, download the new release and replace the old AppImage.

## Install from source

Requires Python 3, venv and pip; Internet access is required during installation. On Arch Linux, install `git`, `python`, and `python-pip`; on Debian/Ubuntu install `git`, `python3`, `python3-venv` and `python3-pip` through the package manager. In this repository:

```sh
./install.sh
```

This installs a per-user copy and creates an application-menu entry. It does not change system files or serial permissions. Launch **PrintCTL** from the menu or with `~/.local/share/printctl/run.sh`. Re-run `./install.sh` after updating the repository. `./uninstall.sh` removes the per-user copy. Developers can create a venv, `pip install -r requirements.txt` and run `./run.sh`. Qt WebEngine and graphics dependencies must be available on the host. Do not run Qt WebEngine as root.

## Fast source-based updates (no AppImage re-download)

For development and frequent testing, clone this repository once and run:

```sh
./dev.sh
```

On first run this creates `.venv` and downloads Qt and pyserial. The source version supports Python 3.9–3.14; Python 3.14 uses PySide6 6.10.3, while older supported versions use 6.8.3; on later runs it reuses them and launches the desktop application. After a new source update is published, close the app and run `./dev.sh --update` from the repository. This performs `git pull --ff-only` and runs the updated source; it does not download a new AppImage. pip only runs again if the pinned requirements change or imports are missing. Keep local changes committed or stashed before updating. This development copy is separate from the installed copy and AppImage; it does not update either one. For a per-user menu install after updating, run `./install.sh` separately.

## Connecting a printer

Choose USB serial and select a detected port, refresh the list after plugging in, or enter a custom `/dev/...` character-device path (including `/dev/serial/by-id/...` and `/dev/printctl`). Select or type the baud rate (300–4,000,000). Advanced settings allow data bits, parity, stop bits, startup delay, acknowledgement timeout, and temperature polling interval. Defaults are 8N1, 2 s startup, 8 s acknowledgement timeout, and 3 s polling. Use the values required by your printer; unsupported serial settings or baud rates may be rejected by the operating system or adapter. Changes apply at the next connection and are not persisted. Only local serial devices are supported; network/proprietary printers and firmware that does not understand Marlin-style M115/M105 and acknowledgements are not guaranteed to work.

If access is denied, check device permissions and the distribution's serial-device group (often `uucp` on Arch or `dialout` on Debian); group changes typically require logging out and back in. Opening a serial port can reset an Arduino; the app waits the configured startup delay before requesting firmware information. It requests M115 once, then M105 at the configured interval while the command channel is idle. Values are marked stale after the larger of ten seconds or three polling intervals plus two seconds; unavailable values are `—`. Coordinates appear only if the firmware sends an M114-style response; fan speed is unknown on real hardware. Chart history is in-memory and cleared when the connection changes. The simulator is a basic approximation, not a Marlin protocol or thermal simulator.

## Tests and building

`python3 -m unittest discover -s tests -v` runs hardware-free tests. With pyserial installed, a pseudo-terminal test exercises custom serial settings through HTTP. Tests do not establish hardware safety or print reliability. The GitHub Actions workflow builds and tests the AppImage and uploads a downloadable artifact; the build script is `./packaging/build-appimage.sh`. It requires `gh` and Internet access; pinned upstream binaries are checked against SHA-256. The packaged desktop smoke test uses a headless Qt platform and disables the Chromium sandbox **only in CI**; normal launches do not disable it.

## Safety and limitations

This is a monitoring prototype, **not a safe print controller**. It does not implement file streaming, print progress, a general emergency priority queue, resend/checksum recovery, EEPROM snapshots, job recovery, thermal protections, calibration, persistence, or a physical emergency stop. The experimental emergency button bypasses queued commands for M112 only when M115 explicitly reports `Cap:EMERGENCY_PARSER:1`; it then closes the link. The simulator supports the button too. This sends bytes without waiting for acknowledgement, so actual delivery and shutdown are **not confirmed**. A blocked or failed serial write can delay or prevent delivery. It is no substitute for a physical emergency stop or power switch. Raw console commands are sent to hardware and can move or heat it; review them carefully. Quick actions are simulator-only; capability-dependent hardware controls are not implemented. An acknowledgement timeout closes the connection, but **neither unplugging nor disconnecting turns off heaters or guarantees safety**. Supervise the printer and use hardware/firmware safety mechanisms.
