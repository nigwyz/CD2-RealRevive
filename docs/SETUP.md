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

### Test knobs (environment variables for the server)

| Variable | Default | Effect |
|---|---|---|
| `CDR_CIRCLE_SPEED` | `1.0` | Divides all storm waits/shrinks (25.5 min at 1.0; `10` = 153 s full storm) |
| `CDR_ZONE_DAMAGE` | `1.0` | Multiplies zone damage per second (`max(1, round(hurt × mult))`, shield ignored) |
| `CDR_STORM_OFF` | `0` | `1` = no storm at all |

Example fast test: `$env:CDR_CIRCLE_SPEED='10'; $env:CDR_ZONE_DAMAGE='3'; python reborn\server\offline_server.py`.

## 7. Check

- `reborn/server/data/cd_tables/` — `ca_info_drama.json` (storm phases, used by `storm.py`) and `ca_info_gun.json`
  (weapon damage, used by the combat pipeline). Both dumped from the live client.
- `reborn/server/logs/server.log` — message log; `unhandled.log` — client messages without a handler
- `Documents\offline_mod.log` — Reborn client hooks log (should show `start hook installed`, `debug traces
  installed`, `console installed`, `destruct hits installed`, `bot button installed`, ...)
- `Documents\cdrevive\cdrevive.log` / `client_script.log` — CDRevive patch logs

## Known issues (this snapshot)

- After a successful pickup the client keeps re-asking for the same item until you walk away (server answers
  `succ: 0`; the item is already in your bag).
- Healing / shield consumables are not wired yet (items can be picked up but `C_FIGHT_USE_ITEM` is unhandled).
- Bots follow ground height only — no wall collision, they can walk through houses/scenery.
- Bots do not drop loot on death; no airdrops; no vehicles/traps.
- CDRevive's own patch logs unrelated tracebacks from time to time (`helper.imagecache`, `structure_manager`…).

## What works today

Login → lobby → Play → pre-lobby with bots → auto-start → show → bus → jump → land → loot/chests → destructible
scenery → building → **storm (8 phases, HUD, zone damage)** → **bots shoot each other and you, you can shoot/pickaxe
them** → **death result → spectating → Leave → lobby** or **victory result screen (S_FIGHT_OVER + S_FIGHT_END)**.

## Removing

`Desinstaller - Uninstall.bat` restores the files Reborn's installer backed up. Remove `99_offline.py` from
`Documents\cdrevive\autorun\` and the `_CD_ALLOWED` entry to fully revert the client patch.
