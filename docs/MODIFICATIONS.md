# Modifications vs Creative Destruction Reborn v1.2

Upstream: [crasyimperior/creative-destruction-reborn](https://github.com/crasyimperior/creative-destruction-reborn),
tag `v1.2` (`526e2f3`, 25 Oct 2026). Everything not listed here is unchanged upstream v1.2. Unified diffs are in
`docs/patches/`.

## 1. `reborn/server/offline_server.py` (+48 / −3 lines)

Patch: [`docs/patches/offline_server.patch`](patches/offline_server.patch)

| Change | Why |
|---|---|
| `DEFAULT_SAVE` gets `"bot_count": 30` | 30 bots by default in the pre-lobby (was 0 unless set with `bots N`) |
| `enter_game(conn, relogin=0)` + new `@handler("C_LOGIN_RELOGIN")` → `enter_game(conn, relogin=1)` | This client's reconnect sends `C_LOGIN_RELOGIN` (uid, login_key, client_version `3.0.271.0`); without it the client hung on "Trying to connect…" after a server restart. Now it lands back in the lobby |
| Pre-seed bag item `COMMON_MATERIAL` (7020) at amount 0 (`S_FIGHT_ADD_BAG_ITEM`) in `battle_start_prepare()` | This client's guide prompt sums the material count every tick and crashed (`int + NoneType` in `structure_manager.get_res_num`) until the material existed in the bag |
| `auto_start_when_bots_ready(conn)` thread started in `battle_start_prepare()` | Starts the countdown automatically 6 s after all bots joined the pre-lobby (or 30 s timeout). `start` in the `~` console still works earlier |
| `finish_parachute(conn)` + `@handler("C_FIGHT_SYNC_TOUCH_GROUND")` + `C_FIGHT_END_PARACHUTE` calls it | This client does not always send `C_FIGHT_END_PARACHUTE` on landing; first ground contact after the jump now ends the parachute (re-equips the pickaxe, sets `using_weapon_slot=100`, stores `ground_guess_y`) — fixes "can't use the axe/guns after landing" |

## 2. `reborn/server/data/protocol.json` — replaced with the client's real protocol table

- `protocol.json` (322,494 bytes) is now `protocol_client.json`: **1,631 message definitions** dumped live from the
  running client's own `proto.*_pto` modules (32 `*_pto` modules loaded in `sys.modules`) via the CDRevive dev
  console. Same `{name: {CMD, SUBCMD, BODY}}` schema Reborn expects.
- Reborn's original 3.0.210.0 table (1,532 messages, 278,775 bytes) is kept as `protocol_v3210.json`.
- Why: Reborn's table is from an older client. On 3.0.271.0, 65 message bodies changed (e.g.
  `S_FIGHT_ADD_BAG_ITEM` gained `custom_id` at field 3 → `amount` moved from 3 to 4; with the old table every bag
  item arrived with `amount=None/0`, which crashed the client's combat HUD on weapon switch). IDs are identical.
- `protocol_client.json` is a byte-identical copy of `protocol.json` kept for provenance.

## 3. `client_patch/99_offline.py` — Reborn's `client_mod/src/switches.py` adapted for the CDRevive autorun loader

Patch: [`docs/patches/99_offline_vs_reborn_switches.patch`](patches/99_offline_vs_reborn_switches.patch)

The CDRevive-patched client loads plain-Python mods from `Documents\cdrevive\autorun\` (whitelist `_CD_ALLOWED`
in `boot.py`) after `pre_init`. `99_offline.py` is Reborn's `switches.py` (48 KB, unchanged above the last
function) with only `_install_offline_hooks()` rewritten:

- `import social` is optional (this client has no `social` module; CDRevive patches `unisdk.sdkcontroller` for
  login), so the offline hooks no longer abort.
- `_poll_debug_traces()` is scheduled on our own: a `sys.meta_path` post-import hook fires when
  `game_world.GWLobby` is imported, with `game3d.delay_exec(1500, ...)` and `g.callback` fallbacks. It installs
  the console, bot button, noclip, destruct-hit reporting (`@dthit`), ground/layers query answers (`@ground`,
  `@layers`), telemetry off, TCP force — everything Reborn's offline mod normally installs after SDK login.
- Verified in `Documents\offline_mod.log`: `start hook installed`, `offline hooks scheduled (game3d)`, `debug
  traces installed`, `console installed`, … and the live game answering `@ground` / `@layers` / `@dthit`.

Client-side `boot.py` change (not shipped, documented in `SETUP.md` §5): add `'99_offline.py'` to `_CD_ALLOWED`.

## 4. Not included from upstream

- `DXVK - Vulkan On-Off.bat` and `reborn/dxvk/d3d9.dll` (optional Vulkan wrapper; not used in this setup).
- Upstream `README.md` is kept as `docs/REBORN-UPSTREAM-README.md`; root `README.md` is this project's.
- Upstream `docs/banner.jpg`.

## 5. Phase 1 — offline full match: storm, zone damage, results, combat

Added after the first commit.

| Change | Why |
|---|---|
| **New `reborn/server/storm.py`** — storm state machine fed by `reborn/server/data/cd_tables/ca_info_drama.json` (8 phases, radius 34000→12288→6144→4096→2048→1024→512→0, waits/shrinks, hurt 0/1/2/3/5), random next centre inside `(r−nr)×ratio`, 1 Hz clock. Env knobs: `CDR_CIRCLE_SPEED` (default 1.0; 10 = 153 s), `CDR_ZONE_DAMAGE` (default 1.0), `CDR_STORM_OFF=1` | CD's own storm table, dumped from the live client (`ca.info_drama.gData`) |
| Storm wired in `run_match_timeline`: starts when the bus takes off (stage START), `S_FIGHT_UPDATE_POISON_STATUS` (23,122 — same 13-field layout as the table) sent on every transition; `storm_brain` thread ticks at 10 Hz; `apply_zone_damage` at 1 Hz | Client shows "Safe zone shrinks in mm:ss", shrinking wall and countdown |
| **New `reborn/server/data/cd_tables/`** — `ca_info_drama.json` (storm) and `ca_info_gun.json` (weapon stats: `max_damage`, `headshot_rate`, `shoot_anim_time`, `boom_range`…). The other 39 tables dumped locally (item/game_item/structure_level/buff/close_combat/…) are reference only and not shipped | Runtime needs these two; verified on the live client |
| **Player vitals + death**: `conn.hp / shield / live_state / kills / damage_dealt / match_over`; `send_vitals()` pushes `S_FIGHT_PLAYER_UPDATE.avatar_basic {hp, shield, live_state}`; zone damage ignores shield, only after landing; 0 HP → `player_die()` → `S_FIGHT_OVER {is_win:0, total, rank=alive_bots+1, killer, dead_reason:1, …}`; client switches to spectating | Verified: HP drops in the HUD, death opens the spectating view (Leave button) |
| **Victory**: `check_victory()` (no bots alive after start) → `finish_match(win=1)` sends `S_FIGHT_OVER {is_win:1, rank:1, reward…}` + `S_FIGHT_END {winner, timeout, team_mode}` → full CD result screen (stats, map legend, rewards, player card) | Verified with `bots 0` at bus take-off |
| **`C_FIGHT_QUIT` handler** + `client_loop` closes the socket when `conn.leaving`; ends the active battle whether the message comes on the battle or the gate connection | Verified: Leave → `C_FIGHT_QUIT` → battle closes → `C_GAME_WATCH_QUIT` + `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` → lobby |
| **Combat — player → bots**: `C_FIGHT_FIRE_HIT` / `C_FIGHT_FIRE_HIT_EX` → hit bot = `max_damage × headshot_rate` (head, `hit_part == 1`), ×0.8 limbs (3–6), ×1.0 body from `ca_info_gun`; pickaxe `C_FIGHT_CLOSE_COMBAT_HIT` on a bot = 35; bot HP pushed via `S_FIGHT_PLAYER_UPDATE`; at 0 → dead, `S_FIGHT_KILL_NOTICE`, kill counter, `check_victory` | Weapons do table damage, kills count toward the result screen |
| **Combat — bots → player**: bots pick the human once landed/alive (`find_enemy` returns `"player"`), shoot on their cadence/accuracy roll; `damage_player()` = shield first then HP → `S_FIGHT_PLAYER_UPDATE`; 0 HP → death result with killer name | Bots fight the player, not only each other |

Known gaps at this point: healing/shield consumable use (`C_FIGHT_USE_ITEM` / `C_FIGHT_CANCEL_MEDICINE`), auto-pick retry quirk, bots walk through walls (they only follow ground height; no collision-aware pathing), no bot loot drops on death.

## Known issues / next

See `docs/SETUP.md` §Known issues and `docs/NOTES.md`.
