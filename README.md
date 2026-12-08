# Monoeater Uploader

A small Windows app for swapping firmware on an M-VAVE FM-1 synth: pick a `.fwsc` from a list, press twice, and the FM-1 comes back running it. Built for swapping mid-performance while other sounds keep playing.

**Manual:** [manual/Monoeater-Uploader-Manual.pdf](manual/Monoeater-Uploader-Manual.pdf) (A4, print) · [manual/index.html](manual/index.html) (web)

## Set up

1. Install Python 3.12 from python.org, then the MIDI parts:
   ```
   py -3.12 -m pip install mido python-rtmidi
   ```
2. Put your `.fwsc` builds in `firmwares\` (or choose any folder in the app).
3. Double-click `Uploader.bat`. `Uploader (demo).bat` fakes an FM-1, so you can try it without the synth.

## Keys

| Key | Does |
| --- | --- |
| ↑ ↓ or 1-9 | select |
| UPLOAD, then CONFIRM | flash that row (first click arms it for 2.5 s, second click flashes) |
| Enter, Enter | flash the selected row |
| Esc | cancel an armed flash |
| F5 | rescan the folder and check the FM-1 |
| Ctrl+O | choose folder |
| Ctrl+T | pin window on top |

## Notes

- Windows lets one program at a time use a MIDI port: if your DAW has the FM-1's port open, the app can't find it. Turn the FM-1 off in the DAW's MIDI settings.
- The FM-1 is silent while it rewrites itself. Plan a gap in the set.
- The app only touches MIDI while checking or flashing, and runs at below-normal CPU priority.
- If a flash gets cut off, flash again: the FM-1 waits in update mode. Back to stock: hold OCT− while switching on, then install M-VAVE's firmware.
- Settings (folder, window, pin, last flashed) are saved in `uploader.json`.

## Credits

`fm1_install.py` is the USB-MIDI installer from fm1-base, © 2026 Charles Vestal and Leo Kuroshita (Hügelton Instruments), MPL-2.0. Unofficial; not affiliated with M-VAVE. Installing custom firmware is at your own risk.
