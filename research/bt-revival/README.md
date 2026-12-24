# BT Revival — reverse-engineering notes (reference only)

Research done on 2026-12-24 while building **CD2-RealRevive**. We looked at
[BT Revival](https://bt-revival.com/) (a French fan revival of BuildTopia, the sister game of Creative Destruction)
to see how a working modern NeoX battle-royale revival fits together: transport, match flow, storm, endgame,
bots, combat validation, launcher and API.

**Nothing from BT Revival is shipped or copied here** — no server code, no decompiled source, no client files,
no game data files. This folder only holds our own notes, summaries and analysis scripts.

- Method: the local Python 3.11 server shipped with the BT Revival install (`serveur\*.pyc`, Python 3.11
  bytecode) was decompiled locally with [pycdc](https://github.com/ejfkdev/pycdc) 0.8.4, cross-checked against
  the bundled Python 3.11 runtime (`dis`) where the decompiler was wrong, and the live online flow was observed
  from the server's own logs during one match.
- Start with [`00-SYNTHESIS.md`](00-SYNTHESIS.md). Detailed area reports: `01` transport/protocol, `02` battle
  lifecycle, `03` storm/endgame, `04` bots & AI, `05` combat/loot/build, `06` lobby & matchmaking, `07` meta &
  client patch, `08` protocol cross-reference (BT vs CD), `09` data tables & config.
- `tools/` — the analysis scripts and their generated tables used for the reports.

Takeaways that fed into CD2-RealRevive:

- BT's protocol table and the Creative Destruction client table share **1,313 message names; 1,286 keep the same
  `(cmd, subcmd)`**, 1,124 bodies are identical — storm, plane, parachute and `S_FIGHT_END` layouts match exactly.
- The storm is a per-phase state machine over `ca_info_drama` (wait → shrink → wait …), broadcast through
  `S_FIGHT_UPDATE_POISON_STATUS` with the same 13 fields CD uses, 1 Hz damage `max(1, round(hurt * mult))`, shield
  ignored, airborne fighters skipped.
- Match end: `S_FIGHT_OVER` (+ `S_FIGHT_END` when winning), then spectating (`C_FIGHT_FOLLOW_PLAYER`) and
  `C_FIGHT_QUIT` to leave.
- Server shape: one handler registry keyed by `(cmd, subcmd, direction)`; per-connection session; a battle object
  ticked at 20 Hz by the host connection that flushes queued messages as `S_FIGHT_FRAME` batches; tickets for
  battle login / reconnect; a hybrid design where the local server handles profile/meta and online matches are
  routed through an HTTP API to dedicated game servers.
- Combat: hits are declared by the client and validated by the server (rate limit, distance bounds, structure
  line of sight); damage = `max_damage × {head, body, limbs}`; shield first; kill rewards.

BT Revival's code and data belong to its authors; use these notes as a reference for our own implementation
only, never as copy-paste material.
