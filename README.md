# One coding model split across a PS5 and a laptop

Running a 27-billion-parameter coding model (Qwen3.8-27B, 3-bit) with an 80,000 to 100,000 token window by splitting its layers across two small graphics chips: a PlayStation 5 running Linux and a laptop's 6 GB Radeon, joined by a direct network cable. Built on llama.cpp and its remote worker.

> Addresses, serial numbers, passwords and keys were replaced with placeholders (for example `192.168.0.10`, `QUEST_SERIAL`, `AA:BB:CC:DD:EE:FF`). Put in your own before running anything.

## Results

| Setup | Writing speed | Notes |
|---|---|---|
| Both graphics chips, small window | 10.8 tokens per second | 122 tokens per second while reading the prompt |
| PS5 processor + laptop graphics chip | 1.4 to 1.6 | The PS5's graphics chip is essential |
| Both chips, 80,000 window, built-in look-ahead on | 18 to 20 on code, about 14 on prose | "fast" profile |
| Both chips, 100,000 window | 10 to 11 | "big" profile |

The limit that matters: the PS5 gives its graphics chip at most 7.2 GiB by default. Raising that needs a kernel option at start (`ttm.pages_limit`).

## What is here

| Folder | Contents |
|---|---|
| `docs/` | `plan.md` (research, numbers, sources), `video-notes.md` (a YouTube video on the subject checked claim by claim), `STATE.md` (progress log). |
| `control/` | `ai` (on, off, status, profiles, automatic start and stop when the laptop appears), a small window for it (`panel.py`), launchers for coding agents against the local model, the server flags. |
| `agent/` | Starting instructions and short guides given to the model so it works well with a small window and without the graphics chips it runs on. |
| `laptop-linux-stick/` | Builds a lean Fedora on a USB stick that starts the worker on the laptop's graphics chip by itself, with scripts to test it in a virtual machine and write it to the stick. |
| `laptop-windows/` | One PowerShell command that lets the PS5 control the laptop over the cable (Windows' own SSH server, one key, cable only), and `psrun` to run PowerShell on it from the PS5. |
| `bench/` | Speed tests, the long-window test, and a small exam used to compare the local model with hosted ones. |
