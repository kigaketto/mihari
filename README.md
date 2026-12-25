# Kigaketto Mihari

[English](README.md) | [日本語](README.ja.md)

**KIGAKETTO — Thoughtful tools, in your pocket.**

A set of small tools that watch over the "quietly annoying moments" on
Windows. It runs on the Python 3.12 standard library only, with no
external dependencies (per-app volume uses pycaw if it is available).

Version: 0.1.0

## Features

1. **Screen-share safe mode** — Hides desktop icons, saves the state
   from before it started to a state file, and reliably restores it
   when turned off. It does not change notification settings
   automatically; it guides you through the steps instead.
2. **Copy-paste accident guard** — Watches the clipboard and warns
   when it detects strings that look like tokens, passwords, email
   addresses, or IP addresses. Values are shown masked and are never
   written to logs.
3. **PC culprit finder** — Finds the process using a port
   (netstat / tasklist), sleep blockers (powercfg /requests), file
   lock checks, and guidance for USB removal blockers.
4. **Always-on-top window pin** — Enumerates windows and toggles
   always-on-top and transparency.
5. **Per-app volume** — Adjusts volume per app when pycaw is
   available. Without it, it falls back to overall volume up/down and
   mute, plus guidance to the volume mixer.
6. **Autostart inventory** — Lists Run keys and the Startup folder.
   Disabling entries is backed up and can be restored.
7. **Default-app profiles** — Opens files/URLs with a chosen app per
   profile. Windows default apps cannot be force-changed
   programmatically, so it also provides a shortcut to the settings
   screen.
8. **Caps Lock / IME status overlay** — Shows the state in large type.
9. **Presentation cursor highlight overlay** — A circle and click
   ripples, click-through.
10. **Keystroke display overlay** — Automatically hides when it
    detects an input field that looks like a password field. Masking
    can be toggled.

## Usage

```powershell
py -3.12 -m kigaketto_mihari
```

Features are split into tabs. Windows-only features show guidance in
Japanese and stop safely when run on other platforms.

To build an exe, run the bundled script in an environment with
PyInstaller installed:

```powershell
py -3.12 -m pip install pyinstaller
py -3.12 build_exe.py
```

## Limitations

- Operation on a real Windows machine is not yet verified. Please
  check registry operations, window operations, keyboard hooks, and
  IME state retrieval on actual hardware.
- Default apps cannot be force-changed due to OS specifications
  (replaced by the profile approach plus a shortcut to the settings
  screen).
- Per-app volume cannot be done with the standard library alone, so
  without pycaw it falls back to overall volume control.
- Password-field detection is best-effort (Edit class + ES_PASSWORD
  style check). It may not detect fields in browsers and similar, so
  use the mask toggle as well when using the keystroke display.
- IME state retrieval may report "unknown" depending on the
  environment.
- Disabling autostart entries may fail for items that need
  administrator rights, such as those under HKLM.

## Safety design

- The copy-paste accident guard never keeps the original values of
  detections; it only handles masked display. Change detection uses
  hash comparison only and stores no values.
- Safe mode saves the original values to a state file before changing
  anything and restores them when turned off (if there was no value,
  it deletes it to return to the original state).
- Disabling autostart entries first saves them to a backup JSON, then
  deletes/moves them. System entries are excluded from disabling.
- Settings that are easy to forget to revert, such as stopping
  notifications, are not changed automatically; only guidance is
  provided.
- No external communication is performed.

## Development

Logic tests (OS-independent):

```powershell
py -3.12 -m unittest discover -s tests -v
```

Layout:

- `kigaketto_mihari/logic/` — Testable pure logic (parsers, detection,
  state management, etc.)
- `kigaketto_mihari/windows_ops.py` — Windows-only processing via
  ctypes / winreg
- `kigaketto_mihari/gui.py` — tkinter GUI launcher and overlays
- `tests/` — unittest

## License

MIT License (see LICENSE)
