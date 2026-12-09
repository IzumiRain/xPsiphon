# Changelog

All notable changes to **xPsiphon** are documented in this file.

[فارسی](CHANGELOG.fa.md) | English

---

## [2.4.0] — Unreleased

This release adds the fork-only **beast** mode, **independent per-location
systemd units**, a **smart AUTO benchmark**, and a **signed release manifest**
so `xp update` installs only code signed by the project key. Tunnel processes
now run with a bounded Go runtime, and process discovery is batched.

### Added

- **Beast mode (`AggressiveEstablishment`)** — `sudo xp beast US on|off`,
  `xp beast status`, and `POST /api/beast/{LOC|all}` toggle the fork's
  aggressive establishment on top of normal or hard mode. Each server entry
  gets one candidate per protocol instead of being dialed serially. The base
  config is never modified; hard + beast runtime configs are combined in one
  file under `/run/xpsiphon/`.
- **Independent per-location systemd units** — `sudo xp unit install` writes an
  `xpsiphon@.service` template; `xp unit enable|disable|start|stop|restart|
  status|list|remove` manage instances. Each instance runs
  `xpsiphon __run-location <LOC>` in the foreground so systemd owns the PID,
  restarts crashes (`Restart=on-failure`), and applies per-unit limits:
  `Nice=10`, `CPUWeight=50`, `TasksMax=256`, `MemoryHigh=160M`,
  `MemoryMax=256M`, and optional `CPUQuota` (all overridable via `XPSIPHON_UNIT_*`).
- **Smart AUTO benchmark** — `sudo xp benchmark` (alias `xp auto benchmark`)
  samples only already-running tunnels several times and ranks them by median
  latency plus a small speed bonus, with `--json` output. It never starts a
  core and never changes config, ports, or firewall rules.
- **Signed `version.json` updater** — `xp update` downloads the manifest,
  verifies its Ed25519 signature with the embedded public key
  (`keys/release-public.pem`), installs only the installer of that exact tag
  after checking its SHA-256, and refuses older versions without
  `--allow-downgrade`. `xp update --check` verifies without installing.
- **`tools/sign_release.py`** — maintenance tool that hashes `install.sh` and
  the manager and signs the manifest with a private key kept outside the repo.
- **`xp doctor`** now requires the fork core for beast locations too.

### Changed

- Every tunnel process gets `GOMAXPROCS=min(4, CPUs)` and a soft `GOMEMLIMIT`
  (`128MiB`, or `192MiB` in beast mode); overrides: `XPSIPHON_GOMAXPROCS`,
  `XPSIPHON_GOMEMLIMIT`, `XPSIPHON_GOGC`. Units forward these values.
- `xp status` and `/api/status` read `/proc` once for all locations instead of
  once per location, and `state.json` is parsed once per location.
- The installer verifies the manager's SHA-256 when
  `XPSIPHON_MANAGER_SHA256` is set, so a signed update is checked end to end.
- `xp unit enable` and `xp autostart on` refuse to run while the other
  mechanism is enabled, so a location is never started twice.

### Security

- Release trust now comes from the Ed25519 signature rather than the branch
  head: a hijacked account or mirror cannot install different code.

## [2.3.0] — 2026-12-20

This release makes the location list **dynamic** without removing any seed
config, reports per-location availability after a scan, and adds an opt-in
per-location **hard mode** with a CDN-fronting core. The boot service now starts
only locations explicitly marked active, and a systemd timer can refresh
availability daily.

### Added

- **Dynamic location discovery** — `sudo xp locations refresh` starts a
  short-lived core with a temporary data root and local proxies disabled, reads
  `AvailableEgressRegions` plus `RemoteServerListResourceDownloaded`, and
  creates configs only for regions not already present. All 29 seed configs
  (`AUTO` + 28 countries) are kept. New configs use the lowest free stable
  port pair and are saved inactive, so a scan never starts a tunnel. A failed
  or incomplete scan keeps the previous cache and availability.
- **Availability in the CLI, panel, doctor, and API** — `xp locations` and
  `xp status` show `available` / `unavailable` / `unknown`, plus each
  location's mode and active state. `/api/locations` exposes the same fields,
  and `/api/status` includes a `location_scan` object.
- **Per-location normal/hard mode** — `sudo xp mode US hard` (or `all`) writes
  `conf_dir/state.json` and starts the location with
  `psiphon-tunnel-core-hard` and a private runtime config. Hard mode limits
  protocols to the fork's CDN-fronted OSSH transports and adds static
  Fastly/Akamai routes. The base config is never rewritten. Restart is
  required to apply a mode change.
- **Installer options `--hard-core PATH` and `--hard-core-sha256 HASH`** — the
  fork is installed only from a local path, is checked as an ELF, and is
  optionally SHA-256 verified. It is never downloaded automatically.
- **Daily location timer** — `sudo xp locations auto on` installs
  `xpsiphon-locations.service`/`.timer`, running
  `locations refresh --if-stale --quiet` daily with a randomized delay.
  `--enable-autostart` enables both the boot service and this timer.
- **New API endpoints** — `POST /api/locations/refresh` (returns `409` while
  another scan runs) and `POST /api/mode/{LOC|all}`. A successful start or
  restart through the API marks the location active.

### Changed

- `xpsiphon.service` now runs `start --autostart all`. Seed locations remain
  active; newly discovered locations are inactive until started manually.
  `xp update` and a re-run of the installer migrate an already-enabled unit.
- A manual `xp start CODE` marks that location active. `stop` does not change
  the active state.
- The default scan timeout is 60 seconds; `--timeout`, `--dry-run`,
  `--if-stale`, and `--quiet` are available.
- Uninstall removes the location timer and, with `--purge`, both cores.

### Security

- The hard core is third-party GPLv3 software and is never fetched by
  xPsiphon; operators opt in with a local path and can pin its SHA-256.
- Location probes run as root in a private temporary directory under the data
  dir, bind no local proxies, are killed in a `finally` path, and do not parse
  individual server entries.
- `state.json`, the region cache, and hard runtime configs are written
  atomically as `0600`.

## [2.2.0] — 2026-12-09

This release rebuilds the generated **Psiphon bootstrap parameters** from the
real production client, adds an in-place **config upgrade**, and makes
`xp status` report each tunnel's actual exit region and transport. The Psiphon
core download is now pinned and checksum-verified.

### Added

- **`xp config show` and `sudo xp config upgrade`** — `show` prints the base and
  lists configs that differ from it; `upgrade` rewrites only the keys xPsiphon
  owns, preserving custom ports, `EgressRegion`, and operator-added keys.
  `--dry-run` previews the per-file changes. `xp doctor` now reports an
  outdated base as a failing check.
- **Production config base** — generated configs now carry the production
  `PropagationChannelId` and `SponsorId`, a `ServerEntrySignaturePublicKey`
  (Ed25519), `ClientVersion 189`, `UseIndistinguishableTLS`, and **four**
  remote server-list URLs plus **four** obfuscated list roots: one
  unconditional and three `OnlyAfterAttempts: 2` fallbacks, all base64-encoded
  as the core expects. Upgrade downloading and feedback uploading stay off.
- **Real tunnel state in `xp status` and `/api/status`** — a new Tunnels block
  (and a `tunnel` object per location in the API) reports what the engine
  actually established: the exit region from `ConnectedServerRegion`, the
  transport selected by `ConnectingServer`, and the last failure while no
  tunnel is up (`Error`, `Alert`, `EstablishTunnelTimeout`,
  `SocksProxyPortInUse`, `HttpProxyPortInUse`). The `BuildInfo` notice starts a
  fresh run in an appended log, and transient per-server errors do not mark a
  working tunnel down. The block only covers running locations.
- **Pinned Psiphon core** — the installer downloads a reviewed upstream commit
  (`196a723`) and refuses to install it unless the SHA-256 matches; the file is
  also checked to be an x86-64 ELF before it is executed as root.
  `--latest-psiphon` (or `XPSIPHON_PSIPHON_URL`) restores the previous
  "whatever upstream serves" behaviour for people who need it.
- **Restored `tests/`** — the suite lost with the old working copy is back as a
  standard-library unit suite: config discovery and ordering, the config base,
  in-place upgrades (idempotence, preserved ports), tunnel-notice parsing,
  header-only API authentication with its failed-auth throttle, table
  rendering, CLI parsing, version consistency between the script, the
  installer, and both READMEs, and drift between `configs/` and the installer.
  Run it with `python3 -m unittest discover -s tests -v` or
  `bash tests/run_all.sh`; POSIX ownership and atomic-write checks run on
  Linux.

### Changed

- `xp status` now shows the tunnel table only for running locations, keeping
  the output short when many configs are configured.
- Starting a location whose configured port is already taken reports the
  conflict and skips that location instead of launching a tunnel that cannot
  bind. `start all` keeps starting the rest and still exits 0, so the oneshot
  service unit is not marked failed by one busy port.
- Port changes and config upgrades write atomically (`mkstemp` + `fsync` +
  `os.replace`) as `0644`, so a crash cannot leave a truncated config.

### Fixed

- Tunnel-log parsing ignores junk lines and a truncated tail instead of
  crashing on a partially written notice.
- The 2.1.0 changelog listed `?token=` as an accepted API authentication
  method. It never was: the same release removed it, and the README,
  `SECURITY.md`, and the Persian changelog already documented headers only.

### Security

- The Psiphon core binary is verified against a pinned SHA-256, closing the
  "upstream publishes no checksums" gap left in 2.1.0. A mismatch deletes the
  download and aborts instead of executing it as root.
- Server entries are signature-checked with the production Ed25519 public key
  instead of being accepted unverified.

---
## [2.1.0] — 2026-09-11

This release adds a **JSON HTTP API** and **multi-distribution installer
support**, so xPsiphon runs on more than Ubuntu and can be controlled
programmatically. No new dependencies.

### Added

- **Multi-distribution installer support** — `install.sh` now detects the host
  package manager and installs prerequisites through it:
  - `apt-get` (Debian, Ubuntu, Linux Mint, Pop!_OS)
  - `dnf` (Fedora, RHEL 8+, AlmaLinux, Rocky Linux)
  - `yum` (CentOS 7)
  - `zypper` (openSUSE Leap / Tumbleweed)
  - `pacman` (Arch Linux, Manjaro — `python3` is mapped to `python`)
  - `apk` (Alpine Linux — installs `bash`, which this installer requires, and
    `procps` for a full process table)
- **Architecture validation** — the online install path fails early with a clear
  message on non-x86_64 systems, because the upstream Psiphon core binaries are
  x86_64 only.
- **SELinux labeling** — installed binaries are relabeled (`chcon -t bin_t`) on a
  best-effort basis, so execution is not blocked on RHEL / AlmaLinux / Rocky /
  Fedora in Enforcing mode.
- **`/proc` process-metrics fallback** — when `ps -o` is unavailable or does not
  support the requested format (minimal containers, BusyBox), CPU%, memory%,
  RSS and uptime are read from `/proc/<pid>` directly, so the status table stays
  populated instead of showing blank columns.
- **HTTP API** — a small JSON API over the same core functions the CLI and the
  panel use, built on the Python standard library only:
  - `GET /` (endpoint index), `/api/version`, `/api/status`, `/api/locations`,
    `/api/logs/{LOC}`, `/api/autostart`, `/api/doctor`
  - `POST /api/start/{LOC|all}`, `/api/stop/{LOC|all}`, `/api/restart/{LOC|all}`,
    `/api/test/{LOC|all}`, `/api/autostart/{on|off|toggle}`, `/api/port/{LOC}`
- **API authentication** — a token generated on first use and stored in
  `/etc/psiphon/api-token` with `0600` permissions. Accepted as
  `Authorization: Bearer` or `X-Api-Token` (headers only). Comparison is
  constant-time. `XPSIPHON_API_TOKEN` overrides the file.
- **API service management** — `xp api serve` (foreground) and
  `sudo xp api start|stop|restart|status` (systemd service
  `xpsiphon-api.service`), plus an `A) API server` entry in the panel. The API
  binds to `127.0.0.1:8900` by default (loopback only).
- Per-endpoint hardening: a 64 KiB request-body limit and clear `400`/`401`/
  `403`/`404`/`413` responses.
- **Old-python distros handled** — distributions whose `python3` package is
  still 3.6 (RHEL/AlmaLinux 8, openSUSE Leap 15, CentOS 7) used to install
  "successfully" and then leave a manager that crashes on import. The installer
  now verifies the interpreter against the real floor after installing, and on
  those families attempts a versioned one (`python39` on dnf/yum, `python311`
  on zypper), exposing it as `python3` in `/usr/local/bin` (with `hash -r` so
  the same shell does not keep the stale path).
- **`sudo xp ...` works on RHEL-family distros** — RHEL, AlmaLinux, Rocky and
  CentOS use a sudo `secure_path` without `/usr/local/bin`, so the documented
  commands failed there with "command not found". The installer now adds
  `/usr/bin/xpsiphon` and `/usr/bin/xp` aliases (and uninstall removes them).
- **Manager runs on the interpreter the installer picked** — on openSUSE Leap,
  sudo resolves `python3` to the old 3.6 even after the shim, so the installed
  manager now carries the resolved interpreter path in its shebang.
- **`uninstall --purge` removes the API token** — `/etc/psiphon/api-token` is a
  credential on disk and was left behind, which also kept `/etc/psiphon` alive
  after a purge. A non-purge uninstall now tells you it was kept.
- A test suite under `tests/` (installer branches, architecture gate, offline
  end-to-end install, process lifecycle, HTTP API), runnable with
  `bash tests/run_all.sh`. Verified end to end on real servers:
  openSUSE Leap 15.4, AlmaLinux 9 (SELinux Enforcing), Debian 12 and
  Ubuntu 22.04 — with live tunnels on the Netherlands servers (HTTP 204,
  ~100–280 ms, 1.4–2.4 MB/s through SOCKS).

### Changed

- `doctor` accepts **Python 3.8+** instead of 3.10+ — 3.8 is the version the
  code actually needs (`Path.unlink(missing_ok=)` is 3.8+), verified by running
  the manager's real code paths under 3.7, 3.8, 3.9, 3.10 and 3.12. This no
  longer reports a false failure on Debian 11 (3.9) or RHEL 9 / AlmaLinux 9
  (3.9), which ship Python 3.9 by default.
- `doctor` checks were extracted into `doctor_checks()` so the CLI and the API
  report the same result; `/api/doctor` ignores the systemd-only checks, which
  are not failures for a non-systemd install.
- `start_location` / `stop_location` / `restart_location` now return messages
  alongside their status, so both the CLI and the API can report what happened.
- The API and the supported distributions are documented in `README.md` and
  `README.fa.md`.

### Fixed

- `doctor` raised `NameError: name 'locations' is not defined` — a regression
  introduced while extracting `doctor_checks()`.
- The API request log wrote the token in plaintext when auth used `?token=`;
  the query value is now redacted.
- `locations_running` in `/api/status` counted processes rather than distinct
  running locations. It now counts locations, and `processes_running` was added
  for the per-process total.

### Security

A dedicated security pass (threat model → review → exploit reproduction →
patch → re-attack verification) found and fixed seven issues. Full details in
[SECURITY.md](SECURITY.md). Risk posture: **7.1 → 2.6**.

- **Removed the `?token=` query-parameter form of API authentication.** A
  token in the URL is world-readable through `/proc/<pid>/cmdline` for every
  local user, and persists in shell history. Header forms
  (`Authorization: Bearer`, `X-Api-Token`) are unaffected; query tokens now
  get `401`.
- **Added per-source throttling of failed API authentication.** More than 10
  failed attempts within 60 seconds from one address get `429`; a successful
  authentication clears the counter.
- **API token file is now created with `0600` from the start.** It was
  previously written with the default umask and only chmod'ed afterwards,
  leaving a world-readable window on multi-user hosts.
- **Runtime directories are validated before use.** The default data root
  (`/tmp/psiphon`) lives in a world-writable directory; a local user could
  pre-create it (or plant symlinks inside it) so that root-run tunnels write
  into attacker-chosen locations — reproduced in a container, with the tunnel
  datastore landing in `/etc` through an attacker symlink. The manager now
  refuses directories that are not owned by the current user or are
  group/world-writable, and creates the data root with `0700`.
- **systemd sandboxing for both units.** `NoNewPrivileges`,
  `ProtectSystem=strict`, `ProtectHome`, `MemoryDenyWriteExecute`,
  `RestrictSUIDSGID`, kernel-protection flags and a bounded `ReadWritePaths`
  are now written into `xpsiphon.service` and `xpsiphon-api.service`. Verified
  on a SELinux-Enforcing server that tunnels still start and connect under the
  sandbox (HTTP 204, 92 ms). `PrivateTmp` stays off so systemd-started tunnels
  share the same data root as CLI-started ones.
- **Download integrity baseline.** The Psiphon core binary is executed as
  root, so the installer now verifies a plausible size and the ELF header
  (magic + x86-64 machine type) before installing it. Upstream publishes no
  checksums; full pinning remains a documented tradeoff.
- **Atomic config writes.** Port changes write to a temp file and `os.replace`
  it, so a crash cannot leave a truncated config.

### Credits

- The **multi-distribution compatibility** work was proposed by
  [@mohammadaz2](https://github.com/mohammadaz2) in
  [PR #1](https://github.com/IzumiRain/xPsiphon/pull/1). The direction was
  adopted, but that patch was not merged as-is: it configured `GOGC=50` and
  `GOMEMLIMIT=45MiB` as mandatory defaults on every install without
  benchmarking, and its Alpine path could not actually run (the installer needs
  `bash`, which Alpine does not ship by default). The feature was reimplemented
  on top of the current code base, with `XPSIPHON_GOGC`/`XPSIPHON_GOMEMLIMIT`
  supported as explicit **opt-in** overrides rather than forced defaults.
  Thanks for the original idea and the push in this direction.

---

## [2.0.0] — 2026-07-07

A major update focused on **more locations**, **safe non-disruptive updates**,
and **easier maintenance**. Existing installs can upgrade without losing configs,
custom ports, or running tunnels.

### Added

- **7 new country locations** — `AU`, `ES`, `ID`, `IE`, `LT`, `RS`, `SG`.
  The full country list is now **28 egress regions** plus `AUTO`.
- **Customizable per-location ports** — change a location's SOCKS/HTTP port from
  the CLI (`sudo xp port US --socks 1201 --http 8201`) or from the panel
  (`p) Change location port`). Conflicting or out-of-range ports are rejected.
- **In-place update** — `sudo xp update` (and `u)` in the panel) updates
  xPsiphon **without disrupting a running setup**: existing configs and custom
  ports are kept, the core binary is not re-downloaded, running tunnels are not
  stopped, and only new location configs are added.
- **Uninstall** — `sudo xp uninstall` (and `x)` in the panel) cleanly removes
  the commands, the `systemd` service, and runtime directories. `--purge` also
  removes configs and the binary; `--yes` skips the confirmation prompt.
- **`version` command** — `xp version` prints the installed version, which is
  also shown in the panel header and in `xp doctor`.

### Changed

- Egress regions were **verified against the live Psiphon client** (the
  `AvailableEgressRegions` set reported by `psiphon-tunnel-core` on the same
  propagation channel these configs use), instead of relying on older
  third-party lists.
- Ports are now **frozen and stable across updates** — new locations always take
  the next free port instead of renumbering existing ones, so your firewall
  rules keep working after an update.

### Notes

- `BG` (Bulgaria) and `EE` (Estonia) are kept as **legacy** locations for
  backward compatibility, but were **not** in the current live region set. They
  are harmless if unused and can be deleted safely.
- `sudo xp update` fetches from GitHub `main`. Until this release is on `main`,
  existing users should update with the one-line installer (which is
  non-disruptive in the same way).

---

## [1.0.0] — 2026-06-24

First public release.

### Added

- One-line bootstrap installer for a fresh Ubuntu server: installs the Psiphon
  tunnel core, the `xpsiphon` manager, the short `xp` alias, and generated
  location configs.
- Dependency-free Python 3 management panel (interactive TUI).
- `AUTO` location plus 21 country locations, each on its own SOCKS/HTTP ports so
  multiple locations can run at the same time.
- Per-location processes, logs, PID files, and data directories.
- Full status view with server usage and per-process Psiphon CPU/RAM.
- Firewall / open-port checker for UFW and firewalld.
- Per-location latency and download speed tests through each SOCKS proxy.
- Optional `systemd` autostart at boot.
- English and Persian documentation.

[2.1.0]: https://github.com/IzumiRain/xPsiphon
[2.0.0]: https://github.com/IzumiRain/xPsiphon
[1.0.0]: https://github.com/IzumiRain/xPsiphon
