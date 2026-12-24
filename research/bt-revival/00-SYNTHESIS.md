# BT Revival — reverse-engineering synthesis (2026-12-24)

Target: **BT Revival** (BuildTopia revival, PC). Install `C:\BT Revival\`, launcher `BT Revival (1).exe` v0.1.17,
client `jeu\client.exe` 1.1.36.276384, local Python 3.11 server `serveur\*.pyc`, launcher state `lanceur\etat.json`
(build 128, patch 1.1). Decompiled server: `work\btrevival-src\serveur\` (pycdc 0.8.4, 91 pyc → 93 py).
This file merges the nine area reports `01`–`09` in this folder. Cite those for line-level detail.

## TL;DR

- BT Revival is a **hybrid**: a local Python server (loopback only) handles auth, profile, shop/meta, cloud bridges
  and offline battles; real online matches are matchmade **through HTTPS to `api.bt-revival.com`**, which returns an
  EU/SG game server (EU: `141.95.72.19:47401`) + ticket. The client then connects directly there over the same
  plaintext NeoX protocol.
- Transport: `u16 total_len | u16 cmd | u8 subcmd | tagged fields`, **no encryption** (`need_encrypt=0`).
  `protos.json` (1,536 rows, 32 modules, `PROTO_VER 276659`) drives one global handler registry shared by all ports.
- A match is a `Bataille` object ticked at **20 Hz** by the host connection, flushing `S_FIGHT_FRAME` batches. Full
  BR: 30 s pre-lobby (99 bots + human) → 48.3 s plane → client-driven jump/parachute → 8-phase storm (25.5 min,
  34000→0 radius, 0–5 hp/s) → `S_FIGHT_OVER` + `S_FIGHT_END`.
- Combat is **client-declared hit, server-validated**. Bots are a full 20 Hz utility-AI simulation on top of the
  same `Bataille` state (A* on `navigation.bin`, aim error, per-viewer culling ≤24 within 300 u).
- **BT's protocol ≈ CD's protocol**: 1,313 shared message names with our CD 3.0.271.0 client, 1,286 same
  `(cmd,subcmd)`, 1,124 identical bodies, 60 shared messages change NEX wire class. Storm/plane/parachute/
  `S_FIGHT_END` layouts match exactly. This is the closest working blueprint we have for the CD server.

## 1. System map

| Piece | What it is | Notes (report) |
|---|---|---|
| Launcher | Tauri/Rust 0.1.17, `BT Revival (1).exe` | Ed25519-signed manifest on Cloudflare R2, ~4.02 GB / 357 files, builds `C:\BT Revival`; auth `https://api.bt-revival.com`; passes `BT_API`/`BT_JETON` to the Python server (`07`) |
| Client | NeoX PC BuildTopia, `jeu\client.exe` | repacked encrypted `script.npk` embeds `btpatch` (in-process Python patch, ~150 module patches + import hook, NetEase domains blocked); pointed at localhost via patched `nonpatch_user_data.dat` (`http_url_prefix=http://127.0.0.1:47080/`) (`07`) |
| Local server | Python 3.11, `python.exe -u main.py` → `serveur_local.pyc`; controller sidecar `manette.pyc` | HTTP 47080, login 47100, gate 47101, battle TCP 47201 (KCP 47200 advertised unused); loopback only (`01`) |
| Online API | `https://api.bt-revival.com` | matchmaking/queue, cloud saves (`nuage.py`), friends, clans, daily shop, missions/BP, Showdown; tokens from launcher (`06`,`07`) |
| Game servers | EU `141.95.72.19:47401`, SG (via API) | client ↔ game server direct; `saves\parties_en_ligne.json` holds the active online match key (`{cle, serveur, type, mode, debut, uid}`) (`06`,`07`) |

Live evidence (this session, online 04:52–04:55): queued EU mode 1 for 75 s → "partie trouvee … connexion a
141.95.72.19:47401" → died → back in lobby: local server applied result ("place 99/100, 1 eliminations, 1110
points, +70 or, +80 XP", +12 Christmas gifts, missions/objectives updated, `parties_en_ligne.json` cleared).

## 2. Transport, protocol, dispatch (`01`)

- Framing: `u16 LE total_len (incl. itself) | u16 cmd | u8 subcmd | body`. Tags `(wire<<5)|idx` (1 byte, idx≤15) else
  `(wire<<13)|idx|4096` big-endian 2 bytes. Wires: 8/16/32-bit fixed LE, varint (prefix-length zigzag), varlen
  (`u16` length: VARSTR/BINBUFF/ARRAY/OPTIONAL), FVEC3. Handler keyed by `(cmd,subcmd,direction)`.
- `core.Session` (lobby/login/gate) and `bataille.session.BattleSession` (battle) each have a reader loop and
  `frame_loop` (20 Hz: `battle.tick(min(0.2,gap))`, flush queued messages as `S_FIGHT_FRAME`).
- Endpoints:
  - HTTP 47080: `loginlist_rel_cn.txt`, `client_zonelist_rel_cn.txt`, `/bt/*` launcher/client endpoints, `/bt/arret`.
  - 47100 login: `C_LOGIN_AUTH` → `S_LOGIN_AUTH` (`zone_list` with gate IP/port).
  - 47101 gate/game: `S_LOGIN_GATE_PREPARE`, `S_LOGIN_JOIN_QUEUE(-1)`, `C_LOGIN_ENTER`/`CREATE` → `S_LOGIN_RES` +
    `S_AVATAR_GAME_PLAYER`, then lobby messages; `C_GAME_START_MATCH2` → `S_GAME_MATCH_SUCCESS` +
    `S_GAME_SWITCH_TO_BATTLE {ip, port, login_key}` (or `S_GAME_CANCEL_MATCH`).
  - 47201 battle: `C_FIGHT_REQ_LOGIN`/`C_FIGHT_REQ_RELOGIN` looked up in `PENDING[login_key]` → `S_FIGHT_JOIN_FIGHT`
    directly (not framed), then state/bag/AOI/oracle messages; subsequent world updates inside `S_FIGHT_FRAME`.
- Reconnect: lobby relogin and battle relogin handled; disconnect freezes a local battle, ticket stays valid.
- Decompiler traps (verified from `.pyc`): `nex._compiler`, `Session.run` inner buffer loop, `frame_loop` tick,
  plus `push_sessions`, `Cercle.tick/damage`, `tick`, dropped `create_structures` (`01`,`02`,`05`).

## 3. Matchmaking: local vs online (`06`)

- No real local queue. `C_GAME_START_MATCH2` with known modes/teams routes over HTTPS to remote game servers:
  1v1 (team_mode 11), Classique (16 / team_modes 1–3), EndGame (14), No-Build (21–23), Showdown (12), Défi (13),
  rooms, friend teams. Server returns remote IP/port/ticket (or `S_GAME_CANCEL_MATCH` when launcher token missing).
- Only **unhandled mode/team combos** (e.g. `game_mode=16, team_modes=[4]`) spawn a local 99-bot `Bataille` at
  127.0.0.1:47201 with a `bataille-…` key. `duel.py` local 1v1 is dead code.
- Local battle ticket flow: `Bataille(battle_id=1016, scene=demo_4096, spawn (13722.47, 782, -9725))`, 30 s
  prepare, 99 bots, human = host connection (its 20 Hz loop ticks the battle).

## 4. Battle lifecycle (`02`)

- Stages: lobby connect → pre-lobby island (30 s, bots wander; `BATTLE_PREPARE_TIME`) → `start_match()` stage 2:
  `S_FIGHT_STATE_INFO`, storm start, `S_FIGHT_AIRLINE_START` (48.3 s, 600 u/s, 29 km) → client-driven jump →
  `S_FIGHT_START_PARACHUTE` / `S_FIGHT_PLAYER_UPDATE` air states → landing → ground game → circle phases → end.
  **No exterior-show stage** (unlike CD).
- Tick: 20 Hz (`frame_loop`), `battle.tick(dt)`; all S_ messages queued per connection, capped, flushed in
  `S_FIGHT_FRAME` batches (`msg_buf` array of fully encoded messages). Non-framed direct sends only during join.
- AOI/streaming: broadcast world entities; construction grid AOI 350 u (17×17 cells, add-only); `Vues` 300 m when
  ≥12 humans; bots per-viewer culling **≤24 within 300 m at 5 Hz** (forced visible if engaging/shooting).
- Player state: fighters (uid, team/camp, pos/rot, hp/shield, inventory, equip, appearance, flags); client inputs
  are messages (op_move, fire_*, use_*, create/destroy structure, etc.) validated server-side (see `05`).

## 5. Storm, airdrops, endgame, victory (`03`)

- `ca_info_drama` (original table) 8 phases, `BATTLE_CIRCLE_SPEED` scales wait/shrink (1.0 = 25.5 min):
  radius 34000 → 12288 → 6144 → 4096 → 2048 → 1024 → 512 → 0 (u), `hurt` 0,1,2,3,3?/5…: per report values
  **0/1/2/3/5 hp/s** at 1 Hz (`max(1, round(hurt * BATTLE_ZONE_DAMAGE))`), ignores shield, skips airborne fighters.
  Wait/shrink sequence per phase from the table; linear radius interpolation while shrinking; next centre chosen
  inside disk `(r-nr)*ratio`, clamped `|x|,|z| ≤ max(2500, 16500-nr)`; broadcast `S_FIGHT_UPDATE_POISON_STATUS`.
- Normal BR bots are protected (`BOTS_PROTEGES`, 1 HP floor, teleported inside after 30 s outside).
- Airdrops at phases 1002/1004/1006: 30 s fall, crate with legendary + special/exotic weapon, shield, medkit,
  60 materials; loot burst in ~15 m radius.
- EndGame (`CercleEndGame`): 6 hardcoded phases 2048→0 (325 s), 3 lives with 5 s respawn until phase 1010,
  random loadouts, 10 players, no bot protection, whole map.
- Victory: `S_FIGHT_OVER` + `S_FIGHT_END` (Dawn Star messages unused in BT; top rank name leaderboard-only).
  Results feed ranking/missions/objectives; online result posted back and applied after return to lobby.

## 6. Bots & AI (`04`)

- 99 bots drawn from `saves/classement.json` (300 deterministic roster players, uid 800001+, seeded 20261016),
  selected by points proximity; classement names/outfits + hoe + 0–60 materials; personality `skill` 0.65–1.0.
- Up to 10 bots visible on the pre-lobby island (`BATTLE_ILE_BOTS`). Plane: solo bots jump at
  `Beta(1.6,2.2)*duration`; landing near the flight line (25% anywhere); hidden bots teleported at landing with
  oracle fallbacks.
- 20 Hz director, utility AI (combat, loot, zone, heal, cover, revive, recall), detail tiers 350/900 m,
  A* over `navigation.bin`, real collision from `formes`, build-fight states, survivor regulator `k`.
- Aim error converges exponentially from 8°+; `BATTLE_BOT_ACCURACY` scales error, `BATTLE_BOT_DAMAGE` scales
  damage; humans receive deferred impacts (0.1–0.35 s).
- AOI: ≤24 bots within 300 m (`BATTLE_BOT_VIEW_MAX`, `BATTLE_BOT_VIEW_DISTANCE`), hidden bots keep simulating.
  Bots never open chests — real ground pickups + simulated abstract_find/recolter.

## 7. Combat, loot, building (`05`)

- Fire: `C_FIGHT_FIRE_HIT(_EX)` client-declared; token bucket rate `0.7 * shoot_anim_time` per shooter+item;
  muzzle ≤40 u from eyes; impact ≤80 u from lag-compensated chest; structure LOS via 50×35×50 u build grid.
  Ammo, magazine, range are **not** enforced; non-gun equips skip rate limit and fall back to 20 base damage.
- Damage `max_damage * {head 2.0, body 1.0, limbs 0.8}`, no falloff; explosions linear falloff
  `max_damage*(1-(1-boom_min_damage)*min(1,dist/boom_range))`; shields absorb first; kill → sangsue +50 HP,
  +150 material 7020, ammo packs.
- Building: cost 5 material (`BATTLE_BUILD_COST`), lvl-1 piece ramps 10%→100% HP over 3 s
  (`BATTLE_BUILD_START_HP`, `BATTLE_BUILD_TIME`); placement checks only cell occupancy + body intersection
  (trusts client support/terrain); `C_FIGHT_DESTROY_STRUCT` has no ownership check.
- Content: 86 guns in `ca_info_gun` (lootable per rarity 4/10/15/14/8, 9 special, 15 exotic; 37 families, rarity
  1–5), 18 trap types, ladders/crafting, chests/ground loot, airdrops, No-Build mode, Christmas gifts,
  EndGame/duel rules. **No vehicles.**

## 8. Meta, launcher, client patch (`06`,`07`)

- Launcher (Tauri/Rust): Ed25519-signed manifest on R2; updates game+server files; auth at
  `https://api.bt-revival.com`; hands `BT_API`/`BT_JETON` env to local Python server; `serveur\lanceur\etat.json`
  tracks build/patch/file hashes.
- Local server talks to API for: matchmaking/queue, cloud save load/sync (`nuage.py`), friends, clans, daily shop,
  missions/BP, Showdown/défis, gifts; logs every action in `serveur\logs\dernier.log`.
- Client patch: `btpatch` in repacked encrypted `script.npk`, runs inside embedded Python 2.7 at startup (log
  `jeu\Documents\bt_python.log`: "patch applique (module …)"), ~150 module patches + import hook, blocks NetEase
  domains, redirects HTTP discovery to localhost, forces battle TCP, plus perf/visual fixes (ground object snapping
  ≤0.8 m, preloaded modified shapes, preheating files, GC thresholds, typing/saccade logs).

## 9. Data & config (`09`)

- `config.py` (source): all tunables (bots 99, prepare 30 s, circle speed 1.0, zone damage ×1, airdrops on,
  build cost 5, starter kit off, rank roster 300, …).
- 33 client tables (`data\tables`, 14.3 MB) + 11 data files (10.5 MB); `gamedata.py` layers `objets_cd.json`
  (679 shop rows, 897 cosmetics, 638 gacha rules), `armes_bt.json` (hunting rifle 1542/1543, frost blade 1005),
  `objets_noel.json`, applies AK47 cadence patch 0.13→0.18 s, merges `boutique_jour.json` → 1,905 shop rows.
- Runtime counts: 88 guns (37 families), 2,476 combat items, 17,118 cosmetics. Server ignores game-mode/scene/
  map/zone/kill-distance tables (modes are routed, not data-driven).
- `ca_info_drama` (storm), `ca_info_structure_level` (3×5 pieces), `ca_info_buff`, `ca_info_temperature_const`
  reproduced in report `09`. Pycdc artefacts in `gamedata.py` corrected against runtime Python 3.11.

## 10. Protocol cross-reference BT ↔ CD (`08`)

- BT `protos.json`: 1,536 rows / 1,534 names (C 740 / S 796). CD client 3.0.271.0: 1,631 names.
  Shared names **1,313** → **1,286 same (cmd,subcmd)**, **1,124 identical bodies**, **189 differ**,
  27 names changed ids, 39 id collisions under a different name.
- **60 shared messages (135 fields) change NEX wire class** → BT-encoded frames break on CD: e.g.
  `S_FIGHT_JOIN_FIGHT.mode` UINT8→VARINT, `S_FIGHT_PLAYER_INIT/UPDATE`, `S_FIGHT_OVER`, bag/equip layouts;
  `S_FIGHT_ADD_EQUIP`/`DEL_EQUIP` do not exist in CD at all. Storm, plane, parachute and `S_FIGHT_END` layouts match.
- BT code uses only **555 names**: 308 registered C_ handlers (240 non-stub), 243 sent S_ names (none missing from
  protos.json); 979 names are never referenced. (Example: `S_FIGHT_ADD_BAG_ITEM` has different field sets in BT and
  CD — use the CD table from the live client for our server, not BT's `protos.json`.)
- 15-step match flow traced with 154 line-checked refs (`08` §4); BT has no exterior-show stage.
- **Gaps in our current CD server** (`work\game\reborn\server\offline_server.py`): combat-damage pipeline, storm,
  results (`S_FIGHT_OVER` / `S_FIGHT_END`), `C_FIGHT_QUIT`, structure edit/destroy handlers; plus our protocol
  switch of 04:23 (live client table) already solved the 3.0.271 layout issue.

## 11. How we use this for Creative Destruction (clean-room)

BT Revival's code/data are the BT team's; use as reference only, do not copy into our project.

1. **Storm for CD offline server**: get CD's own `ca_info_drama` (client table in memory via CD dev console
   127.0.0.1:47777, or unpack script.npk) instead of BT's numbers; implement the same model (wait/shrink phases,
   centre selection, 1 Hz damage, `S_FIGHT_UPDATE_POISON_STATUS`) and test the real CD client's handling.
2. **End-of-match**: add victory/placement + `S_FIGHT_OVER`/`S_FIGHT_END` equivalent for CD (check CD layout),
   death → spectate → results → lobby.
3. **Combat/bot upgrades**: client-declared-hit + validation thresholds (fire-rate bucket, distance/LOS), damage
   parts, shields/heals, sangsue-like rewards, bot director/utility AI on top of CD `Bataille`-style object.
4. **Architecture**: refactor our server around `Session` / `BattleSession` with a 20 Hz frame flush
   (`S_FIGHT_FRAME` batches), `PENDING` tickets for login/reconnect, per-viewer AOI, client-table-driven protocol.
5. **Online path**: if we ever host: Tauri-style launcher + signed manifest, API (auth/queue/cloud saves), game
   servers returning `ip:port` + ticket; hybrid local server like BT's.

## Report map

`01` transport/protocol · `02` battle lifecycle · `03` circle/endgame/victory · `04` bots/AI ·
`05` combat/loot/build · `06` lobby/matchmaking · `07` meta/client patch/launcher · `08` protocol cross-ref ·
`09` data tables/config. Tools and generated tables: `work\btrevival-analysis\tools\`.
