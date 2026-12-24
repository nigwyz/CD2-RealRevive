# Creative Destruction — offline working notes (2026-12-24)

## Layout
- `Creative DestructionS18/` — untouched master client (CDRevive "S18 local preview", client build 3.0.36.290869, script.npk 17,535,612 bytes, SHA-256 `1d9a47ed…35caa45`) + `Creative DestructionS18.zip` (4.5 GB).
- `work/reborn-src/creative-destruction-reborn-1.2/` — clean source of Reborn v1.2 (github.com/crasyimperior/creative-destruction-reborn, tag v1.2). Reference copy.
- `work/game/` — working copy: client + Reborn files (`reborn/`, bats, docs). This is what runs.

## Tools installed
- Python 3.12 (`C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe`) via winget, user scope.
- Git was not installed; the repo was fetched as the v1.2 zip via codeload (no git needed).

## How the client is patched (and what was changed)
1. The client loads `Documents\script\pre_init.nxs` (CDRevive stub) -> `Documents\cdrevive\boot.py` -> `Documents\cdrevive\autorun\NN_*.py` (plain Python 2.7 source, compiled at runtime; `_CD_ALLOWED` whitelist in boot.py).
2. Reborn's installer copied `Documents\script\switches.nxs` (its offline client mod, built for 3.0.210.0). Problems found:
   - `import social` fails in this CDRevive client (CDRevive patches `unisdk.sdkcontroller` instead), so Reborn's hooks never started.
   - Replacing this client's `switches` module with the older build's file broke rendering (hot-pink trees/terrain).
3. Fix:
   - Moved `Documents\script\switches.nxs` -> `reborn\backup\switches.nxs.reborn` (client now uses its own `switches` from script.npk; pink textures gone).
   - Reborn's `switches.py` source copied to `Documents\cdrevive\autorun\99_offline.py` and allowed in `boot.py` `_CD_ALLOWED`.
   - In `99_offline.py` `_install_offline_hooks` was rewritten: `social` import is optional, and `_poll_debug_traces()` is started by a `sys.meta_path` hook on `game_world.GWLobby` (plus `game3d.delay_exec` + `g.callback` fallbacks). Everything installs ~10 s after launch (console, no-start-tips, TCP force, bot button, noclip, destruct hits, no-telemetry).
   - CDRevive's patch still performs the actual SDK login (as account `s18`), which Reborn's server accepts (`C_LOGIN_AUTH` -> `S_LOGIN_AUTH`). Server discovery is local (127.0.0.1) and did not need port 18080.

## Server changes in `work/game/reborn/server/offline_server.py`
- `DEFAULT_SAVE` now includes `"bot_count": 30`; `save/player.json` updated to `bot_count: 30` too (the `bots N` console command changes it for the next match).
- `battle_start_prepare()` now starts `auto_start_when_bots_ready(conn)`: waits until all bots joined the pre-lobby (+6 s) or 30 s timeout, then runs `cmd_start("")`. Typing `start` in the `~` console still starts earlier. (Note: the running server was started before the next change below; restart to pick it up.)
- Bag pre-seed: at prepare, `COMMON_MATERIAL` (7020) is added to the inventory at amount 0 and sent via `S_FIGHT_ADD_BAG_ITEM`. Newer client's guide prompt otherwise throws `TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'` in `structure_manager.get_res_num` every tick until the first material pickup (101 tracebacks in the first match). Live since 04:16 server start (not yet re-tested in a match).
- `C_LOGIN_RELOGIN` handler added (`enter_game(conn, relogin=1)`): when the connection drops and the client auto-reconnects, it logs back into the lobby instead of hanging on "Trying to connect...". Verified 04:16:32.
- Server is now started detached with `pythonw.exe` (`Start-Process ... -WindowStyle Hidden`) so it does not die with a tool timeout:
  `C:\Users\HP\AppData\Local\Programs\Python\Python312\pythonw.exe reborn\server\offline_server.py` from `work\game`.
  There is no visible server window any more; logs are the only output (`reborn\server\logs\`).

## How to run
```
cd C:\Users\HP\Desktop\cd-revive\work\game
C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe reborn\server\offline_server.py
# then launch client.exe in the same folder
```
(Or use `Lancer hors ligne - Play Offline.bat` — it calls `python`, which works after opening a new shell following the Python install.)
In game: Play -> Solo -> start. Countdown starts automatically once bots have joined (~6 s after all are in the pre-lobby). Console key `~` (or `²`): `bots N`, `start`, `botview`, `noclip`.

## Verified working in a live match (04:01–04:05)
- Login -> lobby -> Play -> pre-lobby island with 60 bots; auto-start countdown -> presentation show -> bus -> jump/parachute -> landing -> loot generation (`@layers` cells, chests + items) -> HUD/ammo -> bots landing, looting, shooting each other (9 kills in the first minute, no server errors).
- Height queries (`@ground`), loot (`@layers`), destruct hits (`@dthit`), console commands and bot button all answered by the autorun-loaded mod.
- 60 bots in the first test match (60 was set before our `bots 30`); `bot_count` is 30 for the next match (until changed by user console: user had set 0/40/50/60 earlier).

## Protocol fix (2026-12-24 ~04:23) — real client protocol 3.0.271.0
- The client's own protocol tables are live in the running game (`proto.*_pto` modules in `sys.modules`); via the CDRevive dev console (127.0.0.1:47777) we dumped all 1,631 S_/C_ definitions to `reborn/server/data/protocol_client.json` (same schema as Reborn's `protocol.json`).
- Compared to Reborn's 3.0.210 table (1,532 msgs): all message IDs identical, 99 new messages, **65 bodies changed**.
  - `S_FIGHT_ADD_BAG_ITEM`: a new `custom_id` (INT32) sits at field 3; `amount` moved from 3 -> 4, `gain_amount` 4 -> 5, `left_cd` 5 -> 6, `max_cd` 6 -> 7. With the old table every bag item arrived with `amount=None/0` → BagComponent.get_item_amount_by_id returned None/0 → `structure_manager.get_res_num` threw `TypeError: int + NoneType` every time the combat HUD rebuilt materials/weapon mode → **weapon switching crashed (axe gone after the jump, picked guns unusable, pickup retries)**.
  - `S_FIGHT_AOI_ADD_SCENE_ITEM`, `S_FIGHT_AOI_UPDATE_TREASURE`, `S_FIGHT_PLAYER_INIT`, `C_FIGHT_FIRE_HIT` etc. also have extra trailing fields (harmless for encoding, missing optional fields default).
- `protocol.json` is now the dumped client table (old one kept as `protocol_v3210.json`); data dir also has `protocol_client.json`.
- `C_FIGHT_END_PARACHUTE` is NOT always sent on landing by this client (match 2 never sent it → the pickaxe from `finish_parachute` was never re-equipped). Added `C_FIGHT_SYNC_TOUCH_GROUND` handler: first ground touch after the jump calls `finish_parachute()` (re-equip hoe + using_weapon_slot=100). First END_PARACHUTE still works (guard `conn.parachute_ended`).

## BT Revival reverse engineering (2026-12-24 ~05:15)
Nine parallel agents read the decompiled BT Revival server (`work\btrevival-src\serveur`, pycdc 0.8.4 from `C:\BT Revival\serveur`) and wrote reports `work\btrevival-analysis\01`–`09` + `00-SYNTHESIS.md` (architecture map, protocol cross-ref, reusable findings for our CD server: storm/endgame/victory, bots, combat validation, session/frame-loop design). Live online flow also observed from `C:\BT Revival\serveur\logs\dernier.log` (queue -> EU 141.95.72.19:47401 -> result applied back in lobby). Tools: `work\tools\node` (Node 22 + REA 7.2.0 CLI), `work\tools\pycdc`.

## Known issues / next steps
- Auto-pick retries: after a successful `C_FIGHT_PICK_SCENE_ITEM` (succ 1) the client keeps re-sending the same pick every ~200 ms until the player moves away; server replies succ 0. Items still get picked up. Likely this build ignores top-level `S_FIGHT_AOI_DEL_SCENE_ITEM` (needs protocol check against its script.npk).
- No storm, no real match end/victory, bots don't target the player, player takes no damage yet — that is Reborn v1.2's own roadmap, not implemented here.
- `client_script.log` shows CDRevive patch tracebacks unrelated to us (e.g. `uiview\combat_buildings`/room create args mismatch, `structure_manager.get_res_num` when material bag is empty).
- CDRevive's `20_cdrevive_anticheat.py` reports to the server (`C_GAME_UPLOAD_ANTI_CHEAT_INFO`, check types 9004/9006); our server ignores them.
- Reborn and CDRevive files are unlicensed; this setup is for private/offline use only.
