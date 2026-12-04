# PrintCTL — Linux 3D printer dashboard (early prototype)

PrintCTL is a local, English-language dashboard for a Linux host and a Marlin-compatible USB serial printer. It currently provides live temperature monitoring, firmware capability reporting, a raw serial console, a simple simulator and an offline G-code inspector. The inspector does not upload or print files. This is **not yet a full Pronterface replacement**, and no real RAMPS hardware has been tested.

## Install on Linux

Requires Python 3, Python's `venv` module, pip, a desktop browser, and Internet access to install pyserial. On Debian/Ubuntu, for example, first install `python3`, `python3-venv`, and `python3-pip` using your distribution's package manager. Then, from this repository:

```sh
./install.sh
```

The installer creates a virtual environment and installs pyserial under `${XDG_DATA_HOME:-~/.local/share}/printctl`, and adds a per-user application-menu entry. It does not require sudo, modify system files, install udev rules, or change group membership. Launch **PrintCTL** from the menu or run `~/.local/share/printctl/run.sh --open` (use your custom XDG data directory if set). A terminal remains open while the server runs; closing it stops the app. The installer can be rerun to update the installed copy. To remove it, run `./uninstall.sh` from this repository. Stop any running copy separately. The installer requires an online Python package index unless pyserial is already available to pip.

For development without installation:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run.sh --open
```

Open http://127.0.0.1:8000 if the browser doesn't launch. The simple simulator works even without pyserial. Only one process can use the same port; if port 8000 is busy, run `PORT=8321 ./run.sh --open`. By default the server binds only to localhost; it has no authentication, so never expose it to a network.

## Connecting a printer

Choose USB serial and select a detected port, refresh the list after plugging in, or enter a custom `/dev/...` character-device path (including `/dev/serial/by-id/...` and `/dev/printctl`). Select or type the baud rate (300–4,000,000). Advanced settings allow data bits, parity, stop bits, startup delay, acknowledgement timeout, and temperature polling interval. Defaults are 8N1, 2 s startup, 8 s acknowledgement timeout, and 3 s polling. Use the values required by your printer; unsupported serial settings or baud rates may be rejected by the operating system or adapter. Changes apply at the next connection and are not persisted. Only local serial devices are supported; network/proprietary printers and firmware that does not understand Marlin-style M115/M105 and acknowledgements are not guaranteed to work. Check the device is visible with `ls -l /dev/ttyUSB* /dev/ttyACM*` (not every device uses these names). If access is denied, check device permissions and the distribution's serial-device group (often `dialout`); group changes typically require logging out and back in. Opening a serial port can reset an Arduino; the app waits the configured startup delay before requesting firmware information. It requests M115 once, then M105 at the configured interval while the command channel is idle. Values are marked stale after the larger of ten seconds or three polling intervals plus two seconds; unavailable values are shown as `—`. Coordinates appear only if the firmware sends an M114-style response; fan speed is unknown on real hardware. Chart history is in-memory and cleared when the connection changes. The simulator is a basic approximation, not a Marlin protocol or thermal simulator.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Tests run without hardware and include parser, simulated serial acknowledgement and cable-loss tests. With pyserial installed, an additional integration test uses a Linux pseudo-terminal and exercises custom port and baud settings through the HTTP API. They do not establish hardware safety or print reliability.

## Safety and limitations

This is a monitoring prototype, **not a safe print controller**. It does not implement file streaming, print progress, emergency priority queues, resend/checksum recovery, EEPROM snapshots, job recovery, thermal protections, calibration, persistence, or a physical emergency stop. Raw console commands are sent to hardware and can move or heat it; review them carefully. Quick actions are simulator-only; capability-dependent hardware controls are not implemented. An acknowledgement timeout closes the connection, but **neither unplugging nor disconnecting turns off heaters or guarantees safety**. Supervise the printer and use hardware/firmware safety mechanisms.

The more extensive architecture in the project handoff (including a 21-test FastAPI core and Marlin simulator) was not present in this repository and has not been represented as implemented here.

## AppImage (x86_64)

The `Build Linux AppImage` GitHub Actions workflow builds a self-contained x86_64 AppImage and publishes it as a workflow artifact. From GitHub, open **Actions → Build Linux AppImage**, choose a successful run for the intended branch and download **PrintCTL-x86_64-AppImage**. Unzip the artifact and run:

```sh
sha256sum -c PrintCTL-x86_64.AppImage.sha256
chmod +x PrintCTL-x86_64.AppImage
./PrintCTL-x86_64.AppImage
```

It opens the browser dashboard and stays running in the terminal. Close the terminal or press Ctrl+C to stop it; stopping does not turn off heaters. Some systems need FUSE support for AppImages. If FUSE is unavailable, try `APPIMAGE_EXTRACT_AND_RUN=1 ./PrintCTL-x86_64.AppImage`. The AppImage requires an x86_64 Linux system with a compatible glibc and a browser; serial device permissions are still required. It does not install a desktop-menu entry or update itself. To update, download the artifact from a newer successful run and replace the previous AppImage; verify its checksum first. These artifacts are not releases and expire according to GitHub's artifact retention policy.

To build locally on x86_64 Linux, install `gh`, authenticate if necessary, and run `./packaging/build-appimage.sh`. The script downloads pinned upstream python-build-standalone and appimagetool binaries and verifies their SHA-256 hashes; it also installs pinned pyserial from PyPI. Output is in `dist/`. The AppImage packaging is not a guarantee of compatibility with all distributions or printer firmware.
