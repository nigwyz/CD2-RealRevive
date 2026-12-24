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

## Known issues / next

See `docs/SETUP.md` §Known issues and `docs/NOTES.md`. Next milestone: storm circle (`ca_info_drama` from the
client), player HP/shield/damage + healing, bots attacking the player, `S_FIGHT_OVER` + `S_FIGHT_END` results and
return to lobby — then multiplayer.
