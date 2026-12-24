# Credits

- **Creative Destruction Reborn v1.2** — [crasyimperior/creative-destruction-reborn](https://github.com/crasyimperior/creative-destruction-reborn).
  The local server, bot/loot logic, installer and the original client mod (`switches.py` / `switches.nxs`) are
  upstream work, included here modified for the CDRevive-patched Season-18 client, for the game community, with the
  upstream author's permission. Upstream has no license file; all upstream code remains its author's.
- **Creative Destruction: CDRevive client (Cubex Interactive)** — the patched Season-18 client package that loads
  `Documents\cdrevive\boot.py` + `autorun\*.py`, provides the HTTP discovery/local login shim, the dev console on
  `127.0.0.1:47777` and forces battle TCP. Not included in this repository; only a one-line whitelist edit and our
  own hook file are added on top of a user-supplied copy.
- **REA — Reverse Engineer Anything** by morluto ([github.com/morluto/rea](https://github.com/morluto/rea), MIT) —
  agent RE tooling used while researching the protocol/behaviour of the revived game ecosystem.
- **pycdc** by ejfkdev ([github.com/ejfkdev/pycdc](https://github.com/ejfkdev/pycdc), MIT), a Rust rewrite of
  Decompyle++ by zrax — Python 3.11 bytecode decompilation for analysis notes.
- **BuildTopia / BT Revival** — the sister revival used as a public reference for how a NeoX battle-royale server
  fits together (no BT Revival code or data is included here).
- **NeoXResearch** by ZhangFengze — public notes/tools on the NeoX engine.
- **NetEase / Titan Studio** — original Creative Destruction / BuildTopia game and client.

This project is non-commercial, not affiliated with or endorsed by NetEase, and ships no game assets.
