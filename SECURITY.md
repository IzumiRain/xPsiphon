# Security Policy

## Supported versions

Only the latest release receives security fixes.

| Version | Supported |
| --- | --- |
| 2.3.x | ✅ |
| < 2.3.0 | ❌ |

## Reporting a vulnerability

**Please do not open a public issue for a security problem.**

Report privately through GitHub's
[private vulnerability reporting](https://github.com/IzumiRain/xPsiphon/security/advisories/new)
on this repository.

Include:

- the affected version (`xp version`) and distribution (`cat /etc/os-release`);
- what you did and what happened;
- a minimal reproduction, if you have one;
- your assessment of impact, if you have one (we will verify independently).

You will receive an acknowledgement within a few days. Fixes are released as
soon as practical, and you will be credited in the changelog unless you prefer
to stay anonymous.

Please **do not** test against servers you do not own or have explicit
permission to test.

## Scope

### In scope

- `xpsiphon` — the manager, CLI, interactive panel and HTTP API (the only
  network-facing surface).
- `install.sh` — the bootstrap installer and the update path it drives.
- The generated `systemd` units (`xpsiphon.service`, `xpsiphon-api.service`,
  `xpsiphon-locations.service`, `xpsiphon-locations.timer`).
- The dynamic location probe in `xpsiphon` and the installer options that
  handle a locally supplied hard-mode core.

### Out of scope

- `psiphon-tunnel-core` itself — it is an upstream binary from
  [Psiphon-Labs](https://github.com/Psiphon-Labs); report issues there.
- The optional hard-mode core is a third-party GPLv3 fork of Psiphon. Its tunnel
  code, CDN-fronting choices, and protocol behaviour are outside this manager;
  report those to its authors. xPsiphon only installs a local file on request
  and launches it.
- The anonymity or censorship-resistance properties of Psiphon tunnels — that
  is the product's purpose, not a vulnerability in this manager.
- Attacks that require the operator to make choices the software warns about
  (for example binding the API to a public interface without a firewall).
- Social engineering of the server operator.

## Security model

Understanding this model is the fastest way to judge whether something is a
real vulnerability:

1. **Everything runs as root.** Starting/stopping tunnels requires root, so
   the manager, both systemd units and the tunnels themselves run with full
   privileges. The security design therefore focuses on (a) who can reach the
   manager, (b) what a local unprivileged user can do to it, and (c) limiting
   blast radius with systemd sandboxing.
2. **The HTTP API is the only network-facing surface.** It binds to
   `127.0.0.1` by default. Every request must present the API token as a
   header (`Authorization: Bearer <token>` or `X-Api-Token: <token>`); there
   is deliberately no query-parameter form. Comparison is constant-time, and
   repeated failures from one address are throttled (`429`).
3. **The API token is a root-equivalent secret.** It is 192 bits of CSPRNG
   entropy, stored at `/etc/psiphon/api-token` with `0600` permissions
   (created with the mode from the start, not chmod'ed after). Anyone with the
   token can start/stop tunnels and change ports as root.
4. **The update path is a supply-chain trust decision.** The bootstrap
   installer and `xp update` fetch code and the Psiphon core binary over TLS
   from GitHub, and execute them as root. Since 2.2.0 the core is pinned to a
   reviewed upstream commit and its SHA-256 is verified before installation;
   a mismatch deletes the download and aborts. The file is additionally checked
   to be an x86-64 ELF. The manager's own code is still fetched from the
   configured Git ref, so operators who want a frozen supply chain should set
   `XPSIPHON_GITHUB_REF` to a specific tag.
5. **Runtime directories are defended against local attacks.** The data root
   defaults to `/tmp/psiphon` (world-writable parent), so the manager refuses
   to use a runtime directory that is not owned by the current user or is
   group/world-writable — a pre-planted directory would otherwise redirect
   root-run tunnel writes into attacker-chosen locations.
6. **systemd sandboxing bounds the blast radius.** The manager and API units
   run with `NoNewPrivileges=true`, `ProtectSystem=strict`, `ProtectHome=true`,
   `MemoryDenyWriteExecute=true`, `RestrictSUIDSGID=true`, kernel-protection
   flags and a bounded `ReadWritePaths`. `PrivateTmp` is intentionally off so
   that tunnels started by systemd share the same data root as tunnels started
   from the CLI. The service unit's read-write paths cover only the config,
   data, log, and runtime directories needed by managed tunnels.
7. **The hard-mode core is a separate, opt-in trust boundary.** It is not the
   official Psiphon binary and is never downloaded by xPsiphon. The installer
   accepts a local path, checks the ELF architecture, and verifies an optional
   operator-supplied SHA-256 before installing it as root. Without that flag
   only normal mode is usable. The fork runs with the same privileges as the
   official core, so review or build it before use.
8. **Location discovery treats the core as the authority.** The probe reads
   only core notices, uses a fresh temporary data root with local SOCKS/HTTP
   listeners disabled, and records a result only after both egress regions and
   a downloaded signed server list are observed. A failed scan keeps the last
   successful cache. The manager does not parse or persist individual server
   entries. `state.json`, the availability cache, and hard runtime configs are
   written atomically with `0600`.

## Security testing

This project undergoes structured security reviews built on Google's
**[Mantis](https://github.com/google/mantis)** methodology (threat model →
plan → hunter pass → independent review → exploit reproduction → patch →
re-attack → calibrated report). The pass completed for 2.1.0 raised seven
findings — all reproduced where possible and all patched (see the `Security`
section of the [CHANGELOG](CHANGELOG.md)). The parts that can be exercised
without root or a live tunnel — runtime-directory ownership checks, atomic
config writes, and the API authentication rules — are covered by the
standard-library suite in `tests/` (restored in 2.2.0):

```bash
python3 -m unittest discover -s tests -v
```

The full report is kept out of the repository; ask the maintainer if you need
it.

## Known accepted risks

These are deliberate, documented tradeoffs rather than oversights:

1. **One-line install (`curl … | bash`)** executes network-fetched code as
   root, protected by TLS only. The installer script itself is not
   self-checksummed. If you require a frozen supply chain, download the
   installer at a pinned ref, review it, and run it locally (`--offline` is
   supported).
2. **The pinned core can lag upstream** — the installer uses a reviewed commit
   and verifies its SHA-256, which protects against silently changed upstream
   files but also means the pin must be updated deliberately. Running with
   `--latest-psiphon` (or `XPSIPHON_PSIPHON_URL`) bypasses the check and
   accepts whatever upstream serves; only do that if you trust that channel.
3. **Binding the API to a public interface** (`--host 0.0.0.0`) exposes the
   API to the network. The CLI warns about this; do it only with a firewall
   restricting the port to trusted IPs.
4. **The API unit can write the systemd unit and config directories**, because
   the API can manage autostart, modes, and location creation. The API token is
   therefore root-equivalent by design.
5. **The hard-mode core is third-party code executed as root.** xPsiphon does
   not audit or redistribute the fork and cannot verify that its CDN-fronting
   behaviour matches the official client. `--hard-core-sha256` pins the exact
   binary you reviewed; omit it only if you obtained the file over a channel
   you trust. Normal locations never execute it.
6. **Availability is an advertised-region signal, not a reachability test.**
   A region can be listed and still fail to connect. The cache influences only
   the `available`/`unavailable` label and never starts or stops a tunnel.

## Hardening checklist for operators

- Keep the API on `127.0.0.1` (the default). If you must expose it, allow only
  trusted IPs through the firewall.
- `chmod 600 /etc/psiphon/api-token` is enforced at creation; never copy the
  token into URLs or shell history.
- Keep the server updated (`sudo xp update`); security fixes land in releases.
- Install a hard core only from a local file you reviewed, and pass its SHA-256.
  Re-check it after an upgrade; `sudo xp update` never replaces it.
- If you enable the daily timer, review its logs with
  `journalctl -u xpsiphon-locations.service`; the scan runs as root and makes
  outbound connections to Psiphon bootstrap endpoints.
- Check the config base after an update with `xp config show`; if a location
  is listed as outdated, run `sudo xp config upgrade` (ports are preserved) to
  pick up signature-verified server entries.
- The server does not need any inbound ports open for the tunnels to work —
  all proxy listeners are loopback-only. Only open ports if you deliberately
  want LAN/VPN peers to reach your proxies, and restrict the sources.
- Prefer a dedicated, non-multi-tenant server: the mitigations above assume
  the only other actor on the box is you.
