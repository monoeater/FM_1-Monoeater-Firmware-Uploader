# Monoeater Uploader

A lightweight firmware uploader for the M-VAVE FM-1, designed to make it easy to swap between your favourite downloaded firmwares. Keep them in one folder, pick one from the list and press twice.

![Monoeater Uploader, with Monoeater-glitch armed and waiting for its second press (demo-mode capture)](docs/img/uploader.png)

- **Manual:** [monoeater.github.io/FM_1-Monoeater-Firmware-Uploader/manual](https://monoeater.github.io/FM_1-Monoeater-Firmware-Uploader/manual/), every control, key and stage of a flash (source in `docs/manual/`). As a PDF, 2 portrait A4 pages: [English](docs/Monoeater-Uploader-Manual.pdf), [Bahasa Indonesia](docs/Monoeater-Uploader-Manual-id.pdf). [Manual dalam Bahasa Indonesia](https://monoeater.github.io/FM_1-Monoeater-Firmware-Uploader/manual/id/).
- **Try it:** the [front page](https://monoeater.github.io/FM_1-Monoeater-Firmware-Uploader/) has a copy of the app you can click.
- **Download:** [the zip](https://github.com/monoeater/FM_1-Monoeater-Firmware-Uploader/archive/refs/heads/main.zip).

## Set up

1. Install Python 3.12 from python.org, then the MIDI parts:
   ```
   py -3.12 -m pip install mido python-rtmidi
   ```
2. Put your `.fwsc` files in `firmwares\` (or choose any folder in the app).
3. Double-click `Monoeater-Uploader.bat`.

## Keys

| Key | Does |
| --- | --- |
| ↑ ↓ or 1-9 | select |
| UPLOAD, then CONFIRM | flash that row (the first click arms it for 2.5 s) |
| Enter, Enter | flash the selected row |
| Esc | cancel an armed flash |
| F5 | rescan the folder and check the FM-1 |
| Ctrl+O | choose folder |
| Ctrl+T | pin window on top |

## On stage

- Windows lets one program at a time use a MIDI port. If your DAW has the FM-1's port open, the app can't find it, so turn the FM-1 off in the DAW's MIDI settings.
- The FM-1 is silent while it rewrites itself. Plan a moment in the set where other sounds carry it.
- The app only touches MIDI while checking or flashing, and runs at below-normal CPU priority.
- If a flash gets cut off, flash again: the FM-1 waits in update mode. To go back to stock, hold OCT− while switching on, then install M-VAVE's firmware.

## Files

- `uploader.pyw` the app; `fm1_install.py` the installer it uses; `Monoeater-Uploader.bat` the launcher
- `firmwares/` your firmware files (ignored by git); `uploader.json` your settings (ignored by git)
- `docs/` the website and manual (English, and Indonesian in `id/`), published to GitHub Pages by `.github/workflows/pages.yml`

## Credits

`fm1_install.py` is the USB-MIDI installer from [fm1-base](https://github.com/charlesvestal/fm1-base), © 2026 Charles Vestal and Leo Kuroshita (Hügelton Instruments), MPL-2.0. Not affiliated with M-VAVE. Installing custom firmware is at your own risk.
