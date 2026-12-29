# Llama.cpp Local Model Controller

A local Windows app for changing the settings of a llama.cpp server that runs Qwen4. On the desktop it's called **Qwen4 Settings**.

- Edits `%USERPROFILE%\qwen4\models.ini`, and only the settings it shows. Comments stay.
- Every save is backed up to `qwen4\backups` first. If the model won't load with the new settings, the old ones come back.
- Saving restarts Qwen4. It asks first if Qwen4 is answering something.
- Runs on `127.0.0.1:18437`, only while its window is open. It closes itself about 4 minutes after.
- No installs. Needs only Python 3.

`parallel` is left out on purpose: 2 crashes the graphics card (llama.cpp issue 33673).

## Set up
Run `powershell -ExecutionPolicy Bypass -File create-shortcut.ps1` once, then open `Qwen4 Settings` from the desktop.

It expects a `qwen4` folder with `models.ini` (see `models.example.ini`), `stop-qwen4.ps1`, and a scheduled task named `Qwen4 for Hermes` that starts the server on port 18435.

## Develop
| File | What it does |
|---|---|
| `app.py` | Local web server, `models.ini` edits, backups, restarts. `FIELDS` lists every setting: add one there and the page shows it |
| `index.html` | The page |
| `test_app.py` | Checks, on a copy of `models.example.ini`. They never touch Qwen4 |

- Run the checks: `python test_app.py`
- Try it without touching the real settings file: set `QWEN4_DIR` to a copy of the folder and `TUNER_PORT` to another port. Restart and speed test buttons still reach the real server.
- After changing `app.py`, close the window and wait for the app to stop, or end `pythonw`, before reopening. `index.html` only needs a page reload.
