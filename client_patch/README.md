# client_patch — Reborn offline hooks for the CDRevive-patched client

`99_offline.py` is Creative Destruction Reborn's `client_mod/src/switches.py` (v1.2), adapted to load through the
CDRevive client patch's autorun loader instead of being installed as `Documents\script\switches.nxs`.

## Install

1. Copy `99_offline.py` into `<game>\Documents\cdrevive\autorun\99_offline.py`.
2. In `<game>\Documents\cdrevive\boot.py`, add `'99_offline.py'` to `_CD_ALLOWED`:

   ```python
   _CD_ALLOWED = ('00_console.py', '05_cdrevive_options.py', '06_cdrevive_res.py', '10_cdrevive_client.py',
                  '20_cdrevive_anticheat.py', '99_offline.py')
   ```
3. Do **not** keep Reborn's `Documents\script\switches.nxs` installed (the installer copies it — move it away).
   On the CDRevive S18 client it shadows the client's own `switches` module (broken rendering) and its SDK hook
   cannot install.

## What it changes vs Reborn's `switches.py`

Only the tail of the file (`_install_offline_hooks`) is different — see
`../docs/patches/99_offline_vs_reborn_switches.patch`:

- `import social` is optional (the CDRevive client has no `social` module and fakes login through
  `unisdk.sdkcontroller`).
- The offline hooks are started by ourselves once the game is up: a `sys.meta_path` hook fires when
  `game_world.GWLobby` is imported, with `game3d.delay_exec(1500, ...)` and `g.callback(0.5, ...)` fallbacks.
  `_poll_debug_traces()` then installs the Reborn console (`~`), bot button, noclip, destruct-hit reporting,
  ground/layer query answering, telemetry off and TCP forcing.

Everything above that block (protocol helpers, console UI, bot view, noclip, destruct hits, no-telemetry, outfit
loading) is unchanged Reborn code.
