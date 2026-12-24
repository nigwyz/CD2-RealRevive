# CD2-RealRevive

Fan-made revival of **Creative Destruction (PC)**, built on the **Creative Destruction Reborn v1.2** local server
and a client patch loader. Offline first, then real multiplayer.

> Not affiliated with or endorsed by NetEase. No game files are included or distributed here — you need your own
> copy of the game client. Nothing is sold.

## Status (Dec 2026)

Working offline with the CDRevive-patched Season-18 PC client (client build `3.0.36.290869`, proto `3.0.271.0`):

- login without NetEase → lobby → **Play** → pre-lobby island with bots (default 30, up to 99)
- automatic match start (6 s after the bots joined) → countdown → players presentation → bus → jump → parachute → landing (pickaxe re-equipped)
- loot & chests generated around the player, destructible scenery, building
- **storm circle**: CD's own `ca_info_drama` (8 phases, 25.5 min, 0–5 HP/s), HUD timer, shrinking wall, 1 Hz zone damage after landing
- **combat**: bots land, loot, shoot each other and **you**; you can shoot/pickaxe bots (damage from `ca_info_gun`, headshot/limb multipliers), kills and kill feed
- **results**: death → `S_FIGHT_OVER` → spectating → **Leave** → lobby; last one standing → `S_FIGHT_OVER` + `S_FIGHT_END` → victory result screen
- server restart / reconnect returns the client to the lobby (`C_LOGIN_RELOGIN`)

Not there yet: healing/shield consumables, bot wall collision, loot drops on bot death, pickup retry quirk, then Phase 2 (two-PC multiplayer).

## What is in this repo

| Path | What |
|---|---|
| `reborn/server/` | Python 3 local server (login 4000, gate 4001, battle 4002, HTTP 8000 on 127.0.0.1) — modified Reborn v1.2 + the client's real protocol table |
| `reborn/client_mod/` | Reborn's original client mod (`switches.nxs`, source in `src/switches.py`) — kept for reference; on the newer client the offline hooks are loaded through `client_patch/99_offline.py` instead |
| `reborn/tools/install.py` | Reborn installer/uninstaller |
| `client_patch/99_offline.py` | Reborn's offline hooks adapted to load through the CDRevive client patch (`Documents\cdrevive\autorun\99_offline.py`) |
| `docs/SETUP.md` | Step-by-step install & play |
| `docs/MODIFICATIONS.md` | Everything changed vs Reborn v1.2, with diffs in `docs/patches/` |
| `docs/NOTES.md` | Raw engineering notes (logs, findings, issues) |
| `docs/CREDITS.md` | Credits and references |

## Quick start

See **[docs/SETUP.md](docs/SETUP.md)**. Short version: copy the repo files into a working copy of your game
folder (next to `client.exe`), run `Installer - Install.bat`, remove `Documents\script\switches.nxs`, install
`client_patch/99_offline.py` + one line in `Documents\cdrevive\boot.py`, start
`python reborn\server\offline_server.py`, launch the game → Play → Solo.

## Credits

Based on [Creative Destruction Reborn](https://github.com/crasyimperior/creative-destruction-reborn) v1.2 by
crasyimperior (included here for the game community with the author's permission; upstream has no license file).
The client-side loader comes from the CDRevive community client (Cubex Interactive). See `docs/CREDITS.md`.
