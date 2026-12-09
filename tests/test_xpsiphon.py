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