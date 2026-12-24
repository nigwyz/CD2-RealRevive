# 01 — Transport, wire format and dispatch (BT Revival local server)

Scope: `serveur_local.py`, `nex.py`, `core.py`, `reseau.py`, `config.py`, `handlers/login.py`, `handlers/http.py`,
`handlers/match.py`, `handlers/__init__.py`, `gamedata.py`, plus every transport-relevant callee
(`bataille/session.py`, `bataille/partie.py`, `bataille/handlers.py`, `jeu_en_ligne.py`, `handlers/avatar.py`,
`handlers/chat.py`, `handlers/lobby.py` bootstrap, `accounts.py`, `amis.py`, `nuage.py`, `photos.py`, `showdown.py`,
`defis.py`, `salons.py`, `jeu_en_ligne.py`, `langue.py`, `boutique_jour.py`, `serie.py`, `classement.py`) and
`C:\BT Revival\serveur\data\protos.json`.

All `file:line` references are relative to `C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur\` unless stated
otherwise. Behaviour marked **[pyc-verified]** was checked by disassembling the original `.pyc` in
`C:\BT Revival\serveur` because the pycdc 0.8.4 text is wrong there.

Decompilation caveats found (important when reading the source):
- `nex.py:154-159` `_compiler` is mis-decompiled: pycdc wrote `(c := desc, champs)` and `return c[1]`, which returns an
  int on first call. The real `.pyc` does `_COMPILE[id(desc)] = c = (desc, champs)` then `return c[1]`; the codec works.
- `core.py:76-108` `Session.run`: pycdc lost the inner `while True:` over the receive buffer and emitted a bogus
  `continue`. Real bytecode: outer `await reader.read(65536)`, then an inner loop that parses **all** complete frames
  currently in `buf` (`while pending_len == 0 ... extract ... dispatch` back to the top of the inner loop), and breaks
  out to `await writer.drain()` when it needs more bytes. **[pyc-verified]**
- `bataille/session.py:124-149` `frame_loop`: pycdc emitted `pass` and put `battle.tick` outside the `if`. Real
  bytecode: `if battle is not None and battle.session is self: try: battle.tick(min(0.2, gap))`, then unconditionally
  `nbytes, nmsgs = self.flush_frame()` and `self.perf.frame(gap, clock()-now, nbytes, nmsgs)`. **[pyc-verified]**

---

## 1. Process start-up and configuration

- `main.py:1-3`: the launcher runs `main.py`, which does
  `runpy.run_module('serveur_local', run_name='__main__', alter_sys=True)`.
- `serveur_local.py:277-305` `main()`:
  1. `setup_logging()` (`41-63`): `logs/serveur_YYYYmmdd_HHMMSS.log` (INFO), `logs/dernier.log` (DEBUG, truncated each
     run), console (INFO), all through a `QueueHandler` + `QueueListener` thread. Format `%H:%M:%S %(levelname).1s msg`.
     `JOURNAL_DETAIL` (config default `False`, `config.py:37`) AND `BT_JOURNAL_DETAIL != '0'`; with the shipped
     `JOURNAL_DETAIL=False` the DEBUG level is effectively off in all handlers.
  2. `precise_timers()` (`65-94`, Windows only): `winmm.timeBeginPeriod(1)`, `SetProcessInformation`
     `ProcessPowerThrottling`, `ntdll.NtSetTimerResolution(5000, True)` (0.5 ms) so the client's Sleep(1) frame limiter
     is regular.
  3. `watch_gc()` (`96-109`): logs generation-2 GC pauses > 10 ms.
  4. `reseau.installer()` (`reseau.py:20-26`): builds an SSL context, loads Mozilla roots `data/cacert.pem`
     (certifi bundle) and installs a global `urllib.request` opener for all outbound HTTPS (accounts API).
  5. Starts background loops: `souris.demarrer()` (side mouse buttons, no socket), `manette.demarrer()` (spawns
     `manette.py --service`, see §2), `amis.demarrer()`, `nuage.demarrer()`, `clans.demarrer(nuage.en_ligne())`,
     `jeu_en_ligne.demarrer()` (ping loop every 4 s). Adds a `CLOSE_HOOKS` entry: `nuage.session_fermee(sess)`.
  6. Preloads AI navigation/forms tables (`bataille.ia.navigation.precharger()`, `formes.precharger()`).
  7. Starts four `asyncio.start_server` listeners and `gather`s their `serve_forever()`.

- `config.py:2-7` (all loopback):
  | Constant | Value | Role |
  |---|---|---|
  | `HOST` | `127.0.0.1` | bind address for all four servers |
  | `HTTP_PORT` | `47080` | HTTP launcher/client endpoints + login/zone list files |
  | `GAME_PORT` | `47100` | TCP login server (`C_LOGIN_AUTH`) |
  | `GATE_PORT` | `47101` | TCP game gate ("passerelle": queue/enter/lobby) |
  | `BATTLE_PORT` | `47200` | UDP/KCP battle port — **never bound**; comment says the client is forced to TCP |
  | `BATTLE_TCP_PORT` | `47201` | TCP battle server (`BattleSession`, 20 Hz frames) |

  Also `LOCAL_SDK_UID='local_player'`, `LOCAL_SESSION='session_locale'`, `DEFAULT_PLAYER_NAME='Joueur'`,
  `DATA_DIR='saves'`. `UNLOCK_ALL=False`, `START_LEVEL=1`, start currencies 0, `COMMANDES_TRICHE=False`,
  `BATTLE_BUILD_COST=5`, `BATTLE_BOTS=99`, etc. (gameplay; see config.py:16-65).

- Environment variables injected by the launcher (per docstrings in `accounts.py:1-8`, `amis.py:1-5`, `langue.py:1-6`,
  `jeu_en_ligne.py:63-78`): `BT_API` (accounts API base URL, e.g. `https://api.bt-revival.com`), `BT_JETON` (12 h game
  token, `Authorization: Bearer`), `BT_COMPTE_ID`, `BT_PSEUDO`, `BT_LANGUE` (`fr`/`en`), `BT_CARTE`
  (`demo_4096` default / `upgrade_4096`, `carte_jeu.py:27-39`). Test/dev switches: `BT_TRACE`, `BT_TRACE_UNITE`
  (`core.py:16-17`), `BT_CLASSSIQUE_LOCAL=1` (`handlers/match.py:25`), `BT_JEU=0`, `BT_JEU_API`,
  `BT_JEU_API_EU/SG`, `BT_JEU_JETON` (`jeu_en_ligne.py:67-78`), `BT_ESSAI_BOTS` (`bataille/partie.py:305-308`).

---

## 2. Listening endpoints

`serveur_local.py:293-296`:
```python
http  = await asyncio.start_server(http_handle, config.HOST, config.HTTP_PORT)    # 127.0.0.1:47080
login = await asyncio.start_server(login_conn,  config.HOST, config.GAME_PORT)    # 127.0.0.1:47100
gate  = await asyncio.start_server(gate_conn,   config.HOST, config.GATE_PORT)    # 127.0.0.1:47101
bat   = await asyncio.start_server(battle_conn, config.HOST, config.BATTLE_TCP_PORT) # 127.0.0.1:47201
```
`login_conn`/`gate_conn` (`262-270`) set `TCP_NODELAY` (`no_delay`, `111-120`) and call
`handlers.make_session(reader, writer, 'login'|'passerelle')` → `core.Session(None, reader, writer, kind)`
(`handlers/__init__.py:16-17`). `battle_conn` (`272-275`) creates `BattleSession(reader, writer)` (subclass of
`core.Session`, kind `'bataille'`).

Not a game listener: `manette.py` binds UDP `127.0.0.1:47110` inside a child process (`manette.py:44,137`, packets
`BTMC/BTMV/BTMD/BTM1/BTMN/BTMP`, controller state for the client patch). `BATTLE_PORT 47200` is advertised in
`S_GAME_SWITCH_TO_BATTLE.port` but nothing listens there.

Outbound only: HTTPS calls to `amis.API` (`amis._appel`, `nuage._appel`, `photos._envoyer`, `showdown._appel`) and to
the remote game servers `https://ns3209592.ip-141-95-72.eu/jeu` (eu) / `sg` (`jeu_en_ligne.SERVEURS`, `api()`,
`_appel()`, `jeu_en_ligne.py:44,63-70,116-132`), plus the TCP ping probe `_mesurer()` (`140-151`).

### 2.1 HTTP server (`serveur_local.py:122-260`, port 47080)

Hand-rolled HTTP/1.1: `await reader.readuntil(b'\r\n\r\n')` (no timeout), request line split on spaces, path takes
`parts[1]`, query after `?`. Every response has `Connection: close` + `Content-Length` and closes the writer. POST body
is only read for `/bt/photo` (Content-Length limited to 2 MiB, `176-182`). Routes are matched in this order
(`serveur_local.py:132-238`):

| Path | handler | Result |
|---|---|---|
| `/bt/langue?l=fr\|en` | `langue.choisir` (`langue.py:21-29`) | `200 ok` or `400 no`, 2-byte body, no Content-Type |
| `/bt/boutique_jour` | `boutique_jour.http` (`boutique_jour.py:156-162`) | JSON `{jour, fin, maintenant, articles:[{id,prix,categorie}]}` |
| `/bt/pack_taux?id=&g=` | `handlers.lobby.taux_pack(pack_id, genre)` (`lobby.py:2160-2188`) | JSON drop rates `{categories, objets, principal, attendu, garantie}` |
| `/bt/showdown/<action>` | `action=='file'` → `jeu_en_ligne.file_showdown()`; else `await showdown.http(action, requete)` (`showdown.py:64-75`) | JSON; actions `liste`, `detail`, `stats`, `inscription`, `desinscription`, `jouer` proxied to accounts `/v1/showdown...` (`showdown.py:47-62`); `jouer` calls `preparer()` which calls game-server `/showdown/verifier` and stores the prepared showdown (`showdown.py:76-104`) |
| `/bt/photo` (POST) and `/bt/photo/<pid>[/review_status]` | `await photos.http(methode, path, corps)` (`photos.py:87-118`) | POST: uploads raw bytes to accounts `/v1/photos`, returns `{url: http://127.0.0.1:47080/bt/photo/<id>}`; GET: cached proxy of accounts `/v1/photos/<pid>`; 200 image or `{"review_status":0}`, 401 `File Is Refused`, 404, 502/503; 403 `{"erreur":"compte"}` on POST without `BT_API`/`BT_JETON` |
| `/bt/defi`, `/bt/defi/<action>`, `/bt/salon` | `defis.http(action, requete)` (`defis.py:65-90`), `salons.http(requete)` (`salons.py:58-66`) | `defi` → `{recus:[...]}`; `lancer?uid=`, `repondre?id=&ok=1`; `salon?serveur=eu\|sg` → `{serveur, serveurs:[{id,nom,ping}]}` |
| `/bt/classement/photos` | `classement.photos_http()` (`classement.py:866-876`) | JSON `{photos:{uid:[cid,photo_url]}}` |
| `/bt/serie` | `serie.http(role)` (`serie.py:77-82`) | JSON `{montants, jour}`; uses the logged-in session `nuage._etat['session']` if open |
| `/bt/reseau[?choisir=eu\|sg\|auto]` | `jeu_en_ligne.http(requete)` (`jeu_en_ligne.py:196-203`) | JSON `{en_ligne, choisi, auto, serveurs:[{id,nom,ping}]}` |
| `/bt/arret` | inline (`serveur_local.py:230-238`) | replies `200 ok`, then `nuage.vider(10)` in default executor, then **`os._exit(0)`** (launcher shutdown; no auth) |
| any other path | `handlers.http.ROUTES[path]` then static files under `HERE/www/` (`239-249`) | `ROUTES` (`handlers/http.py:3-11`) is populated only by `@route` in `handlers/login.py:15-23` |
| `/loginlist.txt`, `/loginlist_rel_cn.txt` | `http_loginlist` (`handlers/login.py:15-18`) | `"1 127.0.0.1 47100 local\n"` (hostnum, host, port, name) |
| `/client_zonelist.txt`, `/client_zonelist_rel_cn.txt` | `http_zonelist` (`handlers/login.py:20-23`) | `"1 Serveur-Local hybrid 202001010000 1 local\n"` |

Fallback/static responses are `text/plain; charset=utf-8`; unknown → `404 not found`. Static path is `normpath`-checked
against `HERE/www`. Only the fallback path logs `HTTP <method> <path> -> status (n octets)` (`254`).

What hits first:
- The **launcher** starts `main.py` with the env vars above and calls `/bt/arret` on exit (`serveur_local.py:236`
  comment "arret demande par le launcher").
- The **client** (patched `btpatch`) loads the server/zone lists over HTTP (`/loginlist.txt`, `/client_zonelist.txt` —
  `127.0.0.1:47100`), therefore port 47080 is contacted before any TCP game port. It then opens TCP **47100** (login),
  sends `C_LOGIN_AUTH`, and `S_LOGIN_AUTH` hands it the gate `127.0.0.1:47101`. Gameplay-side patch features poll
  `/bt/langue`, `/bt/reseau`, `/bt/salon`, `/bt/boutique_jour`, `/bt/pack_taux`, `/bt/showdown/*`, `/bt/photo*`,
  `/bt/defi*`, `/bt/classement/photos`, `/bt/serie`.

---

## 3. Wire format ("nex" protocol, `nex.py`)

Header comment `nex.py:1-11`: reproduces the client's `network/nex_prot.py`.

### 3.1 Framing

- Frame = `u16 LE total_length` (includes the 2 length bytes) + payload (`core.py:66`, `bataille/session.py:22`).
- Payload = `u16 LE cmd` + `u8 subcmd` + tagged body (`nex.py:270`, `273`: `struct.pack('<HB', cmd, subcmd)`).
- Minimum frame length = 5 (`core.py:14` `TRAME_MIN = 5`; logged and connection closed if `< 5`, `core.py:95-97`).
- No compression, no checksum, no sequence number at frame level (battle ordering uses `S_FIGHT_FRAME.frame_idx`).
- Max frame length representable: 65535 (u16). `BINBUFF` batching in battle keeps frames below that (`MAX_FRAME_BYTES =
  60000`, `bataille/session.py:11,112`).

Real encoded examples (verified with the `.pyc` codec):
```
S_SYS_GAME_ENCRYPT_SEED (65534/101) need_encrypt=0,in_seed=0,out_seed=0,need_handshake=0:
  13 00 | fe ff | 65 | 21 00 | 62 00 00 00 00 | 63 00 00 00 00 | 24 00          (19 bytes)
  u16 len=19, cmd=0xfffe, sub=0x65=101, tag 0x21 (8-bit idx1)=0, tag 0x62 (32-bit idx2)=0, 0x63=0, 0x24 (8-bit idx4)=0

S_LOGIN_GATE_PREPARE (1/111) is_test_branch=0, timestamp=1766500000, timezone=1:
  0e 00 | 01 00 | 6f | 21 00 | 62 a0 a6 4a 69 | 23 01                              (14 bytes)

S_LOGIN_JOIN_QUEUE (1/108) conn_key='', queue_pos=-1, line_time=0.0:
  12 00 | 01 00 | 6c | a1 00 00 | 62 ff ff ff ff | 63 00 00 00 00                  (18 bytes)

S_LOGIN_RES (1/103) err_code=0, err_msg='', info={client_version:'1.0.254.0', login_key:'cle-locale-1000001'},
  is_relogin=0, server_region='CN':
  35 00 | 01 00 | 67 | 21 00 | a2 00 00 |
  a3 21 00 | a1 09 00 "1.0.254.0" | a2 12 00 "cle-locale-1000001" |
  24 00 | a5 02 00 "CN"                                                           (53 bytes)
  (0xa3 = (wire 5 << 5) | idx 3, length 0x0021 = 33 bytes of optional body)
```

### 3.2 Tags

`nex.py:16-19,24-49`:
- wire types: `1=8B` (INT8/UINT8), `2=16B` (INT16/UINT16), `3=32B` (INT32/UINT32/FLOAT), `4=VARINT`,
  `5=VARLEN` (VARSTR/ARRAY/BINBUFF/OPTIONAL), `6=FVEC` (FVEC3 → 12 bytes of 3×f32).
- `gen_tag(idx, typ)`:
  - `idx <= 15`: 1 byte `(wire & 7) << 5 | idx` (bit 4 = 0).
  - `idx > 15`: 2-byte value `(wire & 7) << 13 | idx | 0x1000`, written **big-endian byte order**
    (`pack_tag`: `struct.pack('<BB', tag>>8 & 255, tag & 255)`); `unpack_tag`: if first byte `& 0x10`, combine
    `fb << 8 | sb`. Examples: idx 16 INT32 → `70 10`; idx 84 VARINT → `90 54`; idx 20 UINT8 → `30 14`.
  - Field indices are only `0..84` in `protos.json`; 33 top-level messages have at least one field with idx > 15.

### 3.3 Value encodings (`nex.py:106-150,183-254`)

| Type | Encoding |
|---|---|
| INT8/UINT8/INT16/UINT16/INT32/UINT32/FLOAT | little-endian `<b <B <h <H <i <I <f`; integers are clamped to range on encode |
| VARINT | zigzag `(v<<1 ^ v>>63) & 2^64-1`, then "prefix" varint (below) |
| VARSTR / BINBUFF | `u16 LE byte_len` + bytes; encode: `None→b''`, `bytes`, else `str(v).encode('utf-8')`; **decode always returns `bytes`** (that is why handlers use `_s()` helpers, e.g. `handlers/login.py:49-50`, `bataille/handlers.py:41`) |
| ARRAY | `u16 LE byte_len` + items. Element descriptor may be a scalar type (items concatenated) or a field list (each item = `u16 LE item_len` + all fields of the struct, in order, with `skip_none=True` so `None` fields are omitted but the tag order is fixed). Encoder refuses > 65535 bytes |
| OPTIONAL | `u16 LE byte_len` + tagged body with only present (non-`None`) fields |
| FVEC3 | `struct.pack('<fff', x, y, z)` (12 bytes) |
| unknown tag on decode | skipped using wire type: fixed sizes, varlen `u16+len`, varint from first byte (`skip_len`, `59-70`) |

Default-filling on decode (`unpack_fields`, `236-254`): for a **message body** (and struct array items) every field of
the schema that was absent is filled with `default_value(d)`: `0` / `0.0` / `b''` / `[]` / `{}` / `(0.0,0.0,0.0)`.
Inside an **OPTIONAL** (`is_optional=True`) absent keys stay absent. `protos.json` stores no explicit defaults.

### 3.4 VARINT (`nex.py:72-104`)

It is not LEB128. After zigzag, `bits = (z|1).bit_length()`, `n = 1 + (bits-1)//7` (1..8 bytes). If `bits > 56`
(`z >= 2^56`), the encoding is the escape byte `0x00` followed by `u64 LE z` (9 bytes total). Otherwise the value
`(2*z + 1) << (n-1)` is written little-endian in `n` bytes: the low `n-1` bits of byte 0 are zero (trailing-zero count
= `n-1`, hence the decoder derives `n = tz(byte0)+1`), bit `n-1` is the terminating 1, the remaining bits carry zigzag
`z`. Decoding: byte0 odd → `z = byte0 >> 1`; byte0 == 0 → 8-byte LE follows; else read `n` bytes, OR, shift right `n`,
then zigzag-decode `z>>1 ^ -(z&1)`.
Verified: `0→01`, `1→05`, `-1→03`, `63→fd`, `-64→ff`, `64→02 02`, `1000→42 1f`, `-128→fe 03`, `2^20→08 00 00 02`,
`2^31-1→d0 ff ff ff 1f`, `-2^31→f0 ff ff ff 1f`, `2^40→20 00 00 00 00 80`,
`2^55→00 00 00 00 00 00 00 00 01` (9 B), `2^62→00 00 00 00 00 00 00 00 80` (9 B).

### 3.5 Encryption / handshake

- **Disabled.** Every connection starts with a plaintext seed message announcing `need_encrypt=0`:
  - lobby/gate: `core.Session.on_connect` (`core.py:122-123`) sends `S_SYS_GAME_ENCRYPT_SEED` (65534/101)
    `{need_encrypt:0,in_seed:0,out_seed:0,need_handshake:0}`;
  - battle: `BattleSession.on_connect` (`bataille/session.py:68-69`) sends `S_SYS_BATTLE_ENCRYPT_SEED` (65534/102)
    with the same zeros.
  No code path ever assigns `sess.rc4_in` / `sess.rc4_out` (grep: only declarations `core.py:51-52` and checks
  `67-68, 92-93, 104-105`), so all traffic is plaintext.
- The RC4 machinery exists anyway: `nex.Rc4(seed)` (`nex.py:280-309`): 256-byte key table
  `key[4*i..4*i+3] = little-endian (seed ^ i)` for `i in 0..63`, standard KSA (`j=(j+S[i]+key[i])%256`), standard PRGA
  XOR stream; stateful across calls (so encrypting the 2-byte length and the body separately, as `core.py:92-105` does
  on receive, is consistent with encrypting the whole frame at once, as `send()` does at `core.py:67-68`).
- `client_seed_transform(in_seed, out_seed)` (`nex.py:312-315`) returns
  `((in_seed ^ 818643562) - 242345) & 0xffffffff`, `((out_seed ^ 618399863) - 242335) & 0xffffffff` — the transform the
  client applies in `net.rc4_done` before using the seeds. Unused server-side.

---

## 4. Dispatch, handlers and session objects (`core.py`)

### 4.1 Registry

- Module globals (`core.py:11-19`): `PROTO = nex.Protocol()`, `HANDLERS = {}`, `QUIET = set()`,
  `TRAME_MIN=5`, `DECODAGE_MAX=20`, optional `TRACE` file (`BT_TRACE`) for `C_FIGHT*` receive traces,
  `CONNECT_HOOKS`, `CLOSE_HOOKS`.
- Decorators: `@handler(*names)` (`28-34`) simply assigns `HANDLERS[name] = fn` (last registration wins);
  `@on_connect(kind)` (`21-26`) appends to `CONNECT_HOOKS[kind]`; `handlers/http.py:5-10` `@route(path)` fills
  `ROUTES`; `handlers/lobby.py:119-134` `@lobby_handler(*names)` records in `LOBBY_HANDLERS`, and refuses to overwrite
  a handler owned by another module (logs "deja gere par ..., handler du lobby non enregistre").
- Import/registration order: `serveur_local.py` imports `handlers` (line 24) → `handlers/__init__.py:4-14` imports
  `http, sysmsg, login, avatar, match, chat, amis_jeu, clan_jeu, equipe_jeu, cadeaux, lobby` in that order; then
  `serveur_local.py:37-38` imports `bataille.session` and `bataille.handlers`.
- Static inventory: **309 registrations, 308 unique names**; all names exist in `protos.json` (`C_*` only).
  Only duplicate: `C_GAME_CHECK_GIVE_PRESENT` in `handlers/cadeaux.py:81` and `handlers/lobby.py:2391`; cadeaux wins
  because lobby is imported later and `lobby_handler` skips existing foreign handlers.
  Per module: `bataille/handlers.py` 80 (+cadeaux 2) · `handlers/amis_jeu.py` 19 · `handlers/avatar.py` 24 ·
  `handlers/chat.py` 1 · `handlers/clan_jeu.py` 23 · `handlers/equipe_jeu.py` 14 · `handlers/lobby.py` 125 ·
  `handlers/login.py` 4 · `handlers/match.py` 8 · `handlers/sysmsg.py` 9. Coverage: 308 of 739 client→server messages
  in `protos.json` have a handler. Static scan finds 243 distinct `S_*` names referenced in server code (of 795
  server→client definitions; 551 message names total appear as string literals).
- **The registry is global for all three TCP ports** (login, gate, battle all use `core.HANDLERS`). `sess.kind` only
  selects `CONNECT_HOOKS`; no handler is restricted by port. A `C_FIGHT_*` sent on the lobby connection would run the
  handler with `sess.battle` absent (`_player()` returns `(None, None)`, `bataille/handlers.py:14-21`).

### 4.2 `core.Session` (`core.py:40-170`)

Fields: `id` (global incrementing counter starting at 1, `43-46`), `server=None`, `reader/writer`, `kind`
(`'login'|'passerelle'|'bataille'`), `rc4_in/rc4_out=None`, `account=None`, `player=None` (the role dict / dict shared
with `accounts._vivants`), `state={}` (per-connection scratch: `'battle'`, `'recherche_1v1'`, `'duel_en_ligne'`,
`'retour_en_ligne'`), `closed=False`, `peer='ip:port'`.

`send(name, data)` (`60-74`): `payload = PROTO.encode(name, data or {})` (failure → log + drop);
`frame = u16(len(payload)+2) + payload`; optional RC4; DEBUG log `>> name data` unless in `QUIET`; `writer.write(frame)`
only (no `drain()` here; exceptions set `closed=True`).

`run()` (`76-120`, confirmed by bytecode as described in the caveats):
1. log `[id] connexion peer (kind)`, `await on_connect()`.
2. outer loop `while not closed`: `chunk = await reader.read(65536)`; if empty break; `buf += chunk`.
3. inner loop over `buf`: if `pending_len == 0`: need ≥ 2 bytes (else break to drain), optionally RC4-decrypt the
   2-byte head, `pending_len = u16 LE`; if `< TRAME_MIN` log + close + break. Then if `len(buf) < pending_len` break;
   extract `body = buf[2:pending_len]`, strip `buf = buf[pending_len:]`, `pending_len=0`, optional RC4 on body,
   `await dispatch(body)`, loop again.
4. after inner loop `await writer.drain()`; repeat outer loop.
   Exceptions: `ConnectionResetError`/`IncompleteReadError`/`BrokenPipeError` swallowed; any other `Exception` logged
   ("erreur de session", present in `.pyc`, dropped by pycdc). Finally: `closed=True`, `on_close()` hooks (each in
   try/except), `writer.close()`, log `deconnexion`.
5. `on_connect()` (`122-127`): send `S_SYS_GAME_ENCRYPT_SEED` zeros, then call every `CONNECT_HOOKS[kind]` (`await` if
   coroutine). Only one hook exists: `@on_connect('passerelle') gate_connected` (`handlers/login.py:42-47`).

`dispatch(body)` (`137-170`):
- `name, cmd, sub, data = PROTO.decode(body, 'C')` — **always direction `'C'`**.
- decode exception → increments `_erreurs_decodage`, logs hex of first 64 bytes for the first 3 errors, closes the
  connection once `>= DECODAGE_MAX = 20` (`145-147`).
- `name is None` (unknown `(cmd,sub)` for dir C, or body < 3 bytes would raise) → warning `message inconnu cmd=X sub=Y`,
  ignored.
- TRACE: if `BT_TRACE` is set and name starts with `C_FIGHT`, appends `time [id] name data` to the trace file.
- DEBUG log `<< name data` (plus `[NON GERE]` when no handler); unknown-but-known messages are silently ignored.
- Calls `fn(self, data)`; awaits if coroutine; exceptions are caught and logged (`erreur dans le handler`), session
  stays alive; synchronous handlers taking > 20 ms are logged `lent`.
- `QUIET` names suppress DEBUG logs: `sysmsg.py:6,13` and `bataille/handlers.py:12` (echoes, `S_FIGHT_FRAME`,
  `C_FIGHT_ACTION`, movement/fire sync, oracle, etc.).

### 4.3 `BattleSession` (`bataille/session.py:56-202`)

- Inherits `core.Session`; adds `battle=None`, `frame_idx=1`, `queue=[]`, `frame_task=None`, oracle state
  (`oracle_seq`, `oracle_wait{}`), `perf=PerfServeur()`, `fighter=None`.
- `on_connect` (`68-69`): only `S_SYS_BATTLE_ENCRYPT_SEED` zeros.
- `push(name, data)` (`83-90`): encodes full frame via `encoder()` (u16 len + payload), queues `(name, buf)` in memory;
  `push_brut` lets `Bataille.push_sessions` encode a world message once and push the same bytes to every human session
  (`bataille/partie.py:220-235`). `QUIET`/DEBUG logging and `BT_TRACE_UNITE` trace filter on `unit_id`/`player_unit_id`.
- `flush_frame()` (`105-122`): drains the queue, splits into batches where each batch's `sum(len(buf)+8)` must stay
  `<= MAX_FRAME_BYTES = 60000`; for each batch sends **directly** (not queued)
  `S_FIGHT_FRAME (23/101) {frame_idx, msg_list:[{msg_buf: <full framed message bytes>}]}` then `frame_idx += 1`.
  So each `msg_buf` is a BINBUFF containing an independently framed nex message (u16 len + cmd/sub/body); a logical
  message can be split across successive `S_FIGHT_FRAME`s only at batch boundaries.
- `frame_loop()` (`124-149`, .pyc-corrected): 20 Hz (`FRAME_DT = 0.05`), deadline `nxt += 0.05`, resync if late by
  > 0.25 s, `await asyncio.sleep(max(0, delay))`; computes real `gap`; if `battle.session is self` calls
  `battle.tick(min(0.2, gap))` (try/except log); then `nbytes, nmsgs = flush_frame()` and `perf.frame(gap, calc, ...)`;
  `PerfServeur` logs throughput every 30 s (`24-53`).
- `start_frames()` (`150-154`): does nothing if `battle.boucle_propre` (dedicated online battles run their own loop in
  `bataille/en_ligne.py:80-124` calling `flush_frame()`), otherwise starts `frame_loop` task.
- Oracle (client-side raycast helper): `_oracle(kind, flat, timeout=3.0)` sends
  `S_FIGHT_QUERY_POINT_LIST_HEIGHT (23/218) {heights, ack="bt_h:<seq>"|"bt_v:<seq>"}`; the client answers
  `C_FIGHT_QUERY_POINT_LIST_HEIGHT (23/80)` which `bataille/handlers.py:97-100` routes to `on_oracle_reply` resolving
  the future with `points`; `ground_heights` chunks 1500 points, `lines_of_sight` timeout 1 s.
- `on_close` (`71-81`): cancels `frame_task`, resolves pending oracle futures with `None`, then
  `self.battle.on_disconnect()` if this session is the host session, else `battle.depart_humain(self)` (invite).

### 4.4 Logging / tracing knobs
`core.QUIET` (above), `BT_TRACE` (`core.py:16`, also battle push trace at `bataille/session.py:99-101`),
`BT_TRACE_UNITE`. Log file detail is governed by `setup_logging` (`serveur_local.py:41-63`).

---

## 5. Message catalogue in `protos.json`

File: `C:\BT Revival\serveur\data\protos.json`, 926 124 bytes. Top-level keys: `messages`, `modules`, `proto_ver`.

- `proto_ver`: `{"PROTO_VER": 276659}`. It is read once into `Protocol.proto_ver` (`nex.py:260`) and **never used or
  validated**: the client's `C_LOGIN_AUTH.proto_svn_ver` (tag 1, INT32) is ignored by `handlers/login.py:34-40`.
  It is evidently the client build/protocol SVN version from which the schema was exported.
- `modules`: 32 entries `{name: {CMD, DESC}}`; every message's `cmd` equals its module's `CMD` (verified 1536/1536).
  `DESC` is Chinese; counts are messages per module:

  | module | CMD | n | DESC (meaning) | module | CMD | n | DESC |
  |---|---|---|---|---|---|---|---|
  | `login_pto` | 1 | 26 | 登陆协议 (login) | `fight_pto` | 23 | 244 | 战斗协议 (fight) |
  | `msg_pto` | 21 | 10 | 聊天消息 (chat msgs) | `game_pto` | 24 | 171 | 游戏服协议 (game) |
  | `avatar_pto` | 22 | 1 | 角色信息 (avatar: `S_AVATAR_GAME_PLAYER`) | `misc_pto` | 25 | 8 | 杂项协议 (misc) |
  | `game2_pto` | 26 | 185 | 游戏服协议2 | `fight2_pto` | 27 | 225 | 战斗协议 (fight 2) |
  | `game3_pto` | 28 | 168 | 游戏服协议3 | `game4_pto` | 29 | 35 | 游戏服协议4 |
  | `vehicle_pto` | 41 | 40 | 载具协议 (vehicles) | `social_pto` | 61 | 90 | 社交系统 (social) |
  | `team_pto` | 62 | 43 | 战队系统 (teams/clans) | `rank_pto` | 81 | 17 | 排名系统 (ranking) |
  | `chat_pto` | 82 | 5 | 聊天系统 (chat) | `dt_pto` | 83 | 14 | 建造与拆卸 (build/destroy) |
  | `dt_terrain_pto` | 84 | 11 | 地底模式 (underground) | `fight_tool_pto` | 85 | 33 | 战斗道具 (fight items) |
  | `mail_pto` | 101 | 12 | 邮件系统 (mail) | `present_pto` | 102 | 8 | 赠礼系统 (gifts) |
  | `activity_pto` | 103 | 65 | 活动相关 (activities) | `room_pto` | 121 | 39 | 自定义房间 (custom rooms) |
  | `worldcup_pto` | 122 | 10 | 战斗协议2 (world cup) | `conquer_pto` | 123 | 2 | 纷争领域战场 (conquer) |
  | `breakout_pto` | 124 | 8 | 突围战场 (breakout) | `medal_pto` | 125 | 5 | 勋章模式 (medal) |
  | `death_pto` | 126 | 8 | 团队死亡竞技 (team deathmatch) | `playground_pto` | 127 | 16 | 游乐战场 (playground) |
  | `oa_island_pto` | 128 | 12 | 初心岛协议 (OA island) | `skill_pto` | 129 | 8 | 技能相关 (skills) |
  | `rpc_pto` | 60000 | 7 | RPC协议 | `sys_pto` | 65534 | 10 | 引擎相关指令 (engine/system) |

- `messages`: 1536 objects with keys `body, cmd, desc, dir, func, mod, module, name, subcmd`:
  - `dir`: `'C'` (client→server) 740 entries / `'S'` (server→client) 796 entries (by distinct name: 739 / 795).
  - `cmd` 1..65534, `subcmd` 1..255. `(dir, cmd, subcmd)` is unique (0 duplicates); C and S never share both cmd and
    subcmd in this export (0 cases), and the server keys them separately anyway.
  - `name`: two names are duplicated across modules: `C_GAME_REALNAME_AUTH` (24/59 `game_pto` and 1/11 `login_pto`) and
    `S_GAME_REALNAME_AUTH` (24/181 and 1/114). `Protocol.by_name` keeps the last occurrence (`nex.py:263-265`), so
    `by_name` has 1534 entries while `by_id` has 1536.
  - `module`: the `*_pto` table above; `mod` (client Python module, e.g. `login.loginproc`,
    `service.battle.fight`, `fight.fight_cmd_manager`, `uiview.message`) and `func` (client handler name, e.g.
    `handle_C_FIGHT_ACTION`, `S_MSG_BANNER`) are present on ~1530 entries and identify the client-side receiver; `desc`
    is empty on all 1536.
  - `body`: ordered list of field descriptors `[idx, type, name]` or `[idx, 'ARRAY'|'OPTIONAL', name, elem]` where
    `elem` is a scalar type string or another field list. Types used (occurrences incl. nested): INT32 2391, INT8 1181,
    VARSTR 1062, FLOAT 769, ARRAY 671, VARINT 660, UINT8 499, UINT16 228, OPTIONAL 170, INT16 143, FVEC3 95,
    BINBUFF 28, UINT32 25. Largest tag index 84.

- Generation/use: there is no generator in the server tree; `nex.py:10` says "exporte du client". It is a static export
  of the client's protocol metadata (module/class metadata + field lists + client handler module/function), consumed
  only by `nex.Protocol` (`nex.py:256-277`): `encode(name, data)` looks up `by_name[name]`, packs `u16 cmd, u8 sub,
  pack_fields(body, data, skip_none=True)`; `decode(payload, direction)` reads `cmd, sub` and looks up
  `(direction, cmd, sub)` in `by_id`, then `unpack_fields(body, payload, 3, len(payload))` (top-level defaults filled).
  `modules`, `proto_ver`, `mod`, `func`, `desc`, `module` are not used at runtime. `encode` ignores `dir`; `decode` in
  `core.py:139` always uses `'C'`.

---

## 6. End-to-end flow (exact IDs and fields)

IDs below are `cmd/subcmd` from `protos.json`.

### 6.1 Quick reference

| Message | ID | Key fields |
|---|---|---|
| `C_LOGIN_AUTH` | 1/1 | proto_svn_ver:INT32, sauth_json, platform, channel, **sdkuid**, device_id, app_channel, client_version, sdk_version, udid, ip_info, auth_platform (all VARSTR) |
| `S_LOGIN_AUTH` | 1/102 | err_code:INT8, err_msg, warn_msg, unisdk_login_json, auth_hostid:INT32, auth_sn, zone_list:ARRAY[{zone_id, gate_hostid, gate_ip, gate_port:UINT16, role_list:ARRAY[{role_uid:INT32, name, auth_platform}]}], origin_account, aid:VARINT, sdk_username, used_name:ARRAY[VARSTR], is_ntes_pc_auth, need_realname, need_realname_reason, need_realname_v2, need_realname_reason_v2[16], create_need_realname[17] |
| `C_LOGIN_CREATE` | 1/2 | auth_hostid, auth_sn, device_id, name, gender:INT8, basic_info, cid:VARINT, face_type, skin_color, hair_type, hair_color (VARINT), use_random_name, platform, auth_platform, select_mobile_pf |
| `C_LOGIN_ENTER` | 1/3 | auth_hostid, auth_sn, device_id, **uid:INT32**, basic_info, platform, auth_platform, force_login:UINT8, select_mobile_pf |
| `C_LOGIN_RELOGIN` | 1/4 | login_key, device_id, uid:INT32, platform, client_version |
| `S_LOGIN_GATE_PREPARE` | 1/111 | is_test_branch:INT8, timestamp:INT32, timezone:INT8 |
| `S_LOGIN_JOIN_QUEUE` | 1/108 | conn_key:VARSTR, queue_pos:INT32, line_time:FLOAT |
| `S_LOGIN_RES` | 1/103 | err_code:INT8, err_msg:VARSTR, info:OPTIONAL{client_version, login_key}, is_relogin:INT8, server_region:VARSTR, aas:OPTIONAL |
| `S_SYS_GAME_ENCRYPT_SEED` | 65534/101 | need_encrypt:INT8, in_seed:INT32, out_seed:INT32, need_handshake:INT8 |
| `S_SYS_BATTLE_ENCRYPT_SEED` | 65534/102 | same four fields |
| `C_SYS_GAME_ECHO` / `S_SYS_GAME_ECHO` | 65534/1 / 65534/103 | timestamp:INT32 → timestamp, svr_ts:INT32, svr_ms:INT16 |
| `C_SYS_BATTLE_ECHO` / `S_SYS_BATTLE_ECHO` | 65534/2 / 65534/104 | timestamp, echo_id:VARINT, net_srtt, net_drtt, net_flag:UINT8 → + svr_ts, svr_ms |
| `S_AVATAR_GAME_PLAYER` | 22/101 | uid, aid, name, gender, guide_finish:UINT8, is_inner_host:UINT8, is_daily_first, good_uid, is_ov_user, verify_info, verify_type, do_rename_guide, user_game_experience, in_battle |
| `C_GAME_GET_AVATAR_INFO` | 24/70 | (empty) |
| `S_GAME_GET_AVATAR_INFO` | 24/191 | 80+ tagged fields (uid, name, lv, exp, gold, star, diamond, bag, clothes_suit, head_own_frames, selected_match_queues[70], inited_char[74], …) |
| `C_GAME_START_MATCH2` | 24/22 | fill_member:UINT8, match_queues:ARRAY[{game_mode:UINT8, team_modes:ARRAY[UINT8]}] |
| `S_GAME_MATCH_SUCCESS` | 24/171 | game_mode:UINT8, team_mode:UINT8 |
| `S_GAME_SWITCH_TO_BATTLE` | 24/163 | **ip:VARSTR, port:INT32, login_key:VARSTR, tcp_port:INT32** |
| `S_GAME_CANCEL_MATCH` | 24/157 | (empty) |
| `S_GAME_MATCHING_INFO` | 24/156 | ave_wait_time:VARINT, waited_time:VARINT, fill_member:UINT8, game_modes:ARRAY[UINT8] |
| `C_GAME_CANCEL_MATCH` | 24/23 | (empty) |
| `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE` | 26/66 | fight_id:INT32 |
| `C_GAME_BATTLE_CONN_FAIL` | 24/99 | net_type:INT8, battle_ip, ip, os:INT8 |
| `S_GAME_INFORM_RECONNECT_STATE` | 24/109 | rank, credit, gold, team_mode:INT8, need_reconnect:INT8, guide:UINT8, delay_ob:UINT8, exp, platform_conflict, confirm |
| `C_GAME_CONFIRM_RECONNECT_BATTLE` | 24/19 | ans:INT8 |
| `C_FIGHT_REQ_LOGIN` | 23/47 | uid:INT32, login_key:VARSTR |
| `C_FIGHT_REQ_RELOGIN` | 23/48 | uid:INT32, login_key:VARSTR |
| `C_FIGHT_LOGIN` | 23/1 | uid, name:VARSTR, key:VARSTR, game_hostid:UINT16, is_relogin:INT8 (exists in protos, no server handler) |
| `S_FIGHT_JOIN_FIGHT` | 23/102 | fight_id, unit_id, frame_idx, battle_id, scene_name, x/y/z:FLOAT, mode:UINT8, is_relogin:INT8, fight_type:UINT8, training_id:UINT16, total_fight_num:UINT32, open_build_elf, quality:UINT8, m_consume_rate:INT16, extra:OPTIONAL{start_time_ts}[17], camp_id[18], team_mode[19], fight_sn[20], game_mode_fight_num[21], is_freshman_fight[22], use_signal[23], use_poison_new[24] |
| `C_FIGHT_QUIT` | 23/2 | key:VARSTR |
| `S_FIGHT_QUIT_FIGHT` | 23/103 | (empty) |
| `S_FIGHT_FRAME` | 23/101 | frame_idx:INT32, msg_list:ARRAY[{msg_buf:BINBUFF}] |
| `C_FIGHT_QUERY_POINT_LIST_HEIGHT` | 23/80 | points:ARRAY[{pos_x:FLOAT,pos_z:FLOAT}], ack:VARSTR, is_dynamic:INT8 |
| `S_FIGHT_QUERY_POINT_LIST_HEIGHT` | 23/218 | heights:ARRAY[FLOAT], ack:VARSTR |
| `S_FIGHT_PLAYER_INIT` | 23/105 | unit_id, move_info:OPTIONAL, avatar_basic:OPTIONAL, avatar_equip_set:ARRAY, auto_parachute:OPTIONAL, avatar_trap_bag, avatar_tmp_bag, waiting_reborn, is_robot, first_init |
| `S_FIGHT_STATE_INFO` | 23/225 | stage:UINT8, start_stage_time:INT32 |
| `S_MSG_TELL` / `S_MSG_BANNER` | 21/101 / 21/105 | msg:VARSTR, args:ARRAY[{value_type:INT8, value:VARSTR}], show_type / banner_type (+ext OPTIONAL) |

### 6.2 Step by step

1. **HTTP lists** (client start): `GET /loginlist.txt` → `"1 127.0.0.1 47100 local\n"`; `GET /client_zonelist.txt` →
   `"1 Serveur-Local hybrid 202001010000 1 local\n"` (`handlers/login.py:15-23`).
2. **Login TCP 47100** (`login_conn`): server immediately sends `S_SYS_GAME_ENCRYPT_SEED` (from
   `core.Session.on_connect`). Client sends `C_LOGIN_AUTH (1/1)`.
   - `handlers/login.py:33-40`: takes only `sdkuid` (decoded UTF-8); `accounts.sdkuid_courant()` returns
     `compte_<BT_COMPTE_ID>` if the launcher set a numeric `BT_COMPTE_ID`, else the client's `sdkuid`, else
     `config.LOCAL_SDK_UID = 'local_player'` (`accounts.py:32-37`).
   - `accounts.load_account(sdkuid)` (`accounts.py:63-77`): in-memory cache `_vivants[sdkuid]`, else
     `saves/compte_<sdkuid>.json`, else creates
     `{'sdkuid', 'aid':100001, 'created', 'roles': [], 'next_uid': 1000001}` and saves.
   - `accounts.imposer_pseudo(acc)` (`39-49`): if `BT_PSEUDO` is set and `BT_COMPTE_ID` numeric, renames all roles to it.
   - Response `S_LOGIN_AUTH (1/102)`: `err_code=0, err_msg='', warn_msg=''`,
     `unisdk_login_json = base64(json({'sdkuid': acc['sdkuid'], 'aid': str(acc['aid']), 'access_token':
     config.LOCAL_SESSION='session_locale'}))` (`25-26`), `auth_hostid=HOSTNUM=1`, `auth_sn='sn-local'`,
     `zone_list=[{zone_id:1, gate_hostid:1, gate_ip:'127.0.0.1', gate_port:47101, role_list:[{role_uid:r['uid'],
     name:r['name'], auth_platform:r.get('platform','ad')} ...]}]`, `origin_account=acc['sdkuid']`,
     `aid=acc['aid']`, `sdk_username = BT_PSEUDO or 'Joueur local'`, `used_name = [BT_PSEUDO]` or `[]`,
     `is_ntes_pc_auth=0, need_realname=0, need_realname_v2=0, create_need_realname=0`.
     Only the `zone_list` gate IP/port route the client to the next connection.
3. **Gate TCP 47101** (`gate_conn`, kind `'passerelle'`): server sends, in order,
   `S_SYS_GAME_ENCRYPT_SEED`, then the `'passerelle'` connect hook (`handlers/login.py:42-47`):
   `S_LOGIN_GATE_PREPARE (1/111) {is_test_branch:0, timestamp:int(time.time()), timezone:-time.timezone//3600}` and
   `S_LOGIN_JOIN_QUEUE (1/108) {conn_key:'', queue_pos:-1, line_time:0.0}`. `queue_pos = -1` = no queue, immediate
   entry (comment `44`). `S_LOGIN_PREPARE (1/101)` and `S_LOGIN_UPDATE_QUEUE (1/109)` exist in protos but are never
   sent; `C_LOGIN_JUMP_QUEUE (1/8)` has no handler.
   Then the client sends one of:
   - `C_LOGIN_ENTER (1/3)`: `handlers/login.py:78-89` reloads account (cached or by current sdkuid), finds role by
     `data['uid']` else `acc['roles'][0]`; none → `S_LOGIN_RES {err_code:101, err_msg:'TID_PY_LOGIN_FAILED'}`; else
     `login_ok(sess, role)` then `classement.prechauffer()`.
   - `C_LOGIN_CREATE (1/2)`: `64-76` creates a single role `uid = acc['next_uid']++` (starts 1000001), name =
     `BT_PSEUDO` or packet `name` or `'Joueur'`, gender default 1, cid/face/hair/skin defaults 0, `guide_finish=135`,
     `platform = select_mobile_pf or 'ad'`; **replaces** `acc['roles'] = [role]`; saves; `login_ok`.
   - `C_LOGIN_RELOGIN (1/4)`: `91-105`, see §7.
   - `login_ok(sess, role)` (`52-62`): `sess.player = role`; `nuage.session_active(sess)` (registers the live session
     for cloud sync); sends `S_LOGIN_RES (1/103) {err_code:0, err_msg:'', info:{client_version:'1.0.254.0',
     login_key:'cle-locale-<uid>'}, is_relogin:0, server_region:'CN'}`; calls `avatar.send_initial(sess)`
     (`handlers/avatar.py:389-393`) which saves the account/role state and sends `S_AVATAR_GAME_PLAYER (22/101)`
     `{uid, aid, name, gender, guide_finish: guide_finish|135, is_inner_host:1, is_daily_first:0, do_rename_guide:1,
     user_game_experience, in_battle:0}`; if `jeu_en_ligne.disponible()` schedules `jeu_en_ligne.reprendre(sess)`
     (online-match recovery, §7).
     Note: the `login_key` in `S_LOGIN_RES.info` (`cle-locale-<uid>`) is **not** the battle ticket; battle tickets come
     from `S_GAME_SWITCH_TO_BATTLE.login_key`.
4. **Lobby bootstrap**: client sends `C_GAME_GET_AVATAR_INFO (24/70)` → `handlers/avatar.py:402-413` sends
   `S_GAME_GET_AVATAR_INFO (24/191)` with the first 2500 bag entries, extra bag chunks as
   `S_GAME_UPDATE_AVATAR_INFO (24/192) {update:{bag:[...]}}` (`BAG_CHUNK=2500`), then
   `S_GAME_GET_DANCE_SLOT_LIST_SIMPLE (28/132)`, `S_GAME_SEASON_BADGE_INIT (24/187)`, then
   `lobby.after_avatar_info(sess)` (`handlers/lobby.py:2688-2708`): `S_GAME_SEASON_ACCOUNT_INFO (28/118)`,
   task state (`S_GAME_TASK_STATE 24/200` etc.), `clan_jeu.connexion`, `S_MAIL_LIST (101/101)`,
   `S_GAME_RENAME_CNT_INFO (24/188) {free_rename_cnt: 0 if BT_PSEUDO else 1, ...}`,
   `S_GAME_OPENED_ACTIVITY (24/194) {activity_nids:[serie.NID]}`, `S_GAME_SEVEN_DAY_SIGN_IN_INFO (24/216)`,
   then a `S_GAME_UPDATE_AVATAR_INFO` pass-reward update.
   Heartbeat: `C_SYS_GAME_ECHO (65534/1) {timestamp}` → `S_SYS_GAME_ECHO (65534/103) {timestamp, svr_ts, svr_ms}`
   (`handlers/sysmsg.py:8-11`). Silent-accept list (`sysmsg.py:15-17`): `C_GAME_NET_DELAY`, `C_GAME_P2_LOG`,
   `C_GAME_PERFORM_STAT_INFO`, `C_GAME_UPLOAD_ANTI_CHEAT_INFO`, `C_LOGIN_ENTER_CREATE_ROLE`, `C_GAME_RTA_MIC_OPEN`,
   `C_GAME_SET_MATCH_PRIVATE`, `C_GAME_SET_HISTORY_MATCH_PRIVATE`.
5. **Matchmaking** (`C_GAME_START_MATCH2 24/22`, `handlers/match.py:27-99`):
   - Reads `match_queues[0] = {game_mode, team_modes[]}`; defaults `game_mode=16`, `team_modes=[1]`.
   - `team_mode == 13` (`defis.TEAM_MODE`, `defis.py:23`): `defis.rechercher(sess, game_mode)`; expired →
     `S_GAME_CANCEL_MATCH (24/157)` + `S_MSG_TELL` and return.
   - `team_mode == 12` (`showdown.TEAM_MODE`, `showdown.py:28`): takes the prepared showdown (`prendre_partie()`),
     schedules `jeu_en_ligne.rechercher(..., showdown=tournoi)`; missing → cancel + message.
   - `team_mode == 14` (`ENDGAME_TEAM_MODE`) → online if `jeu_en_ligne.disponible()`, else cancel + message.
   - `team_mode == 11` (`DUEL_TEAM_MODE`, `bataille/duel.py:30`) → online 1v1 or cancel + message.
   - `game_mode == 16` (`CLASSIQUE_GAME_MODE`) with `team_modes` intersecting `(1,2,3)` → online Classique unless
     `BT_CLASSSIQUE_LOCAL=1`; with Sans-construction modes → online unless local test.
   - Otherwise **local** battle: `b = Bataille(sess, game_mode, team_mode, duel, showdown)`
     (`bataille/partie.py:112-192`; `fight_id = Bataille.next_fight_id++` starting at 1; `login_key =
     'bataille-<fight_id>-<6 random digits>'`; registers `PENDING[login_key] = b`; `battle_id=1016`,
     `scene_name = carte_jeu.NOM` (`demo_4096` default), `team_mode`, etc.), stores `sess.state['battle'] = b`,
     `amis_jeu.debut_partie(sess)`, and sends:
     `S_GAME_MATCH_SUCCESS (24/171) {game_mode, team_mode}` then
     `S_GAME_SWITCH_TO_BATTLE (24/163) {ip:'127.0.0.1', port:47200 (BATTLE_PORT, unused), login_key:<battle key>,
     tcp_port:47201}`.
   - Online path (`jeu_en_ligne.rechercher`, `jeu_en_ligne.py:235-399`): POST `<game-server>/chercher` with
     `{carte, points, cartes, [showdown|mode/groupe/taille_groupe/remplir|prive]}` and `Authorization: Bearer
     BT_JEU_JETON|BT_JETON`; optional `S_GAME_MATCHING_INFO (24/156) {ave_wait_time, waited_time:0, fill_member,
     game_modes:[game_mode]}`; polls `GET /etat?id=` every 1 s (loop is decompiled as recursion-like; see file); on
     `etat=='trouve'` (or non-attente branch) records `saves/parties_en_ligne.json` (`noter_partie`),
     `sess.state['duel_en_ligne'] = {cle, serveur, ...}`, sends `S_GAME_MATCH_SUCCESS` (if UI) and
     `S_GAME_SWITCH_TO_BATTLE {ip:r['ip'], port:int(r['port']), login_key:r['cle'], tcp_port:int(r['port'])}`.
     `C_GAME_CANCEL_MATCH (24/23)` marks `rech['annulee']` and replies `S_GAME_CANCEL_MATCH (24/157)`
     (`match.py:100-103`, `jeu_en_ligne.py:401-407`).
6. **Battle TCP 47201** (`battle_conn` → `BattleSession`, kind `'bataille'`):
   - On connect: `S_SYS_BATTLE_ENCRYPT_SEED (65534/102)` only.
   - Client sends `C_FIGHT_REQ_LOGIN (23/47) {uid, login_key}` or `C_FIGHT_REQ_RELOGIN (23/48) {uid, login_key}`
     (`bataille/handlers.py:30-60`):
     - `C_FIGHT_REQ_RELOGIN` sets `sess.relogin_client = True` then calls the same `fight_login`.
     - `key = data['login_key'].decode('utf-8')`; `battle = PENDING.get(key)`; unknown → `refuser(sess)` sends
       `S_FIGHT_QUIT_FIGHT (23/103)` (client returns to lobby).
     - `getattr(battle, 'dedie', False)` → `battle.connexion(sess, key)` (dedicated online-battle class
       `PartieDediee`, `bataille/en_ligne.py`), refuse if not attached.
     - `battle.invites.get(key)` → `battle.join_invite(sess, key, invite)` (multi-human local test via `#rejoindre`
       or room guests; `handlers/chat.py:44-66` creates keys `'essai-invite-<fight_id>-<n>'` stored in
       `battle.invites[cle]` + `PENDING[cle] = b` and sends the guest `S_GAME_MATCH_SUCCESS` + `S_GAME_SWITCH_TO_BATTLE`).
     - `sess.public` set → refuse host key.
     - else host: `battle.join(sess, relogin=battle.joined)`.
   - `Bataille.join` (`partie.py:343-368`): binds `sess.battle`, on first join creates the player `create_player()`
     (plus duel opponent / showdown bots / `BATTLE_BOTS=99` bots) then `accueillir(sess, p, relogin, first)`.
   - `accueillir` (`370-431`) sends **directly** (bypassing the frame queue): `S_FIGHT_JOIN_FIGHT (23/102)` with
     `fight_id`, `unit_id`, `frame_idx=sess.frame_idx` (=1), `battle_id=1016`, `scene_name`, position `x/y/z`,
     `mode=game_mode`, `is_relogin` (1 only if `relogin and sess.relogin_client`), `fight_type=2`, `training_id=0`,
     `total_fight_num=10`, `open_build_elf=1`, `quality=0`, `m_consume_rate=config.BATTLE_BUILD_COST*10` (=50),
     `camp_id=0`, `team_mode`, `fight_sn='local-<fight_id>'`, `game_mode_fight_num=0`, `is_freshman_fight=0`,
     `use_signal=0`, `use_poison_new=1`; then `S_FIGHT_STATE_INFO (23/225) {stage, start_stage_time}`,
     `S_FIGHT_PLAYER_INIT (23/105) {first_init:1, ...}`, `S_FIGHT_BAG_INFO (23/145)`, `S_FIGHT_PLAYER_NUM (23/137)`,
     diamonds, `S_FIGHT_UPDATE_AOI_GRID_IDS (83/101)`, and depending on stage/plane:
     `S_FIGHT_WAIT_BEFORE_START (23/169)`, `S_FIGHT_AIRLINE_PREPARE (27/138)`, circle message, other players'
     `S_FIGHT_PLAYER_INIT`, loot announcements; on relogin/invite also `construction.resend_all`.
   - `sess.start_frames()` starts the 20 Hz loop; world updates are queued by `Bataille.push`/`push_sessions` and
     flushed as `S_FIGHT_FRAME (23/101)` (`bataille/session.py:105-122`).
   - Heartbeat/oracle on battle: `C_SYS_BATTLE_ECHO (65534/2)` → `S_SYS_BATTLE_ECHO (65534/104)` and RTT/dRTT relay
     to other clients via `S_FIGHT_PLAYER_UPDATE.avatar_basic` (`bataille/handlers.py:62-95`); oracle round-trip
     (`23/218` ↔ `23/80`).
   - `C_FIGHT_QUIT (23/2)` (`bataille/handlers.py:767-781`): host → `battle.abandon()`, `over=True`,
     `PENDING.pop(login_key)`, `sess.closed=True`; guest/multi-human → `depart_humain`, close.
7. **Return to lobby**: `C_GAME_SWITCH_TO_LOBBY_FROM_BATTLE (26/66)`, `C_GAME_BATTLE_CONN_FAIL (24/99)`,
   `C_GAME_RECEIVED_FIGHT_OVER_MSG (24/18)`, `C_GAME_WATCH_QUIT (26/35)`, `C_GAME_UPDATE_REC_STATUS (28/28)` are
   handled by `handlers/match.py:105-119`: `amis_jeu.fin_partie(sess)`; if `sess.state['duel_en_ligne']` exists,
   schedules `jeu_en_ligne.resultat(sess)` which polls `<game-server>/resultat?cle=` up to `RESULTAT_S=180 s` and applies
   gold/exp/ranking (`jeu_en_ligne.py:536-603`).

---

## 7. Reconnect / relogin and session states

### 7.1 Lobby/relogin
- Gate queue is bypassed entirely (`S_LOGIN_JOIN_QUEUE.queue_pos = -1`); no queue state machine exists.
- `C_LOGIN_RELOGIN (1/4)` (`handlers/login.py:91-105`): account is reloaded strictly from the launcher/local sdkuid
  (client `login_key` ignored); role from `data['uid']` or `roles[0]`; sends `S_LOGIN_RES {err_code:0, err_msg:'',
  info:{client_version:'1.0.254.0', login_key:'cle-locale-<uid>'}, is_relogin:1, server_region:'CN'}` or error 101
  with `is_relogin:1`. It sets `sess.account`/`sess.player` and logs, but **does not** call `avatar.send_initial`,
  `nuage.session_active` or `jeu_en_ligne.reprendre` (unlike `login_ok`).
- On disconnect the lobby session dies; `nuage.session_fermee` flushes pending cloud saves
  (`nuage.py:697-703`, registered `serveur_local.py:288`). `accounts._vivants` keeps role dicts alive in-process; a
  new login reuses the same dicts.
- There is no session takeover/kick logic for the lobby: `C_LOGIN_ENTER.force_login` is ignored.

### 7.2 Battle reconnect/relogin
- The battle ticket (`PENDING` key) stays valid while the `Bataille` object is alive (until `over`/`C_FIGHT_QUIT`;
  showdown battles with no client are abandoned after 30 s via `_showdown_sans_joueur`, `partie.py:492-504`).
- `C_FIGHT_REQ_RELOGIN` is for a client that still has the scene loaded (network cut, `network/reconnect.py`):
  sets `sess.relogin_client=True`; `S_FIGHT_JOIN_FIGHT.is_relogin=1` only in this case; `accueillir(... relogin=True)`
  re-sends player/world state and `construction.resend_all`; existing bots/others get
  `reapparaitre_chez_les_autres` (`partie.py:427-431`).
- `C_FIGHT_REQ_LOGIN` (fresh game after a crash) leaves `relogin_client` unset → `is_relogin=0` → client reloads the
  full scene.
- `Bataille.join` sets `self.session = sess` (replacing the old session object without closing it explicitly);
  `sessions()` skips `closed` sessions and de-duplicates (`partie.py:237-247`). For invites,
  `join_invite` marks the previous invite session `closed=True` if still open (`partie.py:445-447`).
- `BattleSession.on_close` (`bataille/session.py:71-81`): host disconnect → `battle.on_disconnect()` (only logs, and
  for showdown schedules the 30 s abandon); invite disconnect → `battle.depart_humain(self)` (forfeit in duel).

### 7.3 Online-match recovery (`jeu_en_ligne.reprendre`, `jeu_en_ligne.py:461-510`)
- Scheduled 4 s after a successful `login_ok` when `jeu_en_ligne.disponible()` (needs `BT_JETON`/`BT_JEU_JETON` and a
  game-server URL, `BT_JEU != '0'`).
- Reads `saves/parties_en_ligne.json` (entries `{cle, serveur, type, mode, debut, uid}`, max age `PARTIE_MAX_S=10800 s`,
  written by `noter_partie` on every online match found). For each of the player's entries (newest first), calls
  `GET <game-server>/partie?cle=`.
  - If `r['retour']` is true and type in `classique/showdown/endgame/sans_construction`: stores
    `sess.state['retour_en_ligne'] = dict(entry, ip=r['ip'], port=r['port'])` and sends
    `S_GAME_INFORM_RECONNECT_STATE (24/109) {need_reconnect:1, confirm:1, team_mode:entry.mode, rank:0, credit:0,
    gold:0, exp:0, guide:0, delay_ob:0, platform_conflict:0}`. Client answers
    `C_GAME_CONFIRM_RECONNECT_BATTLE (24/19) {ans}` → `handlers/match.py:111-115` →
    `jeu_en_ligne.confirmer_retour(sess, bool(ans))`: if yes, sends `S_GAME_SWITCH_TO_BATTLE {ip, port,
    login_key: cle, tcp_port: port}` (remote game server) and sets `sess.state['duel_en_ligne']`; if no, starts
    `lire_plus_tard` polling `/resultat?cle=` every 5 s (up to 900 s) to apply the result when finished.
  - Otherwise starts `lire_plus_tard`; `etat in ('inconnu','annule')` drops the entry.

### 7.4 Session state summary
- `core.Session`: one object per TCP connection; `state` dict carries `battle` (host `Bataille`), `recherche_1v1`
  (online search marker), `duel_en_ligne`, `retour_en_ligne`; `account` and `player` are references into
  `accounts._vivants`. `BattleSession` adds `battle`, `fighter`, `queue`, `frame_idx`, `relogin_client`,
  `quitte`, oracle futures. `BattleSession` and lobby `Session` share `PROTO`/`HANDLERS` but nothing else.

---

## 8. Notable quirks and risks (transport/protocol)

1. **No encryption, no authentication on the wire**: all RC4/seed plumbing is inert (`need_encrypt=0`); login trusts
   `sdkuid` from the client unless `BT_COMPTE_ID` overrides it (`accounts.py:32-37`); any local process can call
   `/bt/arret` (kills the server with `os._exit(0)`), `/bt/langue`, `/bt/salon`, `/bt/reseau`, etc. without auth.
2. **Shared flat handler namespace across login, gate and battle**; dispatch key is only `(dir='C', cmd, subcmd)` from
   the global `protos.json`; unknown messages are ignored (logged), decode failures are tolerated up to 20 per session.
3. **`VARSTR` decode returns `bytes`** (schema declares strings), so handlers decode manually; `encode` accepts `str`
   and encodes UTF-8.
4. **TOP-LEVEL defaults are synthesized on decode** (missing fields appear as 0/''/[]/{}), while OPTIONAL bodies keep
   absent keys absent — handlers and `nex.pack_fields(skip_none=True)` rely on this asymmetry.
5. **Two `_compiler`/loop/frame_loop decompiler artifacts** (see top) mean the decompiled text in `nex.py`,
   `core.py`, `bataille/session.py` differs from the running `.pyc`; the `.pyc` behaviour is what is documented here.
6. **Duplicated message names** (`C/S_GAME_REALNAME_AUTH`) make `Protocol.by_name` ambiguous (last wins); `by_id` is
   fine. `proto_ver` (276659) is never checked.
7. **Battle framing is double**: every world message is itself a complete nex frame embedded as a BINBUFF inside
   `S_FIGHT_FRAME`; `flush_frame` caps each outer batch at 60000 bytes (by `len(buf)+8`) and increments `frame_idx`
   per batch; direct `sess.send()` messages (join sequence, frames, seed, echo replies) bypass the queue and have no
   frame index ordering with queued messages except that the queue is flushed on the next 20 Hz tick.
8. **Lobby `send()` never drains** per message; `run()` drains once per receive-loop iteration (after processing all
   complete frames in the buffer). `TCP_NODELAY` is set on login/gate/battle sockets (`serveur_local.py:111-120,263,
   268,273`).
9. HTTP server: no read timeout, no keep-alive, headers-only parsing for all routes except `/bt/photo` POST (body ≤
   2 MiB), 404 text fallback, static files under `www/`; `/bt/arret` blocks up to the `nuage.vider(10)` timeout
   before `os._exit(0)`.
10. `C_FIGHT_LOGIN (23/1)`, `C_LOGIN_JUMP_QUEUE`, `C_LOGIN_QUIT`, `C_LOGIN_RAND_NAME`, `C_MSG_TEST_ECHO`,
    `S_LOGIN_PREPARE`, `S_LOGIN_UPDATE_QUEUE`, `S_GAME_GET_MATCH_STATE`, most `C_ROOM_*` etc. exist in `protos.json`
    but have no server handler (see §4.1 for the full handled set).
