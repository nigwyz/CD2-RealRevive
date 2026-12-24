# SETUP — running the offline build

This is exactly how the working setup was reproduced on 2026-12-24 (Windows 11, Python 3.12).

## Requirements

- Windows 10/11 PC
- Your own copy of the **Creative Destruction PC client patched by CDRevive** — the "S18 local preview" package:
  - `client.exe` 3.0.36.290869 (reports `3.0.271.0` on login)
  - `script.npk` 17,535,612 bytes, SHA-256 `1d9a47ed176f638ee64637373f9372a15aa22f50282c4f497388f4e2d35caa45`
  - `Documents\cdrevive\boot.py` + `Documents\cdrevive\autorun\*.py` (CDRevive client patch)
- Python 3.8+ (tested with 3.12) with `pycryptodome` (the Reborn installer installs it with pip if missing)
- A **copy** of the game folder — never work on your only copy. Back up the original folder/zip first.

> This build does **not** work on the stock/original 3.0.210.0 client: `reborn/server/data/protocol.json` is the
> protocol table dumped from the client above (1,631 messages, from its `proto.*_pto` modules).

## 1. Working copy

Copy the whole game folder (e.g. `Creative Destruction11`) to a work location, e.g. `work\game`. Keep the original
untouched.

## 2. Copy the server files next to `client.exe`

Copy into the working copy root (next to `client.exe`):

```
reborn\
Installer - Install.bat
Lancer hors ligne - Play Offline.bat
Desinstaller - Uninstall.bat
```

(`docs\` and `client_patch\` can stay wherever you cloned this repo.)

## 3. Run the installer

Double-click `Installer - Install.bat` (or, from the game folder: `python reborn\tools\install.py`).

It patches `patch_config.json` (disables the update check / error 902) and copies `Documents\script\switches.nxs`,
`Documents\nonpatch_user_data.dat`, `Documents\annoucement.txt`. Originals are backed up in `reborn\backup\`.

## 4. Remove `Documents\script\switches.nxs`

Move `Documents\script\switches.nxs` to `reborn\backup\switches.nxs.reborn`.

Why: the old Reborn client mod (built for 3.0.210.0) shadows the client's own `switches` module on this newer
client (broken/hot-pink rendering) and its `import social` SDK hook fails. On this client the client patch
(CDRevive) does the login instead; the Reborn offline hooks are loaded from `client_patch/99_offline.py`.

## 5. Install our client patch (autorun)

1. Copy `client_patch\99_offline.py` to `<game>\Documents\cdrevive\autorun\99_offline.py`.
2. Edit `<game>\Documents\cdrevive\boot.py` and add `'99_offline.py'` to the `_CD_ALLOWED` tuple:

```python
_CD_ALLOWED = ('00_console.py', '05_cdrevive_options.py', '06_cdrevive_res.py', '10_cdrevive_client.py',
               '20_cdrevive_anticheat.py', '99_offline.py')
```

That is the only change to the CDRevive client patch sources. No game file (`script.npk`, `client.exe`) is modified.

## 6. Start the server and the game

From `<game>`:

```
python reborn\server\offline_server.py
```

(or `pythonw reborn\server\offline_server.py` to run it without a console window). Then launch `client.exe` — in
the game: **Play → Solo**. You land on the pre-lobby island with bots; the match starts automatically once the
bots have joined (6 s later, or type `start` in the `~` console earlier).

`Lancer hors ligne - Play Offline.bat` also works (it starts the server in a minimized console and launches the
client); do not click inside the server console.

Console (`~` or `²` key): `bots N` (0–99, default 30, takes effect next match), `start`, `botview`, `noclip`.

## 7. Check

- `reborn\server\logs\server.log` — message log; `unhandled.log` — client messages without a handler
- `Documents\offline_mod.log` — Reborn client hooks log (should show `start hook installed`, `debug traces
  installed`, `console installed`, `destruct hits installed`, `bot button installed`, ...)
- `Documents\cdrevive\cdrevive.log` / `client_script.log` — CDRevive patch logs

## Known issues (this snapshot)

- After a successful pickup the client keeps re-asking for the same item until you walk away (server answers
  `succ: 0`; the item is already in your bag).
- No storm circle and no end-of-match / victory screen yet (Reborn v1.2 scope).
- Bots fight each other only; they neither attack the player nor take damage from the player yet.
- CDRevive's own patch logs unrelated tracebacks from time to time (`helper.imagecache`, `structure_manager`…).

## Removing

`Desinstaller - Uninstall.bat` restores the files Reborn's installer backed up. Remove `99_offline.py` from
`Documents\cdrevive\autorun\` and the `_CD_ALLOWED` entry to fully revert the client patch.
