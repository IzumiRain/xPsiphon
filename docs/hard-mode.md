# Hard mode (CDN-fronted OSSH)

Hard mode is an **opt-in, per-location** connection profile. It keeps the same
config, ports, and manager workflow but launches the location with a separate
`psiphon-tunnel-core` build that supports CDN domain fronting, and it restricts
the tunnel to the fork’s fronted OSSH protocols.

Normal mode is the default and is unaffected. A hard location never falls back
to normal mode silently: if the hard core or its overlay is unusable, start
fails with an error you can act on.

## Why a separate core

The official upstream `psiphon-tunnel-core` does not implement the hard-mode
fields used here. The manager therefore expects a locally installed fork — the
same family as the shirokhorshid Android client — and pins the configuration at
this revision in its constants:

```text
520f37c980df6909830ad541b42c305e648ed60d   # hard-core revision
```

That revision is also tagged `2026.10.14` in the fork. **xPsiphon does not
download, redistribute, or update this binary.** It is third-party GPLv3 code
and is a separate supply-chain decision from the official core.

## Install

Put the binary on the server and pass it to the bootstrap installer. The path
must be readable and executable by root:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IzumiRain/xPsiphon/main/install.sh) \
  --hard-core /root/psiphon-tunnel-core-hard \
  --hard-core-sha256 <sha256-of-the-binary>
```

`--hard-core-sha256` is optional but strongly recommended: the installer
refuses a mismatch and deletes the temporary copy. Both the ELF magic and the
x86-64 architecture are checked before installation. `--hard-core PATH` names
the source file; the default destination is
`/etc/psiphon/psiphon-tunnel-core-hard`. Set `XPSIPHON_HARD_BIN=/path` for a
different destination, and keep the same variable on the systemd unit.

## Per-location control

```bash
sudo xp mode US hard
sudo xp mode DE normal
sudo xp mode all normal
sudo xp restart US                 # apply the change to a running location
sudo xp start US
```

Mode is stored in `/etc/psiphon/configs/state.json` as `mode: "normal"` or
`"hard"`. The file is owner-only (`0600`) and written atomically. A location
that is not in the state file defaults to `normal` and active, preserving the
pre-2.3 behaviour.

Beast mode is a separate boolean in the same file (`beast: true|false`), so a
hard location can also be aggressive. See below.

Changing mode does **not** rewrite the operator config
`/etc/psiphon/configs/psiphon.<CODE>.config`. For a hard start, the manager
reads that file, applies an overlay, and writes a private runtime copy at:

```text
/run/xpsiphon/psiphon.<CODE>.hard.config      # 0600, removed on stop
/run/xpsiphon/psiphon.<CODE>.beast.config     # 0600, removed on stop
```

The name follows the selected modes: a hard or hard+beast location writes
`.hard.config`; a beast-only location writes `.beast.config`. Whichever file
is no longer used is deleted on the next start.

Stopping the location removes the runtime copy. Starting it again in normal mode
does not use the hard overlay or the hard binary.

## Beast mode on top of hard mode

`AggressiveEstablishment` is fork-only, so beast needs the same core as hard
mode. Enabling it on a hard location keeps CDN fronting and adds aggressive
establishment; enabling it on a normal location uses every protocol
aggressively. Both overlays are merged into one runtime file:

```bash
sudo xp beast US on
sudo xp beast US off
xp beast status
```

```json
{
  "AggressiveEstablishment": true,
  "ConnectionWorkerPoolSize": 30,
  "EmitDiagnosticNotices": true
}
```

Beast mode raises the Go heap soft limit from `128MiB` to `192MiB` because it
opens many candidates at once, and it restarts the location's candidates as
soon as one protocol answers. Restart the location to apply the change.

## What the overlay sets

```json
{
  "LimitTunnelProtocols": [
    "FRONTED-MEEK-CDN-OSSH",
    "FRONTED-MEEK-CDN-HTTP-OSSH",
    "FRONTED-MEEK-CDN-QUIC-OSSH"
  ],
  "DisableTactics": true,
  "FrontedMeekCDNScanUseBuiltInSpec": true,
  "FrontedMeekDialOverridesProbability": 1.0,
  "EmitDiagnosticNotices": true
}
```

It also supplies static `FrontedMeekDialOverrides` for Fastly and the Akamai
edges used by the Android client, with Chrome-83 TLS profiles and verification
names for the `fastly`/`akamaized` families. The CDN scan may discover newer
edges; the static entries remain a deterministic first-attempt fallback.

`EmitDiagnosticNotices` is required for the manager to report the actual region
and protocol in `xp status`. Without it, hard mode can establish a tunnel that
the manager cannot describe.

## Commands and API

```bash
xp locations                       # Mode and Auto columns
xp status                          # tunnel table for running locations
xp doctor                          # checks the hard core when any location is hard
xp logs US                         # core notices and errors
```

```bash
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"mode":"hard"}' \
  "http://127.0.0.1:8900/api/mode/US"
```

The API returns a warning when the hard core is missing, but it still records
the requested mode; the next start fails with the same explanation. The
endpoint requires a root-owned API service.

## Limitations

- **Not a guarantee of connectivity.** CDN fronting depends on the selected
  Fastly/Akamai edges and the fork’s scan. An unavailable edge can fail even
  when the region is advertised.
- **Third-party code runs as root.** Review or build the fork yourself. Pin its
  SHA-256 with the installer and treat an upgrade as a new trust decision.
  `xp update` keeps the installed hard binary and never replaces it.
- **Hard and normal locations can coexist.** Mode is per location, so one
  location failing to connect does not change another’s profile.
- **No automatic protocol fallback.** `LimitTunnelProtocols` excludes the
  normal protocols on purpose. To regain them, switch the location to
  `normal` and restart it.
- **The base config stays generic.** Do not add hard-only keys to the operator
  config: normal mode would receive them, and the official core may reject the
  file. Keep hard settings in the generated runtime config.

## Troubleshooting

```bash
xp doctor
xp logs US
xp locations
```

- `hard Psiphon core not found` — install the fork with `--hard-core`, or
  switch the location back to `normal`.
- `mode hard` shown but behavior unchanged — the location was already running;
  run `sudo xp restart US`.
- Tunnel connects but `xp status` shows no region — confirm
  `EmitDiagnosticNotices` is present in the generated runtime config; the
  manager adds it automatically.
- Installer rejects the SHA-256 — download the exact reviewed binary again; do
  not weaken the check.
