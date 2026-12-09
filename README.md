<div align="center">

# 🌧️ xPsiphon

### A simple terminal panel for running multiple Psiphon locations on one Linux server

**English** · [فارسی](README.fa.md)

<br>

[![Version](https://img.shields.io/badge/version-2.4.0-2ea043?style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Ubuntu%20%2F%20Linux-e95420?style=flat-square)](#-step-1--get-a-server)
[![Dependencies](https://img.shields.io/badge/python-3.8%2B%20(no%20pip%20deps)-ffd343?style=flat-square)](#)
[![Locations](https://img.shields.io/badge/locations-AUTO%20%2B%2028%20countries-8957e5?style=flat-square)](#-locations--ports)

</div>

---

## 💡 What is xPsiphon?

**xPsiphon turns one Linux server into a set of Psiphon proxies you can control from a single, simple menu.**

Psiphon is a free tool that tunnels your traffic out through servers around the
world. xPsiphon runs **one Psiphon tunnel per country** on your own server — all
at the same time, each on its own port — and gives you a simple panel to start,
stop, watch, and test them.

You do **not** need to be an expert. If you can copy and paste one command, you
can install it. Every step below is written for a first-timer.

## 📑 Table of Contents

**Start here (step by step)**
- [Step 1 — Get a server](#%EF%B8%8F-step-1--get-a-server)
- [Step 2 — Install xPsiphon](#-step-2--install-xpsiphon)
- [Step 3 — Start a location](#%EF%B8%8F-step-3--start-a-location)

**Everyday use**
- [The menu (interactive panel)](#%EF%B8%8F-the-menu-interactive-panel)
- [Command cheat-sheet](#%EF%B8%8F-command-cheat-sheet)
- [Locations & ports](#-locations--ports)
- [Dynamic locations, availability & modes](#-dynamic-locations-availability--modes)
- [Change a location's port](#-change-a-locations-port)
- [Config base & upgrades](#-config-base--upgrades)
- [Logs](#-logs)
- [Firewall & open ports](#-firewall--open-ports)
- [Ping & speed tests](#-ping--speed-tests)
- [Start on boot (autostart)](#-start-on-boot-autostart)

**Integrations**
- [HTTP API](#-http-api)

**Maintenance**
- [Update](#%EF%B8%8F-update)
- [Uninstall](#%EF%B8%8F-uninstall)
- [Paths](#%EF%B8%8F-paths)
- [Troubleshooting](#-troubleshooting)

**Security**
- [Security model](#-security-model)
- [Reporting a vulnerability](#-reporting-a-vulnerability)

**About**
- [Features](#-features)
- [Credits](#-credits) · [Donate](#-donate) · [License](#-license)

---

## 🖥️ Step 1 — Get a server

You need a small Linux server (a "VPS"). Almost any cheap one works.

- **Operating system:** any recent Linux with `systemd`. Ubuntu 22/24 and Debian
  are the most tested; the installer also detects and uses the native package
  manager on Fedora, RHEL 8+, AlmaLinux, Rocky Linux, CentOS 7, openSUSE, Arch
  Linux, Manjaro, and Alpine. **x86_64 only** — the Psiphon core binaries are
  built for x86_64 upstream.
- **Python:** 3.8 or newer. The installer checks the real version, and on
  distributions that still ship an older `python3` (RHEL/AlmaLinux 8, openSUSE
  Leap 15, CentOS 7) it installs a newer one (`python39` / `python311`) and
  exposes it as `python3`.
- **Size:** the smallest plan is enough (1 CPU / 512 MB RAM works).
- **Access:** you log in as `root` (or a user with `sudo`).

> **Alpine note:** the installer is a bash script and Alpine ships `ash` with no
> bash, so bash must exist before the one-liner can run:
>
> ```bash
> apk add --no-cache bash curl
> ```
>
> after that, the standard one-liner works (the installer also installs `procps`
> so the process table is complete).

```bash
ssh root@YOUR_SERVER_IP
```

Once you see the server's command prompt, continue to Step 2.

## 📥 Step 2 — Install xPsiphon

Copy this line, paste it into your server, and press Enter:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IzumiRain/xPsiphon/main/install.sh)
```

That's it. The installer does everything for you:

- ✅ installs `curl`, `ca-certificates`, and `python3` if they are missing
- ✅ downloads the Psiphon core engine and verifies it against a pinned
  SHA-256
- ✅ installs the `xpsiphon` command **and** the short `xp` alias
- ✅ creates all the location configs (`AUTO` + 28 countries)
- ✅ sets up the log, data, and run folders
- ✅ can install an optional hard-mode core you provide locally (never downloaded automatically)

When it finishes, check that it worked:

```bash
xp version      # should print: xPsiphon 2.4.0
xp doctor       # should show green OK lines
```

> 💡 **Want it to auto-start on every reboot?** Add `--enable-autostart` to the
> install command, or set it up later with `sudo xp autostart on`.

## ▶️ Step 3 — Start a location

The easiest choice is `AUTO`, which lets Psiphon pick the best server for you:

```bash
sudo xp start AUTO
```

Check that it is running:

```bash
xp status
```

Besides the process table, `xp status` prints a **Tunnels** block for the
running locations. The exit region and transport come from the engine's own
notices, not from what the config requested:

```text
Loc   Tunnel      Exit region   Transport                Last error
AUTO  connected   JP            FRONTED-MEEK-OSSH        -
DE    connecting  -             INPROXY-WEBRTC-OSSH      -
```

A "connected" notice means the tunnel is up; only `xp test` proves that
traffic flows through it. The same fields are available from the API.

Want a specific country instead? Use its two-letter code (see the
[full list](#-locations--ports)):

```bash
sudo xp start US      # United States
sudo xp start DE      # Germany
sudo xp start all     # start every location at once
```

Each location listens on its **own local ports**. For example:

```text
AUTO  →  SOCKS 127.0.0.1:1080   |  HTTP 127.0.0.1:8080
US    →  SOCKS 127.0.0.1:1101   |  HTTP 127.0.0.1:8101
```

## 🎛️ The menu (interactive panel)

Prefer a menu over typing commands? Just run:

```bash
xp
```

You'll get a panel where you can, with a single keypress:

- 📊 see full status, mode, and availability
- ▶️ start `AUTO`, or start / stop / restart a chosen location
- 🔎 refresh the location list and see `available` / `unavailable`
- 🛡️ switch a location between normal and hard mode
- ⏯️ start all / stop all
- 📜 tail a location's logs
- 🔁 toggle autostart
- 🔌 manage the HTTP API server (status / start / stop)
- 🔧 change a location's SOCKS/HTTP port
- 🧩 upgrade existing configs to the current base
- 🧱 run the firewall / open-port check
- 📶 run ping / speed tests
- 🩺 run doctor checks
- ⬆️ update xPsiphon
- 🗑️ uninstall xPsiphon

`xpsiphon` and `xp` are the same command — use whichever you like.

## ⌨️ Command cheat-sheet

| Command | What it does |
| --- | --- |
| `xp` | Open the interactive menu |
| `xp status` | Show server status and every Psiphon instance |
| `xp locations` | List locations, mode, availability, ports, and configs |
| `sudo xp locations refresh` | Discover locations from Psiphon's signed lists |
| `sudo xp locations refresh --dry-run` | Preview a discovery scan without writing |
| `sudo xp locations auto on` / `off` | Enable / disable the daily availability timer |
| `xp locations auto status` | Show the availability timer |
| `sudo xp mode US hard` | Use hard mode for one location (restart to apply) |
| `sudo xp mode all normal` | Return every location to normal mode |
| `sudo xp beast US on` / `off` | Toggle fork-only beast mode for one location |
| `xp beast status` | Show beast mode for every location |
| `sudo xp start AUTO` | Start the automatic location |
| `sudo xp start US` | Start one country |
| `sudo xp start all` | Start every location |
| `sudo xp stop US` | Stop one location |
| `sudo xp stop all` | Stop every location |
| `sudo xp restart US` | Restart one location |
| `xp logs US` | Show the latest log lines for a location |
| `xp logs US -f` | Follow a location's log live |
| `sudo xp port US --socks 1201 --http 8201` | Change a location's ports |
| `xp config show` | Show the config base + outdated configs |
| `sudo xp config upgrade` | Upgrade configs in place (ports preserved) |
| `sudo xp config upgrade --dry-run` | Preview a config upgrade |
| `xp firewall` | Check local ports + UFW/firewalld |
| `xp ports` | Alias for `xp firewall` |
| `xp test` | Test all running locations |
| `xp test AUTO` | Test one location |
| `xp speed US` | Alias for `xp test US` |
| `sudo xp benchmark` | Rank the tunnels that are already running |
| `xp doctor` | Check prerequisites and install health |
| `sudo xp autostart on` / `off` | Enable / disable start-on-boot |
| `xp autostart status` | Show autostart status |
| `sudo xp unit enable US` | Run one location under its own systemd unit |
| `xp unit list` | Show per-location unit state |
| `sudo xp api start` | Install and start the HTTP API service |
| `xp api status` | Show API state, URL, and a test command |
| `xp api serve` | Run the API in the foreground (no systemd) |
| `sudo xp api stop` | Stop and remove the API service |
| `sudo xp update` | Update in place (keeps configs & running tunnels) |
| `xp update --check` | Verify the signed release manifest, install nothing |
| `sudo xp uninstall` | Remove xPsiphon (keeps configs & binary) |
| `sudo xp uninstall --purge` | Remove **everything**, including both cores |
| `xp version` | Show the installed version |

> 🔐 Actions that start/stop things or change the system need `sudo`. Read-only
> actions (`status`, `locations`, `logs`, `test`, `doctor`) do not.

## 🌍 Locations & ports

`AUTO` uses Psiphon's automatic server selection:

```text
AUTO SOCKS: 127.0.0.1:1080     AUTO HTTP: 127.0.0.1:8080
```

Each country runs on its own **unique, fixed** ports so they can all run
together:

```text
AT SOCKS 1081 / HTTP 8081     JP SOCKS 1095 / HTTP 8095
BE SOCKS 1082 / HTTP 8082     NL SOCKS 1096 / HTTP 8096
BG SOCKS 1083 / HTTP 8083     NO SOCKS 1097 / HTTP 8097
CA SOCKS 1084 / HTTP 8084     PL SOCKS 1098 / HTTP 8098
CH SOCKS 1085 / HTTP 8085     RO SOCKS 1099 / HTTP 8099
CZ SOCKS 1086 / HTTP 8086     SE SOCKS 1100 / HTTP 8100
DE SOCKS 1087 / HTTP 8087     US SOCKS 1101 / HTTP 8101
DK SOCKS 1088 / HTTP 8088     AU SOCKS 1102 / HTTP 8102
EE SOCKS 1089 / HTTP 8089     ES SOCKS 1103 / HTTP 8103
FI SOCKS 1090 / HTTP 8090     ID SOCKS 1104 / HTTP 8104
FR SOCKS 1091 / HTTP 8091     IE SOCKS 1105 / HTTP 8105
GB SOCKS 1092 / HTTP 8092     LT SOCKS 1106 / HTTP 8106
IN SOCKS 1093 / HTTP 8093     RS SOCKS 1107 / HTTP 8107
IT SOCKS 1094 / HTTP 8094     SG SOCKS 1108 / HTTP 8108
```

All 28 country configs plus `AUTO` are installed on purpose, including legacy
regions. A location scan reports the current set from the core; `BG` and `EE`
may show `unavailable` while their servers are absent. That does not remove
their configs. New regions discovered by a scan are added alongside them.

> 🔒 **Ports are stable across updates.** New locations always take the next free
> port instead of renumbering existing ones, so your firewall rules keep working.

## 🔎 Dynamic locations, availability & modes

The 29 seed configs (`AUTO` + 28 countries) are always installed, but Psiphon's
region list can change. Since 2.3.0 xPsiphon can ask the core for the current
list and add genuinely new locations without a public API or a hard-coded
country table:

```bash
sudo xp locations refresh              # scan and add new locations
sudo xp locations refresh --dry-run    # show what would be added
sudo xp locations refresh --if-stale   # skip if the last success is < 7 days old
xp locations                           # list with availability
```

The scan starts a short-lived core with a **fresh temporary data root** and the
local SOCKS/HTTP listeners disabled, so it cannot disturb a running tunnel. A
scan is accepted only when the core reports egress regions **and** a downloaded
remote server list. If it fails or is incomplete, the previous availability
cache is kept unchanged. The manager does not parse or trust individual server
entries; it reads the core's own notices.

Each existing config gets one of these availability values:

| Value | Meaning |
| --- | --- |
| `available` | The last completed scan advertised this region (or any region for `AUTO`). |
| `unavailable` | The last completed scan did **not** advertise it. |
| `unknown` | No completed scan yet. Run `sudo xp locations refresh`. |

> Availability means "the signed server list advertises this egress region".
> It is not a live reachability test. Use `xp test CODE` after starting a
> location to prove that traffic actually flows.

Newly discovered locations are written with **autostart off** and are never
started automatically. Existing ports are never renumbered: a new location gets
the lowest free SOCKS/HTTP pair (SOCKS starts at `1081`, HTTP is SOCKS + 7000).
Start a new location when you want it, which marks it active:

```bash
sudo xp start DE
```

See [docs/dynamic-locations.md](docs/dynamic-locations.md) for the probe rules,
cache format, API, and troubleshooting.

### Refresh timer

```bash
sudo xp locations auto on      # daily scan + 6h random delay, persistent
xp locations auto status
sudo xp locations auto off
```

The timer runs `locations refresh --if-stale --quiet`, so it does at most one
successful scan per 7 days. The installer's `--enable-autostart` flag enables
both the boot service and this timer; `sudo xp autostart on` only manages the
boot service, so enable the timer separately if you want it.

### Normal and hard mode

Every location defaults to **normal** mode, using the official Psiphon core.
Hard mode is opt-in and per location:

```bash
sudo xp mode US hard
sudo xp mode US normal
sudo xp mode all normal
```

Hard mode restricts the tunnel to the fork's CDN-fronted OSSH protocols
(`FRONTED-MEEK-CDN-OSSH`, `FRONTED-MEEK-CDN-HTTP-OSSH`, and
`FRONTED-MEEK-CDN-QUIC-OSSH`) and adds static Fastly/Akamai fronting routes.
The base config is never modified; a private runtime config is written under
`/run/xpsiphon/` for each hard-mode process. A running location must be
restarted to apply a mode change. See [docs/hard-mode.md](docs/hard-mode.md)
for the exact requirements and limits.

The hard core is a **third-party GPLv3 fork**, not the official Psiphon build,
and it is not downloaded by xPsiphon. Install it locally with the bootstrap
installer (the path must be readable by root):

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IzumiRain/xPsiphon/main/install.sh) \
  --hard-core /root/psiphon-tunnel-core-hard \
  --hard-core-sha256 <sha256-of-the-binary>
```

`--hard-core-sha256` is optional but strongly recommended. Without the flag,
normal mode still works and only hard-mode locations are unavailable.

### Beast mode (aggressive establishment)

Beast mode is a per-location toggle on top of normal **or** hard mode. It uses
the fork's `AggressiveEstablishment` option, which dials one candidate per
protocol at the same time instead of trying them one by one, so a tunnel comes
up faster on aggressive networks. It is fork-only and costs more CPU and RAM
while connecting:

```bash
sudo xp beast US on
sudo xp beast US off
xp beast status            # show the matrix for every location
```

`hard + beast` keeps CDN fronting and adds aggressive establishment;
`normal + beast` uses every protocol aggressively. The base config is again
never modified. Beast processes get a slightly larger Go heap limit and are
capped at four scheduler threads, and a running location must be restarted to
apply the change.

## 🔧 Change a location's port

Each location's ports live in its own config file. If a default port is already
taken on your server (say something else uses `1092`), reassign it:

```bash
sudo xp port GB --socks 1201 --http 8201
sudo xp port GB --socks 1201          # change SOCKS only, keep HTTP
```

You can also do this from the panel with `p) Change location port`. xPsiphon
rejects ports that clash with another location or fall out of range. If the
location is running, restart it to apply the change:

```bash
sudo xp restart GB
```

## 🧩 Config base & upgrades

Every config xPsiphon generates carries the same bootstrap parameters as the
official Psiphon client:

- the production **propagation channel** and **sponsor** IDs, so the handshake
  looks like a normal Psiphon client;
- **four mirrored remote server-list endpoints**, plus four obfuscated list
  roots, with `OnlyAfterAttempts` fallbacks — one blocked host no longer stops
  server discovery;
- **`ServerEntrySignaturePublicKey`**, so downloaded server entries are checked
  with Ed25519 instead of being accepted unverified;
- upgrade downloading and feedback uploading disabled.

Configs from xPsiphon 2.1 and older lack the signature key, carry a placeholder
channel ID, and list a single S3 server list. New installs get the current base
automatically; existing installs can move over **without losing custom ports or
`EgressRegion`**:

```bash
xp config show                      # show the base and which configs differ
sudo xp config upgrade --dry-run    # preview the per-file changes
sudo xp config upgrade              # write them
sudo xp restart all                 # apply to running tunnels
```

Only the keys xPsiphon owns are rewritten. Ports, `EgressRegion`, and any key
you added yourself are preserved. A deprecated `RemoteServerListUrl` left in an
old config is harmless: the core ignores it once `RemoteServerListURLs` exists.

> ⚠️ `sudo xp update --force-configs` is different: it regenerates configs from
> scratch and **resets custom ports**. Use `config upgrade` to keep them.

## 📜 Logs

Every location writes its own log file:

```text
/var/log/xpsiphon/psiphon.AUTO.log
/var/log/xpsiphon/psiphon.US.log
```

View them:

```bash
xp logs AUTO       # last lines
xp logs US -f      # follow live (Ctrl-C to stop)
```

## 🧱 Firewall & open ports

Check which ports are listening and what your firewall allows:

```bash
xp firewall
```

It reports:

- whether each SOCKS/HTTP port is free or listening
- UFW status and matching allow rules
- firewalld status and matching allowed ports

## 📶 Ping & speed tests

Test running locations through their SOCKS proxy:

```bash
xp test           # test all running locations
xp test AUTO      # test one
xp speed US       # alias for: xp test US
```

Only **running** locations can be tested. A stopped one shows `not listening`.

Options:

```bash
xp test AUTO --no-speed
xp test US --timeout 30
xp test AUTO --url https://www.gstatic.com/generate_204
xp test AUTO --speed-url https://speed.cloudflare.com/__down?bytes=1048576
```

> ℹ️ The "ping" value is HTTPS request latency **through the proxy**, not ICMP
> ping.

### Smart AUTO benchmark

`benchmark` ranks the tunnels that are **already running** and tells you which
one is best right now. It only looks at live processes: it never starts a core
just to fill a table.

```bash
sudo xp benchmark                # every running location
sudo xp benchmark US DE --samples 3
xp auto benchmark --json         # same command, machine-readable
```

Each location is sampled `--samples` times (1–10, default 2). The score is the
median latency (`1000 / (1 + median_ms / 100)`) plus a small download-speed
bonus, and a location only wins when every sample succeeded, so a lucky single
fast answer cannot take first place. The result is a recommendation only: no
config, port, or firewall rule is changed for you.

## 🔁 Start on boot (autostart)

The boot service starts every location marked **active** (`Auto on`). All seed
locations start active; newly discovered locations start inactive, so a scan
cannot cause a surprise boot load. Manually starting a location marks it active.

```bash
sudo xp autostart on       # enable the boot service
sudo xp autostart off      # disable it
xp autostart status        # check it
systemctl status xpsiphon.service
```

For daily availability updates, enable the separate timer:

```bash
sudo xp locations auto on
xp locations auto status
```

The boot unit runs `start --autostart all`; it never starts a location whose
`Auto` column is `off`. Stopping a location does not change its active state.

### Independent per-location units (systemd)

The global service is one manager process. If you prefer systemd to supervise
each tunnel on its own — separate restart policy, logs under `journalctl`, and
per-location memory/CPU caps — install the `xpsiphon@.service` template:

```bash
sudo xp unit install            # write /etc/systemd/system/xpsiphon@.service
sudo xp unit enable US          # enable for boot and start now
sudo xp unit enable GB --no-start
xp unit list                    # per-location boot/service state
sudo xp unit restart US
sudo xp unit disable all        # back to manual control
sudo xp unit remove             # delete the template
```

Each instance runs `xpsiphon __run-location <LOC>` in the foreground, so
systemd owns the core process and can restart it after a crash
(`Restart=on-failure`, five attempts per five minutes). Defaults are
`Nice=10`, `CPUWeight=50`, `TasksMax=256`, `MemoryHigh=160M`, `MemoryMax=256M`,
all overridable before installing:

```bash
sudo XPSIPHON_UNIT_MEMORY_MAX=512M XPSIPHON_UNIT_MEMORY_HIGH=320M xp unit install
sudo XPSIPHON_UNIT_CPU_QUOTA=50% xp unit install
```

The two mechanisms never run the same location twice: `xp unit enable` refuses
while the global autostart is on, and `xp autostart on` refuses while any
per-location unit is enabled.

## 🔌 HTTP API

Everything the panel does is also available over a small JSON HTTP API, so you
can drive xPsiphon from a script, a dashboard, or another app. It uses only the
Python standard library — no extra dependencies.

### Start it

```bash
sudo xp api start          # install + start as a systemd service (recommended)
xp api status              # show state, URL, and the test command
sudo xp api restart        # restart the service
sudo xp api stop           # stop and remove the service
xp api serve               # run in the foreground (Ctrl-C to stop, no systemd)
```

By default the API listens on **`127.0.0.1:8900`** — loopback only, so it is not
reachable from the internet. Change that with `--host` / `--port`:

```bash
sudo xp api start --host 127.0.0.1 --port 9000
```

> ⚠️ Binding to a public address (`--host 0.0.0.0`) exposes the API to the
> network. Only do this together with a firewall rule limited to trusted IPs,
> and treat the token as a password.

### Authentication

Every request needs the token. It is generated on first use and stored in
`/etc/psiphon/api-token` with `0600` permissions. Send it as a header — there
is deliberately **no query-parameter form**, because a token in the URL is
world-readable in `/proc/<pid>/cmdline` and persists in shell history:

```bash
TOKEN=$(sudo cat /etc/psiphon/api-token)

curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8900/api/status
curl -s -H "X-Api-Token: $TOKEN"          http://127.0.0.1:8900/api/status
```

Requests without a valid token get `401`, and repeated failures from the same
address are throttled with `429`. Set `XPSIPHON_API_TOKEN` in the
environment to override the token file (useful for rotation without touching
disk) — the environment value always wins.

### Endpoints

| Method | Endpoint | What it does |
| --- | --- | --- |
| `GET` | `/` | List every endpoint |
| `GET` | `/api/version` | Version and update source |
| `GET` | `/api/status` | Full server + per-location status, including `location_scan` |
| `GET` | `/api/locations` | Locations with mode, active state, availability, ports, config paths |
| `GET` | `/api/logs/{LOC}?lines=100` | Tail one location's log (`lines` max 2000) |
| `GET` | `/api/autostart` | autostart state |
| `GET` | `/api/doctor` | Run the doctor checks |
| `POST` | `/api/start/{LOC\|all}` | Start locations |
| `POST` | `/api/stop/{LOC\|all}` | Stop locations |
| `POST` | `/api/restart/{LOC\|all}` | Restart locations |
| `POST` | `/api/test/{LOC\|all}?timeout=20&no_speed=1` | Latency / speed test through SOCKS |
| `POST` | `/api/autostart/{on\|off\|toggle}` | Change autostart |
| `POST` | `/api/port/{LOC}` | Change ports: `{"socks": 1201, "http": 8201}` |
| `POST` | `/api/locations/refresh?timeout=60&dry_run=0` | Scan and create new inactive locations; `409` if a scan is running |
| `POST` | `/api/mode/{LOC\|all}` | Set mode: `{"mode": "normal"}` or `{"mode": "hard"}` |

`/api/status` includes a `tunnel` object per location with `connected`,
`region`, `protocol`, and `error`, read from the running engine's notices. The
top-level `location_scan` object reports the cache age, regions, last success,
and last error. `/api/locations` also returns each location's `mode`,
`autostart`, and `available` fields.

`{LOC}` is a location code (`AUTO`, `US`, `DE`, …). Endpoints that change the
system (`start`, `stop`, `restart`, `autostart`, `port`, `locations/refresh`,
`mode`) need the service to run as root and return `403` otherwise. When you
install it with `sudo xp api start`, that is already the case.

### Example

```bash
TOKEN=$(sudo cat /etc/psiphon/api-token)
BASE=http://127.0.0.1:8900

# what is running right now?
curl -s -H "Authorization: Bearer $TOKEN" "$BASE/api/status" | python3 -m json.tool

# start every location
curl -s -X POST -H "Authorization: Bearer $TOKEN" "$BASE/api/start/all"

# move US to new ports
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"socks":1201,"http":8201}' \
  "$BASE/api/port/US"

# scan for locations and show availability
curl -s -X POST -H "Authorization: Bearer $TOKEN" "$BASE/api/locations/refresh?timeout=60"

# switch US to hard mode (restart it to apply)
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"mode":"hard"}' \
  "$BASE/api/mode/US"

# turn beast mode on for US
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"enabled":true}' \
  "$BASE/api/beast/US"

# last 50 log lines for AUTO
curl -s -H "Authorization: Bearer $TOKEN" "$BASE/api/logs/AUTO?lines=50"
```

Useful environment overrides for the API:

```bash
XPSIPHON_API_HOST=127.0.0.1        # bind address
XPSIPHON_API_PORT=8900             # port
XPSIPHON_API_TOKEN_FILE=/etc/psiphon/api-token
XPSIPHON_API_TOKEN=...             # token override (wins over the file)
```

## ⬆️ Update

Update an existing install to the latest version:

```bash
sudo xp update
```

**Updates are non-disruptive by design** — a running server keeps working:

- ✅ your existing configs are kept, **including custom ports**
- ✅ both core binaries are kept as-is (not re-downloaded)
- ✅ running tunnels are **not** stopped; autostart is **not** changed
- ✅ only **new seed configs** are added
- ✅ an already-enabled boot unit is migrated to active-only startup

Locations discovered by `xp locations refresh` are inactive and are never
started automatically. Start one when ready (this marks it active):

```bash
sudo xp start DE
```

> 🧩 Updates leave existing config files untouched, so an older config base stays
> behind. Adopt the current base in place — ports and `EgressRegion` are kept —
> with `sudo xp config upgrade`, then `sudo xp restart all` to apply it.

Optional, opt-in refreshes (these *can* be disruptive):

```bash
sudo xp update --force-psiphon    # re-download the pinned core (SHA-256 checked)
sudo xp update --force-configs    # overwrite configs (RESETS custom ports)
```

You can also update from the panel (`u) Update xPsiphon`) or by re-running the
one-line installer — it behaves the same safe way.

### Signed release manifest

`xp update` does not trust the branch head. It downloads `version.json`, verifies
its **Ed25519 signature** against the public key embedded in the manager, then
downloads the installer of that exact release tag and checks its SHA-256 before
running it. The installer verifies the manager's SHA-256 in turn. A tampered
mirror, a hijacked GitHub account, or a corrupted download therefore cannot
install code, and a manifest that offers an **older** version is refused unless
you pass `--allow-downgrade`.

```bash
xp update --check            # verify the manifest and report newer versions only
sudo xp update              # verify, then install the signed release
```

Verification needs `openssl`; without it `xp update` refuses to install rather
than skipping the check. Maintainers re-sign the manifest for every release with
`tools/sign_release.py`; only the public key (`keys/release-public.pem`) is
published.

> 📝 `xp update` follows the signed `version.json` published on `main`, which
> always points at the latest stable tag. See the
> [CHANGELOG](CHANGELOG.md) for what changed between versions.

## 🗑️ Uninstall

Remove xPsiphon with one command:

```bash
sudo xp uninstall
```

This stops all locations, disables and removes `xpsiphon.service`, the location
refresh timer, and the API service, removes the `xpsiphon` and `xp` commands,
and removes the runtime directories (`/run/xpsiphon`, `/var/log/xpsiphon`,
`/tmp/psiphon`). Your configs and both cores in `/etc/psiphon` are **kept** by
default.

Remove **everything**, including configs and both cores:

```bash
sudo xp uninstall --purge
```

Skip the confirmation prompt (for scripts):

```bash
sudo xp uninstall --yes
sudo xp uninstall --purge --yes
```

You can also uninstall from the panel (`x) Uninstall xPsiphon`).

<details>
<summary>Manual cleanup (if the <code>xp</code> command is already gone)</summary>

```bash
sudo systemctl disable --now xpsiphon.service 2>/dev/null || true
sudo rm -f /etc/systemd/system/xpsiphon.service
sudo systemctl daemon-reload 2>/dev/null || true
sudo rm -f /usr/local/bin/xpsiphon /usr/local/bin/xp
sudo rm -rf /run/xpsiphon /var/log/xpsiphon /tmp/psiphon
sudo rm -rf /etc/psiphon   # only if you also want to delete configs and the binary
```

</details>

## 🗂️ Paths

Default paths:

```text
Psiphon binary: /etc/psiphon/psiphon-tunnel-core-x86_64
Hard-mode core: /etc/psiphon/psiphon-tunnel-core-hard   (optional)
Configs:        /etc/psiphon/configs
Location state: /etc/psiphon/configs/state.json          (mode/active, 0600)
Region cache:   /tmp/psiphon/regions.json
Data roots:     /tmp/psiphon
Logs:           /var/log/xpsiphon
PID files:      /run/xpsiphon
Hard runtime:   /run/xpsiphon/psiphon.<CODE>.hard.config  (generated, 0600)
Systemd unit:   /etc/systemd/system/xpsiphon.service
Refresh units:  /etc/systemd/system/xpsiphon-locations.{service,timer}
API unit:       /etc/systemd/system/xpsiphon-api.service
API token:      /etc/psiphon/api-token
```

Runtime overrides (environment variables):

```bash
XPSIPHON_BIN=/path/to/psiphon-tunnel-core-x86_64
XPSIPHON_HARD_BIN=/path/to/psiphon-tunnel-core-hard
XPSIPHON_CONF_DIR=/path/to/configs
XPSIPHON_DATA_DIR=/path/to/data
XPSIPHON_LOG_DIR=/path/to/logs
XPSIPHON_RUN_DIR=/path/to/run
XPSIPHON_SERVICE_PATH=/etc/systemd/system/xpsiphon.service
XPSIPHON_API_SERVICE_PATH=/etc/systemd/system/xpsiphon-api.service
XPSIPHON_API_TOKEN_FILE=/etc/psiphon/api-token
```

Optional Go runtime tuning for the tunnel processes (**off by default**):

```bash
XPSIPHON_GOGC=50                 # GC target percentage (default: Go's own value)
XPSIPHON_GOMEMLIMIT=45MiB        # soft memory limit per tunnel process
```

These are opt-in on purpose. The Go runtime defaults are a safe baseline;
lowering `GOGC` or setting a tight `GOMEMLIMIT` trades **more CPU** for a smaller
resident set, which can hurt a small or single-core server. Set `XPSIPHON_*` in
the environment before starting, or add them to the systemd unit, then
`sudo xp restart all`. If set, they are also written into the autostart unit so
reboots behave the same as manual starts. An explicit `XPSIPHON_*` value always
wins over an inherited `GOGC`/`GOMEMLIMIT`.

Installer overrides:

```bash
XPSIPHON_INSTALL_PATH=/usr/local/bin/xpsiphon
XPSIPHON_SHORT_PATH=/usr/local/bin/xp
XPSIPHON_GITHUB_REPO=IzumiRain/xPsiphon
XPSIPHON_GITHUB_REF=main
```

## 🔐 Security model

xPsiphon runs **as root** (starting and stopping tunnels requires it), so the
security design is built around protecting that surface. The short version —
full details in [SECURITY.md](SECURITY.md):

- **The HTTP API is the only network-facing surface**, and it listens on
  `127.0.0.1` by default. Every request needs the token (headers only — the
  URL query form was deliberately removed because tokens in URLs are readable
  via `/proc/<pid>/cmdline`); repeated failures from one address are throttled
  with `429`.
- **The API token is a root-equivalent secret.** It is generated with 192 bits
  of entropy, stored `0600`, and comparing it is constant-time. Treat it like
  a password; rotate it by deleting the token file or setting
  `XPSIPHON_API_TOKEN`.
- **systemd sandboxing** is applied to every generated unit (`ProtectSystem=strict`,
  `NoNewPrivileges`, `MemoryDenyWriteExecute`, bounded `ReadWritePaths`), so a
  bug in the manager or the tunnel does not automatically mean the whole
  filesystem is writable. Tunnels still connect normally under the sandbox.
- **Runtime directories are validated** — the manager refuses to use a data
  directory that someone else pre-created in `/tmp` (a known local-attack
  pattern against root services).
- **The Psiphon core is pinned and checksum-verified.** The installer fetches
  a reviewed upstream revision (commit `196a723`) and refuses to install it
  unless the SHA-256 matches; it also checks that the file is an x86-64 ELF
  before executing it as root. A silently changed upstream file therefore
  cannot run. `--latest-psiphon` (or `XPSIPHON_PSIPHON_URL`) opts out
  deliberately. Generated configs additionally verify downloaded server entries
  with `ServerEntrySignaturePublicKey`.
- **The hard-mode core is separate and never downloaded automatically.** It is
  a third-party GPLv3 fork, installed only from a local path you pass to
  `--hard-core`, with an optional `--hard-core-sha256` check. Treat it as
  root-executed third-party software and review or build it yourself; normal
  mode does not use it. The manager never publishes or fetches it.
- **Location scans use an isolated, temporary data root.** The probe disables
  local proxy listeners, runs as root in a private directory under the data
  dir, is killed on every path, and leaves running tunnels untouched. Only the
  regions advertised by the core's signed lists are recorded; individual
  server entries are not parsed. `state.json` and the region cache are written
  atomically with owner-only permissions.

> 🔎 Found a security bug? See [Reporting a vulnerability](#-reporting-a-vulnerability)
> — please do not open a public issue.

## 🚨 Reporting a vulnerability

Please report security issues **privately**, via GitHub's
[private vulnerability reporting](https://github.com/IzumiRain/xPsiphon/security/advisories/new)
on this repository.

Please include: the affected version (`xp version`), the distribution, what
you did, what you expected, and — if possible — a minimal reproduction. You
will get an acknowledgement within a few days, and credit in the changelog
unless you prefer to stay anonymous.

Please **do not** open a public issue for anything you believe is
exploitable, and do not test against servers you do not own.

## 🩹 Troubleshooting

<details>
<summary><code>Psiphon binary not found</code></summary>

Run the bootstrap installer again:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IzumiRain/xPsiphon/main/install.sh)
```

</details>

<details>
<summary><code>not listening</code> in a speed test</summary>

Start the location first, then test it:

```bash
sudo xp start AUTO
xp test AUTO
```

</details>

<details>
<summary><code>hard Psiphon core not found</code></summary>

Normal mode is unaffected. Install the optional fork from a local path and give
the checksum when you have one:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IzumiRain/xPsiphon/main/install.sh) \
  --hard-core /root/psiphon-tunnel-core-hard \
  --hard-core-sha256 <sha256>
sudo xp mode US hard
sudo xp restart US
```

</details>

<details>
<summary>Location scan fails or stays incomplete</summary>

A scan needs the core plus a working route to the signed remote server list. A
failed scan keeps the previous cache and configs. Try a longer timeout once:

```bash
sudo xp locations refresh --timeout 90
xp locations
```

If it still fails, check `xp logs` for a location that is already running and
confirm the host can reach the Psiphon bootstrap endpoints. Availability is
not changed by a failed scan.

</details>

<details>
<summary>Why does a location show <code>unavailable</code>?</summary>

The last completed scan did not advertise that egress region. The config is
still valid and is kept. You can try starting it, but a fixed region with no
advertised server will usually fail to connect. `AUTO` is available whenever
any region is advertised.

</details>
<details>
<summary>Permission errors</summary>

Starting, stopping, restarting, and autostart need root:

```bash
sudo xp start AUTO
sudo xp stop all
```

</details>

<details>
<summary>Check overall health</summary>

```bash
xp doctor
xp status
xp locations
```

</details>

<details>
<summary>API returns <code>401</code> or <code>403</code></summary>

`401` means the token is missing or wrong — send it as shown in
[HTTP API](#-http-api). `403` means the endpoint needs root: install the API as
a service with `sudo xp api start`, or run `sudo xp api serve`.

To check it is up, and to read the token:

```bash
xp api status
sudo cat /etc/psiphon/api-token
```

</details>

<details>
<summary><code>Psiphon core checksum mismatch</code></summary>

The installer deletes the download and stops instead of installing a file it
cannot verify. Re-run the installer; repeated failures mean the download is
being corrupted or altered in transit, and the check should not be bypassed
lightly. Only if you accept that risk, install with `--latest-psiphon`
(upstream master, unpinned) or point `XPSIPHON_PSIPHON_URL` at a source you
trust (custom URLs are not checksum-verified).

</details>

<details>
<summary>Which config base am I on?</summary>

```bash
xp config show
```

If any location is listed as outdated, upgrade in place (custom ports and
`EgressRegion` are preserved) and restart:

```bash
sudo xp config upgrade
sudo xp restart all
```

</details>


## ✨ Features

- One-line install on a fresh Ubuntu server
- Multi-distribution installer (apt, dnf, yum, zypper, pacman, apk)
- Interactive terminal panel
- Short command alias: `xp`
- `AUTO` location on SOCKS `1080` / HTTP `8080`
- **28** seed country locations on unique ports, all kept during upgrades
- **Dynamic location discovery** from the core's signed lists, with `available` / `unavailable` reporting
- Per-location **normal** or **CDN-fronted hard** mode, plus fork-only **beast** (aggressive establishment)
- Optional daily availability refresh timer
- Bounded Go runtime per tunnel (`GOMAXPROCS`, soft `GOMEMLIMIT`) so many locations stay cheap
- Customizable per-location SOCKS/HTTP ports (CLI or panel)
- Start / stop / restart one location or all locations
- Full status view with server usage and per-process Psiphon CPU/RAM
- Live tunnel state: actual exit region, transport, and last error per location
- Production Psiphon bootstrap parameters (signature-verified server entries,
  four mirrored server-list endpoints)
- Separate log file per location
- Firewall / open-port checker for UFW and firewalld
- Per-location ping and download speed tests through SOCKS
- **Smart AUTO benchmark** that ranks the tunnels already running
- **Signed release manifest** (`version.json`, Ed25519) verified before every update
- Safe, non-disruptive in-place updates
- In-place config-base upgrades that preserve ports (`xp config upgrade`)
- Pinned Psiphon core download, verified with SHA-256
- Clean uninstall (with optional purge)
- Optional `systemd` autostart, either one global service or **independent per-location units**
- **JSON HTTP API** with token auth, for programmatic control
- **No Python package dependencies**
- Standard-library unit tests (`python3 -m unittest discover -s tests`)

## 🙌 Credits

- xPsiphon management panel — [IzumiRain](https://github.com/IzumiRain)
- Psiphon tunnel core binary — [Psiphon-Labs](https://github.com/Psiphon-Labs)
- Psiphon Linux reference project — [SpherionOS/PsiphonLinux](https://github.com/SpherionOS/PsiphonLinux)

## 💖 Donate

If xPsiphon is useful to you, donations are appreciated 🙏

| Network | Address |
| --- | --- |
| **TRC20** (Tron) | `TKBHWNoeygcaCK8N78e7dQX5Yco3WTb6ZN` |
| **BEP20** (BNB Smart Chain) | `0x0F982640a69D3B9FB944840D7DA8bECCfcF0bb9E` |
| **TON** | `UQAyLUyxew-eggwhxbzsAZZZ9ULM8MYOk-3IXFh7tNC33LNt` |

## 📄 License

[MIT](LICENSE) © IzumiRain

<div align="center">

<sub>

Made with ❤️ by <a href="https://github.com/IzumiRain">IzumiRain</a><br>

<a href="README.fa.md">فارسی</a> · <a href="CHANGELOG.md">Changelog</a>

</sub>
</div>
