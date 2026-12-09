# Dynamic locations and availability

xPsiphon 2.3.0 keeps every seed config (`AUTO` plus 28 countries) and adds a
way to discover regions that appear later. There is no public Psiphon region
API involved. The manager asks a short-lived `psiphon-tunnel-core` process for
the regions advertised by the signed server lists it downloads.

## What a scan does

`sudo xp locations refresh` performs one probe:

1. It creates a fresh, private data root under the configured data directory
   (`.probe.*`) and writes a temporary config there.
2. The probe config sets `DisableLocalSocksProxy` and `DisableLocalHTTPProxy`
   to `true`, so it cannot take a port from a running location. It does not
   modify, stop, or restart any existing tunnel.
3. It waits for two things in the core notices:
   - `AvailableEgressRegions`, which lists the advertised two-letter regions;
   - `RemoteServerListResourceDownloaded`, which proves the signed list was
     actually fetched.
4. A result is **complete** only when both are present. The probe is killed in
   a `finally` block and its temporary directory is removed.

If the scan fails or is incomplete, the previous cache and the previous
`available` / `unavailable` labels are preserved. Only a completed scan
replaces availability. The manager never parses or stores individual server
entries; it treats the core’s notices as the authority.

## Availability values

| Value | Meaning |
| --- | --- |
| `available` | The last completed scan advertised this region. `AUTO` is available when at least one region was advertised. |
| `unavailable` | The last completed scan did not advertise this region. |
| `unknown` | No completed scan has been recorded yet. |

Availability is not a live reachability test. A region can be advertised while
its servers are temporarily unreachable. Start the location and use
`xp test CODE` to check real traffic.

## Creating locations

A discovered region is written only when no config for it exists. New configs
are saved **inactive** (`autostart: false`) before the file is created, so a
crash or a reboot cannot start them unexpectedly. The scan never starts a
tunnel. Start one explicitly when you want it:

```bash
sudo xp start DE
```

That marks the location active. Existing port numbers are never changed. A new
location receives the lowest free SOCKS/HTTP pair, starting at SOCKS `1081`
with HTTP = SOCKS + 7000. If the pair is occupied, the manager tries the next
pair.

## Commands

```bash
xp locations                              # list mode, availability, ports, configs
sudo xp locations refresh                 # scan with the default 60s timeout
sudo xp locations refresh --dry-run       # show what would be added
sudo xp locations refresh --if-stale      # skip if the last success is < 7 days old
sudo xp locations refresh --timeout 90    # allow a slower network
sudo xp locations refresh --quiet         # suitable for cron or the timer
```

Within one API process, a second scan is rejected with `409 Conflict` rather
than queued. Separate CLI invocations are separate processes; do not run two
refreshes at the same time, because they would probe independently.

### Daily timer

```bash
sudo xp locations auto on       # install and enable the timer
xp locations auto status        # show whether the timer is enabled
sudo xp locations auto off      # disable and remove the units
```

The timer runs `locations refresh --if-stale --quiet` once a day with a
randomized delay of up to six hours. `--if-stale` means an existing successful
scan younger than seven days is left alone. `sudo xp autostart on` manages only
the boot service; enable this timer separately.

## API

Both endpoints require authentication and a root-owned API service:

```bash
# scan
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8900/api/locations/refresh?timeout=60"

# availability and per-location mode/active state
curl -s -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8900/api/locations"

# scan summary, including cache age and last error
curl -s -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8900/api/status"
```

`POST /api/locations/refresh` accepts `dry_run=1` and `timeout` (capped by the
API). A concurrent scan returns `409`, not a queued request.

## Files

```text
/tmp/psiphon/regions.json                 # last attempt, last success, regions, error
/etc/psiphon/configs/state.json           # per-location mode and active flag, 0600
/etc/psiphon/configs/psiphon.<CODE>.config
/etc/systemd/system/xpsiphon-locations.service
/etc/systemd/system/xpsiphon-locations.timer
```

The availability cache is written atomically with `0600`. It contains only
region codes and timestamps, not server entries or credentials.

## Troubleshooting

- **`unknown` everywhere:** run `sudo xp locations refresh` once. A failed scan
  does not invent availability.
- **Scan fails on a restricted network:** try `--timeout 90`. The probe needs a
  route to the Psiphon bootstrap endpoints, just like a normal tunnel.
- **A region is advertised but will not connect:** availability reflects the
  signed list, not reachability. Check `xp logs CODE`.
- **A new location starts on boot:** it should not. Verify `xp locations` shows
  `Auto off`; starting it manually sets `Auto on`.
- **Old configs should stay:** they do. `xp update` does not remove seed configs,
  and a scan only adds codes that are missing.
