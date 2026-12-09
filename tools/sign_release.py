#!/usr/bin/env python3
"""Build and sign the xPsiphon release manifest (version.json).

The private key must stay outside the repository. The matching public key is
embedded in the xpsiphon manager, so a compromised GitHub account alone cannot
publish a release the installed managers will trust.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = 1
REPO = "IzumiRain/xPsiphon"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def signing_payload(manifest: dict) -> bytes:
    body = {key: value for key, value in manifest.items() if key != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def openssl(*args: str, input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(["openssl", *args], input=input_bytes, capture_output=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"openssl failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sign an xPsiphon release manifest")
    parser.add_argument("--version", required=True, help="release version, for example 2.4.0")
    parser.add_argument("--installer", required=True, type=Path, help="path to install.sh")
    parser.add_argument("--manager", required=True, type=Path, help="path to xpsiphon")
    parser.add_argument("--private-key", required=True, type=Path, help="Ed25519 private key outside the repo")
    parser.add_argument("--output", type=Path, default=Path("version.json"), help="manifest output path")
    parser.add_argument("--base-url", default=None, help="release download base URL")
    args = parser.parse_args(argv)

    version = args.version.strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version):
        raise SystemExit(f"invalid version: {version}")
    tag = f"v{version}"
    for path, label in ((args.installer, "installer"), (args.manager, "manager"), (args.private_key, "private key")):
        if not path.is_file():
            raise SystemExit(f"{label} not found: {path}")

    base_url = args.base_url or f"https://github.com/{REPO}/releases/download/{tag}"
    public_der = openssl("pkey", "-in", str(args.private_key), "-pubout", "-outform", "DER")
    key_id = hashlib.sha256(public_der).hexdigest()[:16]
    manifest = {
        "schema": SCHEMA,
        "version": version,
        "tag": tag,
        "channel": "stable",
        "released_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "installer": {
            "url": f"{base_url}/install.sh",
            "sha256": sha256_file(args.installer),
        },
        "manager": {"sha256": sha256_file(args.manager)},
    }

    payload = signing_payload(manifest)
    with tempfile.TemporaryDirectory(prefix="xpsiphon-sign-") as tmp:
        payload_path = Path(tmp) / "manifest.json"
        signature_path = Path(tmp) / "manifest.sig"
        payload_path.write_bytes(payload)
        subprocess.run(
            [
                "openssl",
                "pkeyutl",
                "-sign",
                "-inkey",
                str(args.private_key),
                "-rawin",
                "-in",
                str(payload_path),
                "-out",
                str(signature_path),
            ],
            check=True,
        )
        signature = base64.b64encode(signature_path.read_bytes()).decode("ascii")

    manifest["signature"] = {
        "algorithm": "ed25519",
        "key_id": key_id,
        "value": signature,
    }
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.chmod(args.output, 0o644)
    print(f"wrote {args.output} for {tag} (key {key_id})")
    print(f"installer sha256: {manifest['installer']['sha256']}")
    print(f"manager   sha256: {manifest['manager']['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
