"""Unit tests for xPsiphon (standard library only).

Run from the repository root:

    python3 -m unittest discover -s tests -v

On a Linux host the POSIX-only ownership/atomic-file checks run as well;
elsewhere they are skipped.
"""

from __future__ import annotations

import ast
import base64
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
LOADER = importlib.machinery.SourceFileLoader("xpsiphon_manager", str(ROOT / "xpsiphon"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
assert SPEC is not None
xp = importlib.util.module_from_spec(SPEC)
# dataclasses resolves annotations through sys.modules, so the module has to be
# registered before it executes.
sys.modules[LOADER.name] = xp
LOADER.exec_module(xp)


def installer_text() -> str:
    return (ROOT / "install.sh").read_text(encoding="utf-8")


def installer_public_key() -> str:
    text = installer_text()
    start = text.index("public_key = (") + len("public_key = ")
    end = text.index("\n)\n", start) + 3
    return ast.literal_eval(text[start:end])


def installer_base() -> dict:
    text = installer_text()
    start = text.index("base = {") + len("base = ")
    end = text.index("\n}\n", start) + 3
    body = text[start:end].replace(": public_key", ": " + repr(installer_public_key()))
    return ast.literal_eval(body)


def installer_locations() -> list[tuple[str, int, int]]:
    text = installer_text()
    start = text.index("locations = [") + len("locations = ")
    end = text.index("\n]\n", start) + 3
    return ast.literal_eval(text[start:end])


def make_paths(root: Path, **overrides: Path) -> "xp.Paths":
    values = dict(
        psiphon_bin=root / "psiphon-tunnel-core-x86_64",
        hard_bin=root / "psiphon-tunnel-core-hard",
        conf_dir=root / "configs",
        data_dir=root / "data",
        log_dir=root / "log",
        run_dir=root / "run",
        service_path=root / "xpsiphon.service",
        api_token_file=root / "api-token",
        api_service_path=root / "xpsiphon-api.service",
        command_path="/usr/local/bin/xpsiphon",
    )
    values.update(overrides)
    return xp.Paths(**values)


def write_notices(path: Path, *notices: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(notice) for notice in notices) + "\n", encoding="utf-8")

class InstallerBaseTests(unittest.TestCase):
    def test_installer_base_matches_manager(self) -> None:
        self.assertEqual(installer_base(), xp.CONFIG_BASE)

    def test_server_list_urls_are_base64_https(self) -> None:
        for key in ("RemoteServerListURLs", "ObfuscatedServerListRootURLs"):
            entries = xp.CONFIG_BASE[key]
            self.assertEqual(len(entries), 4, key)
            self.assertTrue(any(entry["OnlyAfterAttempts"] == 0 for entry in entries), key)
            for entry in entries:
                decoded = base64.b64decode(entry["URL"]).decode("ascii")
                self.assertTrue(decoded.startswith("https://"), decoded)

    def test_entry_signature_key_is_32_bytes(self) -> None:
        key = base64.b64decode(xp.CONFIG_BASE["ServerEntrySignaturePublicKey"])
        self.assertEqual(len(key), 32)

    def test_repo_configs_match_installer_ports(self) -> None:
        expected = [(code, socks, http) for code, socks, http in installer_locations()]
        actual = []
        for code, socks, http in expected:
            path = ROOT / "configs" / f"psiphon.{code}.config"
            self.assertTrue(path.exists(), path)
            data = json.loads(path.read_text(encoding="utf-8"))
            actual.append((code, data["LocalSocksProxyPort"], data["LocalHttpProxyPort"]))
            if code == "AUTO":
                self.assertNotIn("EgressRegion", data)
            else:
                self.assertEqual(data["EgressRegion"], code)
        self.assertEqual(actual, expected)

    def test_repo_configs_use_current_base(self) -> None:
        for path in sorted((ROOT / "configs").glob("psiphon.*.config")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(xp.config_changes(data), {}, path.name)

    def test_all_ports_are_unique(self) -> None:
        seen: dict[int, str] = {}
        for code, socks, http in installer_locations():
            for label, port in (("SOCKS", socks), ("HTTP", http)):
                self.assertNotIn(port, seen, f"{label} port {port} used twice")
                seen[port] = f"{code} {label}"


class ConfigUpgradeTests(unittest.TestCase):
    def legacy_config(self) -> dict:
        return {
            "PropagationChannelId": "FFFFFFFFFFFFFFFF",
            "SponsorId": "FFFFFFFFFFFFFFFF",
            "RemoteServerListUrl": "https://s3.amazonaws.com//psiphon/web/mjr4-p23r-puwl/server_list_compressed",
            "LocalSocksProxyPort": 1087,
            "LocalHttpProxyPort": 8087,
            "EgressRegion": "DE",
            "OperatorNote": "keep me",
        }

    def test_changes_only_touch_base_keys(self) -> None:
        changes = xp.config_changes(self.legacy_config())
        self.assertIn("PropagationChannelId", changes)
        self.assertIn("ServerEntrySignaturePublicKey", changes)
        for key in ("LocalSocksProxyPort", "LocalHttpProxyPort", "EgressRegion", "OperatorNote"):
            self.assertNotIn(key, changes)

    def test_upgrade_is_idempotent_and_preserves_ports(self) -> None:
        data = self.legacy_config()
        data.update(xp.config_changes(data))
        self.assertEqual(xp.config_changes(data), {})
        self.assertEqual(data["LocalSocksProxyPort"], 1087)
        self.assertEqual(data["LocalHttpProxyPort"], 8087)
        self.assertEqual(data["EgressRegion"], "DE")
        self.assertEqual(data["OperatorNote"], "keep me")
        self.assertIn("RemoteServerListURLs", data)

    def test_upgrade_command_updates_configs_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            target = paths.conf_dir / "psiphon.DE.config"
            target.write_text(json.dumps(self.legacy_config(), indent=2) + "\n", encoding="utf-8")
            with mock.patch.object(xp, "require_root", lambda *_: None), redirect_stdout(io.StringIO()):
                self.assertEqual(xp.command_config(paths, "upgrade"), 0)
            data = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(xp.config_changes(data), {})
            self.assertEqual(data["LocalSocksProxyPort"], 1087)

    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            target = paths.conf_dir / "psiphon.DE.config"
            original = json.dumps(self.legacy_config(), indent=2) + "\n"
            target.write_text(original, encoding="utf-8")
            with mock.patch.object(xp, "require_root", lambda *_: None), redirect_stdout(io.StringIO()):
                self.assertEqual(xp.command_config(paths, "upgrade", dry_run=True), 0)
            self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_write_json_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "psiphon.US.config"
            xp.write_json_config(target, {"a": 1})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"a": 1})
            self.assertEqual(target.read_text(encoding="utf-8"), '{\n  "a": 1\n}\n')

class TunnelStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "psiphon.US.log"

    def test_connected_state_reports_region_and_transport(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "ConnectingServer", "data": {"region": "DE", "protocol": "FRONTED-MEEK-OSSH"}},
            {"noticeType": "ConnectedServerRegion", "data": {"serverRegion": "JP"}},
            {"noticeType": "Tunnels", "data": {"count": 1}},
        )
        state = xp.tunnel_state_from_log(self.log)
        self.assertTrue(state["connected"])
        self.assertEqual(state["region"], "JP")
        self.assertEqual(state["protocol"], "FRONTED-MEEK-OSSH")
        self.assertIsNone(state["error"])

    def test_zero_tunnels_means_disconnected(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "Tunnels", "data": {"count": 1}},
            {"noticeType": "Tunnels", "data": {"count": 0}},
        )
        self.assertFalse(xp.tunnel_state_from_log(self.log)["connected"])

    def test_transient_error_does_not_drop_a_connected_tunnel(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "Tunnels", "data": {"count": 1}},
            {"noticeType": "Error", "data": {"message": "webRTC: mux: failed to read UDP packet"}},
        )
        state = xp.tunnel_state_from_log(self.log)
        self.assertTrue(state["connected"])
        self.assertIsNone(state["error"])

    def test_error_while_disconnected_is_reported(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "ConnectingServer", "data": {"region": "DE", "protocol": "SSH"}},
            {"noticeType": "Error", "data": {"message": "SocksProxyPortInUse"}},
        )
        state = xp.tunnel_state_from_log(self.log)
        self.assertFalse(state["connected"])
        self.assertEqual(state["error"], "SocksProxyPortInUse")

    def test_timeout_is_fatal_and_clears_the_previous_region(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "Tunnels", "data": {"count": 1}},
            {"noticeType": "ConnectedServerRegion", "data": {"serverRegion": "DE"}},
            {"noticeType": "EstablishTunnelTimeout", "data": {"timeout": "55s"}},
        )
        state = xp.tunnel_state_from_log(self.log)
        self.assertFalse(state["connected"])
        self.assertEqual(state["error"], "timed out after 55s")
        self.assertIsNone(state["region"])

    def test_new_run_resets_state_from_the_previous_run(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "Tunnels", "data": {"count": 1}},
            {"noticeType": "ConnectedServerRegion", "data": {"serverRegion": "JP"}},
            {"noticeType": "BuildInfo", "data": {"version": "0.0.0"}},
            {"noticeType": "ConnectingServer", "data": {"region": "DE", "protocol": "SSH"}},
        )
        state = xp.tunnel_state_from_log(self.log)
        self.assertFalse(state["connected"])
        self.assertIsNone(state["region"])
        self.assertEqual(state["protocol"], "SSH")

    def test_exiting_marks_the_tunnel_down(self) -> None:
        write_notices(
            self.log,
            {"noticeType": "Tunnels", "data": {"count": 1}},
            {"noticeType": "Exiting", "data": {}},
        )
        self.assertFalse(xp.tunnel_state_from_log(self.log)["connected"])

    def test_junk_and_partial_lines_are_ignored(self) -> None:
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.log.write_text(
            '{"noticeType": "Info", "data": {"message": "start"}\n'
            "not json at all\n"
            '{"noticeType": "Tunnels", "data": {"count": 1}}\n',
            encoding="utf-8",
        )
        self.assertTrue(xp.tunnel_state_from_log(self.log)["connected"])

    def test_missing_log_is_not_connected(self) -> None:
        self.assertFalse(xp.tunnel_state_from_log(self.log)["connected"])


class DiscoveryTests(unittest.TestCase):
    def write_config(self, conf_dir: Path, code: str, socks: int, http: int, egress: str | None = None) -> None:
        data = {"LocalSocksProxyPort": socks, "LocalHttpProxyPort": http}
        if egress:
            data["EgressRegion"] = egress
        (conf_dir / f"psiphon.{code}.config").write_text(json.dumps(data), encoding="utf-8")

    def test_auto_is_first_and_fields_are_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            self.write_config(paths.conf_dir, "US", 1101, 8101, "US")
            self.write_config(paths.conf_dir, "AUTO", 1080, 8080)
            self.write_config(paths.conf_dir, "de", 1087, 8087, "DE")
            locations = xp.discover_locations(paths)
            # Sorting is by file name, so an uppercase code sorts before a lowercase one.
            self.assertEqual([item.code for item in locations], ["AUTO", "US", "DE"])
            by_code = {item.code: item for item in locations}
            self.assertEqual(by_code["DE"].socks_port, "1087")
            self.assertEqual(by_code["DE"].name, "DE")

    def test_unknown_location_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            self.write_config(paths.conf_dir, "US", 1101, 8101, "US")
            with self.assertRaises(SystemExit) as caught:
                xp.resolve_locations(paths, "ZZ")
            self.assertIn("unknown location", str(caught.exception))

    def test_invalid_json_does_not_crash_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            (paths.conf_dir / "psiphon.US.config").write_text("{broken", encoding="utf-8")
            locations = xp.discover_locations(paths)
            self.assertEqual(len(locations), 1)
            self.assertEqual(locations[0].socks_port, "-")


class OutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.colors = xp.Color.enabled
        xp.Color.enabled = False
        self.addCleanup(setattr, xp.Color, "enabled", self.colors)

    def test_table_rows_are_aligned(self) -> None:
        rendered = xp.table(["Loc", "State"], [["AUTO", "running"], ["US", "stopped"]])
        widths = {len(line) for line in rendered.splitlines()}
        self.assertEqual(len(widths), 1, rendered)

    def test_config_summary_hides_url_lists(self) -> None:
        keys = [row[0] for row in xp.config_base_summary()]
        self.assertIn("ServerEntrySignaturePublicKey", keys)
        self.assertNotIn("RemoteServerListURLs", keys)
        self.assertNotIn("ObfuscatedServerListRootURLs", keys)


class CliTests(unittest.TestCase):
    def test_config_defaults_to_show(self) -> None:
        args = xp.build_parser().parse_args(["config"])
        self.assertEqual(args.action, "show")
        self.assertFalse(args.dry_run)

    def test_config_upgrade_dry_run(self) -> None:
        args = xp.build_parser().parse_args(["config", "upgrade", "--dry-run"])
        self.assertEqual(args.action, "upgrade")
        self.assertTrue(args.dry_run)


class LocationAvailabilityTests(unittest.TestCase):
    def test_unknown_until_first_completed_scan(self) -> None:
        self.assertEqual(xp.availability_for("US", {}), "unknown")
        self.assertEqual(xp.availability_for("US", {"regions": ["US"], "last_success": None}), "unknown")

    def test_available_and_unavailable_after_scan(self) -> None:
        cache = {"regions": ["DE", "US"], "last_success": 1.0}
        self.assertEqual(xp.availability_for("US", cache), "available")
        self.assertEqual(xp.availability_for("AUTO", cache), "available")
        self.assertEqual(xp.availability_for("BG", cache), "unavailable")

    def test_failed_scan_keeps_previous_availability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            xp.save_region_cache(paths, ["US"], 1.0)
            before = xp.load_region_cache(paths)
            xp.save_region_cache(paths, [], 2.0, "network down")
            after = xp.load_region_cache(paths)
            self.assertEqual(after["regions"], ["US"])
            self.assertEqual(after["last_success"], before["last_success"])
            self.assertEqual(after["last_error"], "network down")
            self.assertEqual(xp.availability_for("US", after), "available")


class RegionProbeTests(unittest.TestCase):
    def test_notice_parser_ignores_junk_and_collects_regions(self) -> None:
        text = "\n".join(
            [
                "not json",
                json.dumps({"noticeType": "AvailableEgressRegions", "data": {"regions": ["us", "DE", "AUTO", "x"]}}),
                json.dumps({"noticeType": "RemoteServerListResourceDownloaded", "data": {"bytes": 10}}),
                json.dumps({"noticeType": "CandidateServers", "data": {"count": 4}}),
                json.dumps({"noticeType": "CandidateServers", "data": {"count": 2}}),
            ]
        )
        regions, downloads, candidates = xp.parse_probe_notices(text)
        self.assertEqual(regions, ["DE", "US"])
        self.assertEqual(downloads, 1)
        self.assertEqual(candidates, 4)

    def test_incomplete_probe_is_not_complete(self) -> None:
        self.assertFalse(xp.RegionProbe(["US"], 0, 0, 1.0).complete)
        self.assertFalse(xp.RegionProbe([], 1, 0, 1.0).complete)
        self.assertTrue(xp.RegionProbe(["US"], 1, 0, 1.0).complete)


class RefreshLocationTests(unittest.TestCase):
    def write_config(self, directory: Path, code: str, socks: int, http: int) -> None:
        data = dict(xp.CONFIG_BASE)
        data["LocalSocksProxyPort"] = socks
        data["LocalHttpProxyPort"] = http
        if code != "AUTO":
            data["EgressRegion"] = code
        (directory / f"psiphon.{code}.config").write_text(json.dumps(data), encoding="utf-8")

    def test_refresh_creates_new_location_inactive_and_keeps_ports_stable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            self.write_config(paths.conf_dir, "AUTO", 1080, 8080)
            self.write_config(paths.conf_dir, "US", 1101, 8101)
            with mock.patch.object(xp, "probe_regions", return_value=xp.RegionProbe(["DE", "US"], 1, 5, 1.2)):
                result = xp.refresh_locations(paths)
            self.assertTrue(result.ok)
            self.assertEqual(result.created, ["DE"])
            self.assertTrue((paths.conf_dir / "psiphon.DE.config").exists())
            new_data = json.loads((paths.conf_dir / "psiphon.DE.config").read_text(encoding="utf-8"))
            self.assertEqual(new_data["LocalSocksProxyPort"], 1081)
            self.assertEqual(new_data["LocalHttpProxyPort"], 8081)
            self.assertEqual(xp.location_settings(paths, "DE"), ("normal", False))
            self.assertEqual(xp.location_settings(paths, "US"), ("normal", True))
            cache = xp.load_region_cache(paths)
            self.assertEqual(cache["regions"], ["DE", "US"])
            self.assertEqual(xp.availability_for("DE", cache), "available")

    def test_failed_refresh_does_not_create_or_clear_locations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            self.write_config(paths.conf_dir, "US", 1101, 8101)
            xp.save_region_cache(paths, ["US"], 1.0)
            with mock.patch.object(
                xp,
                "probe_regions",
                return_value=xp.RegionProbe(["DE"], 0, 0, 1.0, "server list was not downloaded"),
            ):
                result = xp.refresh_locations(paths)
            self.assertFalse(result.ok)
            self.assertEqual(result.created, [])
            self.assertFalse((paths.conf_dir / "psiphon.DE.config").exists())
            self.assertEqual(xp.load_region_cache(paths)["regions"], ["US"])

    def test_dry_run_allocates_distinct_ports_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            self.write_config(paths.conf_dir, "AUTO", 1080, 8080)
            with mock.patch.object(xp, "probe_regions", return_value=xp.RegionProbe(["DE", "FR"], 1, 5, 1.2)):
                result = xp.refresh_locations(paths, dry_run=True)
            self.assertTrue(result.ok)
            self.assertEqual(result.created, ["DE", "FR"])
            self.assertFalse((paths.conf_dir / "psiphon.DE.config").exists())
            self.assertFalse((paths.conf_dir / "psiphon.FR.config").exists())
            self.assertFalse(xp.location_state_path(paths).exists())
            self.assertFalse(xp.region_cache_path(paths).exists())
            self.assertTrue(all("SOCKS 1081" in message or "SOCKS 1082" in message for _, message in result.events if "would create" in message))

    def test_if_stale_skips_a_fresh_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            xp.save_region_cache(paths, ["US"], 1.0)
            with mock.patch.object(xp, "probe_regions", side_effect=AssertionError("must not probe")):
                result = xp.refresh_locations(paths, if_stale=True)
            self.assertTrue(result.ok)
            self.assertEqual(result.created, [])


class StartAutostartTests(unittest.TestCase):
    def test_service_start_only_uses_active_locations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            for code, socks, http in (("US", 1101, 8101), ("DE", 1087, 8087)):
                data = dict(xp.CONFIG_BASE)
                data.update({"LocalSocksProxyPort": socks, "LocalHttpProxyPort": http, "EgressRegion": code})
                (paths.conf_dir / f"psiphon.{code}.config").write_text(json.dumps(data), encoding="utf-8")
            xp.update_location_settings(paths, "US", autostart=False)
            calls: list[str] = []
            def fake_start(paths_arg: xp.Paths, location: xp.Location) -> tuple[bool, str]:
                calls.append(location.code)
                return True, f"{location.code}: started"
            with mock.patch.object(xp, "require_root"), mock.patch.object(xp, "start_location", side_effect=fake_start):
                xp.command_start(paths, "all", autostart_only=True)
            self.assertEqual(calls, ["DE"])

    def test_failed_manual_start_does_not_mark_location_active(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            data = dict(xp.CONFIG_BASE)
            data.update({"LocalSocksProxyPort": 1101, "LocalHttpProxyPort": 8101, "EgressRegion": "US"})
            (paths.conf_dir / "psiphon.US.config").write_text(json.dumps(data), encoding="utf-8")
            xp.update_location_settings(paths, "US", autostart=False)
            with mock.patch.object(xp, "require_root"), mock.patch.object(xp, "start_location", return_value=(False, "failed")):
                xp.command_start(paths, "US")
            self.assertEqual(xp.location_settings(paths, "US"), ("normal", False))

    def test_manual_start_marks_location_active(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.conf_dir.mkdir(parents=True)
            data = dict(xp.CONFIG_BASE)
            data.update({"LocalSocksProxyPort": 1101, "LocalHttpProxyPort": 8101, "EgressRegion": "US"})
            (paths.conf_dir / "psiphon.US.config").write_text(json.dumps(data), encoding="utf-8")
            xp.update_location_settings(paths, "US", autostart=False)
            with mock.patch.object(xp, "require_root"), mock.patch.object(xp, "start_location", return_value=(True, "started")):
                xp.command_start(paths, "US")
            self.assertEqual(xp.location_settings(paths, "US"), ("normal", True))


class HardModeTests(unittest.TestCase):
    def write_config(self, paths: xp.Paths) -> xp.Location:
        paths.conf_dir.mkdir(parents=True)
        data = dict(xp.CONFIG_BASE)
        data.update({"LocalSocksProxyPort": 1101, "LocalHttpProxyPort": 8101, "EgressRegion": "US"})
        path = paths.conf_dir / "psiphon.US.config"
        path.write_text(json.dumps(data), encoding="utf-8")
        return xp.Location("US", "US", path, "1101", "8101")

    def test_hard_runtime_config_adds_fork_keys_without_touching_base(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            original = location.config_path.read_text(encoding="utf-8")
            runtime = xp.write_hard_runtime_config(paths, location)
            data = json.loads(runtime.read_text(encoding="utf-8"))
            self.assertEqual(location.config_path.read_text(encoding="utf-8"), original)
            self.assertNotIn("LimitTunnelProtocols", json.loads(original))
            self.assertEqual(data["LimitTunnelProtocols"], xp.HARD_CDN_PROTOCOLS)
            self.assertTrue(data["DisableTactics"])
            self.assertTrue(data["FrontedMeekCDNScanUseBuiltInSpec"])
            self.assertEqual(data["FrontedMeekDialOverridesProbability"], 1.0)
            self.assertTrue(data["EmitDiagnosticNotices"])
            self.assertEqual(len(data["FrontedMeekDialOverrides"]), 2 + len(xp.HARD_EDGE_IPS))
            edge = data["FrontedMeekDialOverrides"][-1]
            self.assertIn("a.akamaihd.net", edge["VerifyServerNames"])

    def test_hard_process_is_recognized_by_runtime_config_and_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            runtime = xp.write_hard_runtime_config(paths, location)
            cmdline = f"{paths.hard_bin} -config {runtime} -dataRootDirectory /tmp/x"
            with mock.patch.object(xp, "read_proc_cmdline", return_value=cmdline):
                self.assertTrue(xp.pid_matches_location(123, paths, location))

    def test_service_and_timer_units_use_new_entrypoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            service = xp.service_unit(paths)
            self.assertIn("start --autostart all", service)
            self.assertIn("XPSIPHON_HARD_BIN", service)
            self.assertIn(str(paths.conf_dir), service)
            locations_service = xp.locations_service_unit(paths)
            self.assertIn("locations refresh --if-stale --quiet", locations_service)
            self.assertIn("Persistent=true", xp.locations_timer_unit())
            api_service = xp.api_service_unit(paths, "127.0.0.1", 8900)
            self.assertIn("XPSIPHON_HARD_BIN", api_service)
            writable = next(line for line in api_service.splitlines() if line.startswith("ReadWritePaths="))
            self.assertIn(str(paths.conf_dir), writable)

    def test_refresh_claim_rejects_concurrent_work(self) -> None:
        self.assertTrue(xp._claim_refresh())
        try:
            self.assertFalse(xp._claim_refresh())
        finally:
            xp._release_refresh_claim()


class BeastModeTests(unittest.TestCase):
    def write_config(self, paths: xp.Paths) -> xp.Location:
        paths.conf_dir.mkdir(parents=True)
        data = dict(xp.CONFIG_BASE)
        data.update({"LocalSocksProxyPort": 1102, "LocalHttpProxyPort": 8102, "EgressRegion": "US"})
        path = paths.conf_dir / "psiphon.US.config"
        path.write_text(json.dumps(data), encoding="utf-8")
        return xp.Location("US", "US", path, "1102", "8102")

    def test_beast_overlay_is_fork_only_aggressive_establishment(self) -> None:
        overlay = xp.beast_config_overlay()
        self.assertTrue(overlay["AggressiveEstablishment"])
        self.assertGreaterEqual(overlay["ConnectionWorkerPoolSize"], 30)
        self.assertTrue(overlay["EmitDiagnosticNotices"])

    def test_beast_alone_keeps_every_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            runtime = xp.write_runtime_config(paths, location, hard=False, beast=True)
            self.assertEqual(runtime, xp.beast_runtime_config(paths, location))
            data = json.loads(runtime.read_text(encoding="utf-8"))
            self.assertNotIn("LimitTunnelProtocols", data)
            self.assertTrue(data["AggressiveEstablishment"])
            self.assertFalse(xp.hard_runtime_config(paths, location).exists())

    def test_hard_plus_beast_combines_both_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            original = location.config_path.read_text(encoding="utf-8")
            runtime = xp.write_runtime_config(paths, location, hard=True, beast=True)
            data = json.loads(runtime.read_text(encoding="utf-8"))
            self.assertEqual(location.config_path.read_text(encoding="utf-8"), original)
            self.assertEqual(data["LimitTunnelProtocols"], xp.HARD_CDN_PROTOCOLS)
            self.assertTrue(data["AggressiveEstablishment"])
            # Switching back to plain hard mode must not leave a stale beast file.
            self.assertFalse(xp.beast_runtime_config(paths, location).exists())

    def test_disabling_both_modes_returns_to_the_base_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            paths.run_dir.mkdir(parents=True, exist_ok=True)
            xp.write_runtime_config(paths, location, hard=True, beast=True)
            self.assertEqual(
                xp.write_runtime_config(paths, location, hard=False, beast=False),
                location.config_path,
            )
            self.assertFalse(xp.hard_runtime_config(paths, location).exists())
            self.assertFalse(xp.beast_runtime_config(paths, location).exists())

    def test_beast_process_is_recognized_by_its_runtime_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            location = self.write_config(paths)
            runtime = xp.write_runtime_config(paths, location, hard=False, beast=True)
            cmdline = f"{paths.hard_bin} -config {runtime} -dataRootDirectory /tmp/x"
            with mock.patch.object(xp, "read_proc_cmdline", return_value=cmdline):
                self.assertTrue(xp.pid_matches_location(123, paths, location))

    def test_state_migration_keeps_beast_off_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            self.assertFalse(xp.location_beast(paths, "US"))
            xp.update_location_settings(paths, "US", beast=True)
            self.assertTrue(xp.location_beast(paths, "US"))
            self.assertEqual(xp.location_options(paths, "US"), ("normal", True, True))
            state = json.loads(xp.location_state_path(paths).read_text(encoding="utf-8"))
            self.assertEqual(state["version"], 1)
            self.assertTrue(state["locations"]["US"]["beast"])

    def test_go_runtime_env_is_bounded_and_overridable(self) -> None:
        normal = xp.go_runtime_env(beast=False)
        beast = xp.go_runtime_env(beast=True)
        self.assertLessEqual(int(normal["GOMAXPROCS"]), 4)
        self.assertGreaterEqual(int(normal["GOMAXPROCS"]), 1)
        self.assertEqual(normal["GOMEMLIMIT"], "128MiB")
        self.assertEqual(beast["GOMEMLIMIT"], "192MiB")
        with mock.patch.dict(
            os.environ,
            {"XPSIPHON_GOMAXPROCS": "2", "XPSIPHON_GOMEMLIMIT": "96MiB", "XPSIPHON_GOGC": "50"},
        ):
            tuned = xp.go_runtime_env(beast=True)
        self.assertEqual(tuned, {"GOMAXPROCS": "2", "GOMEMLIMIT": "96MiB", "GOGC": "50"})


class PerLocationUnitTests(unittest.TestCase):
    def test_unit_template_supervises_one_location(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            unit = xp.per_location_unit_template(paths)
            self.assertIn('ExecStart="/usr/local/bin/xpsiphon" __run-location %i', unit)
            self.assertIn('ExecStopPost="/usr/local/bin/xpsiphon" __cleanup-location %i', unit)
            self.assertIn("Restart=on-failure", unit)
            self.assertIn("MemoryHigh=", unit)
            self.assertIn("MemoryMax=", unit)
            self.assertIn("CPUWeight=", unit)
            self.assertIn("WantedBy=multi-user.target", unit)
            # Each instance must be identified by its own location config dir.
            self.assertIn("XPSIPHON_CONF_DIR", unit)
            self.assertEqual(xp.per_location_unit_path(paths).name, "xpsiphon@.service")
            self.assertEqual(xp.per_location_unit("US"), "xpsiphon@US.service")

    def test_unit_memory_limits_are_validated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            with mock.patch.dict(os.environ, {"XPSIPHON_UNIT_MEMORY_MAX": "lots"}):
                with self.assertRaises(SystemExit):
                    xp.per_location_unit_template(paths)

    def test_global_service_forwards_go_tuning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            with mock.patch.dict(os.environ, {"XPSIPHON_GOMAXPROCS": "2"}):
                service = xp.service_unit(paths)
                instance = xp.per_location_unit_template(paths)
            self.assertIn('Environment="XPSIPHON_GOMAXPROCS=2"', service)
            self.assertIn('Environment="XPSIPHON_GOMAXPROCS=2"', instance)


class ReleaseManifestTests(unittest.TestCase):
    def manifest(self, **overrides: object) -> dict:
        manifest = {
            "schema": 1,
            "version": "2.4.0",
            "tag": "v2.4.0",
            "channel": "stable",
            "installer": {
                "url": "https://github.com/IzumiRain/xPsiphon/releases/download/v2.4.0/install.sh",
                "sha256": "a" * 64,
            },
            "manager": {"sha256": "b" * 64},
            "signature": {"algorithm": "ed25519", "key_id": "f6c4f60badc87480", "value": "AAAA"},
        }
        manifest.update(overrides)
        return manifest

    def test_signing_payload_is_deterministic_and_excludes_signature(self) -> None:
        manifest = self.manifest()
        payload = xp.release_signing_payload(manifest)
        self.assertNotIn(b"signature", payload)
        self.assertEqual(payload, xp.release_signing_payload(json.loads(json.dumps(manifest))))

    def test_unsigned_or_misdirected_manifests_are_rejected(self) -> None:
        cases = {
            "no signature": self.manifest(signature=None),
            "wrong algorithm": self.manifest(signature={"algorithm": "rsa", "value": "AAAA"}),
            "tag mismatch": self.manifest(tag="v9.9.9"),
            "unpinned installer": self.manifest(
                installer={"url": "https://example.com/install.sh", "sha256": "a" * 64}
            ),
            "http installer": self.manifest(
                installer={
                    "url": "http://github.com/IzumiRain/xPsiphon/releases/download/v2.4.0/install.sh",
                    "sha256": "a" * 64,
                }
            ),
            "bad hash": self.manifest(installer={"url": "https://example.com/v2.4.0/x", "sha256": "xyz"}),
            "bad schema": self.manifest(schema=99),
        }
        for name, manifest in cases.items():
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    xp.verify_release_manifest(manifest)

    def test_tampered_signature_is_rejected(self) -> None:
        if not shutil.which("openssl"):
            self.skipTest("OpenSSL is required for signature verification")
        with self.assertRaises(ValueError):
            xp.verify_release_manifest(self.manifest(), public_key=xp.RELEASE_PUBLIC_KEY)

    def test_embedded_public_key_matches_repository_copy(self) -> None:
        published = (ROOT / "keys" / "release-public.pem").read_text(encoding="utf-8")
        self.assertEqual(published.strip(), xp.RELEASE_PUBLIC_KEY.strip())
        self.assertIn("BEGIN PUBLIC KEY", published)

    def test_downgrade_is_refused(self) -> None:
        self.assertGreater(xp.version_tuple("2.10.0"), xp.version_tuple("2.9.0"))


class VersionConsistencyTests(unittest.TestCase):
    def test_versions_agree(self) -> None:
        installer = re.search(r'^VERSION="([0-9.]+)"', installer_text(), re.MULTILINE)
        self.assertIsNotNone(installer)
        self.assertEqual(installer.group(1), xp.VERSION)
        for name in ("README.md", "README.fa.md"):
            readme = (ROOT / name).read_text(encoding="utf-8")
            badge = re.search(r"version-([0-9]+\.[0-9]+\.[0-9]+)-", readme)
            self.assertIsNotNone(badge, name)
            self.assertEqual(badge.group(1), xp.VERSION, name)


class ApiAuthTests(unittest.TestCase):
    """The API accepts the token in headers only, never in the query string."""

    def make_handler(self, token: str = "s3cret-token") -> object:
        handler = object.__new__(xp.ApiRequestHandler)
        handler.token = token
        handler.headers = Message()
        handler.path = "/api/status"
        return handler

    def test_bearer_header_is_accepted(self) -> None:
        handler = self.make_handler()
        handler.headers["Authorization"] = "Bearer s3cret-token"
        self.assertTrue(handler.authorized())

    def test_x_api_token_header_is_accepted(self) -> None:
        handler = self.make_handler()
        handler.headers["X-Api-Token"] = "s3cret-token"
        self.assertTrue(handler.authorized())

    def test_query_string_token_is_rejected(self) -> None:
        handler = self.make_handler()
        handler.path = "/api/status?token=s3cret-token"
        self.assertFalse(handler.authorized())

    def test_wrong_or_missing_token_is_rejected(self) -> None:
        handler = self.make_handler()
        self.assertFalse(handler.authorized())
        handler.headers["Authorization"] = "Bearer wrong"
        self.assertFalse(handler.authorized())

    def test_disabled_when_no_token_is_configured(self) -> None:
        handler = self.make_handler(token="")
        handler.headers["Authorization"] = "Bearer anything"
        self.assertFalse(handler.authorized())


class AuthThrottleTests(unittest.TestCase):
    peer = "203.0.113.7"

    def setUp(self) -> None:
        xp.clear_auth_failures(self.peer)

    def tearDown(self) -> None:
        xp.clear_auth_failures(self.peer)

    def test_limit_trips_after_ten_failures_and_resets_after_success(self) -> None:
        for _ in range(xp.AUTH_FAILURE_LIMIT):
            self.assertFalse(xp.record_auth_failure(self.peer))
        self.assertTrue(xp.record_auth_failure(self.peer))
        xp.clear_auth_failures(self.peer)
        self.assertFalse(xp.record_auth_failure(self.peer))


@unittest.skipUnless(hasattr(os, "geteuid"), "POSIX ownership check")
class PosixSecurityTests(unittest.TestCase):
    def test_ensure_dirs_refuses_world_writable_data_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            paths.data_dir.mkdir()
            os.chmod(paths.data_dir, 0o777)
            with self.assertRaises(SystemExit):
                xp.ensure_dirs(paths)

    def test_ensure_dirs_creates_private_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = make_paths(Path(tmp))
            xp.ensure_dirs(paths)
            self.assertEqual(paths.data_dir.stat().st_mode & 0o777, 0o700)

    def test_write_json_config_is_world_readable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "psiphon.US.config"
            xp.write_json_config(target, {"a": 1})
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)


if __name__ == "__main__":
    unittest.main()