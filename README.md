# VoxType

VoxType is a local voice-to-text typing application. The checked-in Python entry point and installed command still use the **WhisperFlow** name (`whisperflow.py`, `whisperflow`); configuration and service paths use `whisperflow` as well. This README uses VoxType as the repository/product name and WhisperFlow when referring to those existing commands and paths.

Speech recognition runs through `faster-whisper` on the local machine. The selected model may need to be downloaded before first use; after it is available, transcription is performed locally. Microphone, input-monitoring, clipboard, and accessibility permissions depend on the operating system and desktop session.

## Platform support

| Platform | Setup in this repository | Input and typing path | Notes |
| --- | --- | --- | --- |
| Linux | `install.sh` (written for Arch Linux) | `evdev`/`uinput` when available; fallback paths depend on the desktop | Requires audio/input system packages and appropriate device permissions. The installer currently installs a subset of `requirements.txt`. |
| Windows | `install.ps1` | `pynput`, clipboard, and paste behavior | Run in a desktop session and grant any requested permissions. |
| macOS | Manual Python environment setup | `pynput`, clipboard, and paste behavior | The repository has no dedicated macOS installer; permission and behavior coverage is not documented as tested. |

These paths are present in code and install scripts; they are not a claim of testing on every distribution or OS release. Wayland, X11, remote sessions, and application-specific input behavior can differ.

## Linux installation (Arch Linux)

The checked-in `install.sh` is labeled for Arch Linux. Review it before running because it installs packages and configures a user service. The script lists PipeWire, `wl-clipboard`, `libnotify`, Python, and input permissions as relevant. Other Linux distributions may need equivalent packages and manual setup.

```bash
git clone https://github.com/nikkkx/voxtype.git
cd voxtype
less install.sh
./install.sh
```

After installation, the command is named `whisperflow`:

```bash
whisperflow --test-mic
whisperflow --status
```

The installer also provides foreground/background and user-service options; see its output and `install.sh` for the exact commands. Avoid granting broad input-device access unless you understand the effect.

## Windows installation

Use Python 3.10 or newer and PowerShell. Review `install.ps1` before running; it creates a virtual environment and installs Python packages.

```powershell
git clone https://github.com/nikkkx/voxtype.git
cd voxtype
Get-Content .\install.ps1
.\install.ps1
```

The script prints the command for launching the installed `whisperflow.py`. Microphone and accessibility behavior depends on Windows settings and the active desktop session.

## macOS manual setup

The repository does not include a macOS installer. The application uses `sounddevice`, `pynput`, and clipboard support; install compatible system audio dependencies for your machine, then create an isolated environment and install the declared requirements:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python whisperflow.py
```

Grant microphone and accessibility permissions if macOS requests them. macOS behavior has not been verified by this README update.

## Configuration

The application reads its configuration from `~/.config/whisperflow/config.json`. Start with non-sensitive settings and check the defaults and supported options in `whisperflow.py`. Do not put private credentials or personal information in a shared example configuration.

## Dependencies and verification

`requirements.txt` is the shared dependency list; `evdev` is limited to Linux with a platform marker. It currently uses open-ended version requirements rather than a lock file, so installs are not fully reproducible. Use a disposable virtual environment for setup. This repository does not currently include automated tests or a CI workflow; platform-specific smoke checks should be run on the target OS before relying on global input or microphone features.
