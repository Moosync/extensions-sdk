#!/usr/bin/env python3
"""
Packages Moosync extension files into a .msxt zip archive and optionally signs
manifest.pb using GnuPG (OpenPGP detached ASCII-armored signature).
"""

import argparse
import os
import subprocess
import sys
import tempfile
import zipfile


def sign_manifest(manifest_path: str, key_path: str, out_asc_path: str) -> None:
    with tempfile.TemporaryDirectory(prefix="moosync_gnupg_") as gnupghome:
        os.chmod(gnupghome, 0o700)
        env = os.environ.copy()
        env["GNUPGHOME"] = gnupghome

        import_cmd = ["gpg", "--batch", "--yes", "--import", key_path]
        res = subprocess.run(import_cmd, env=env, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gpg --import failed:\n{res.stderr}\n{res.stdout}")

        sign_cmd = [
            "gpg",
            "--batch",
            "--yes",
            "--pinentry-mode",
            "loopback",
        ]
        passphrase = os.environ.get("MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE")
        if passphrase is not None:
            sign_cmd.extend(["--passphrase", passphrase])
        else:
            sign_cmd.extend(["--passphrase", ""])

        sign_cmd.extend([
            "--detach-sign",
            "--armor",
            "-o",
            out_asc_path,
            manifest_path,
        ])
        res = subprocess.run(sign_cmd, env=env, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gpg --detach-sign failed:\n{res.stderr}\n{res.stdout}")


def add_file_deterministic(zf: zipfile.ZipFile, src_path: str, arcname: str) -> None:
    info = zipfile.ZipInfo(filename=arcname, date_time=(2020, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    with open(src_path, "rb") as f:
        zf.writestr(info, f.read())


def resolve_signing_key_path(signing_key_arg: str, workdir: str) -> str:
    if signing_key_arg and os.path.isfile(signing_key_arg) and os.path.getsize(signing_key_arg) > 0:
        return signing_key_arg

    env_key = os.environ.get("MOOSYNC_EXT_SIGNING_KEY", "").strip()
    if not env_key:
        return ""
    if os.path.isfile(env_key) and os.path.getsize(env_key) > 0:
        return env_key

    key_path = os.path.join(workdir, "env_signing_key.asc")
    with open(key_path, "w", encoding="utf-8") as f:
        f.write(env_key)
        if not env_key.endswith("\n"):
            f.write("\n")
    return key_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Package and optionally GPG-sign a .msxt extension")
    parser.add_argument("--out", required=True, help="Output .msxt file path")
    parser.add_argument("--signing-key", default="", help="Optional OpenPGP private key file")
    parser.add_argument("files", nargs="+", help="Files to include in the .msxt archive")
    args = parser.parse_args()

    by_basename = {}
    for fpath in args.files:
        base = os.path.basename(fpath)
        by_basename[base] = fpath

    if "manifest.pb" not in by_basename:
        print("Error: manifest.pb is required in extension inputs", file=sys.stderr)
        sys.exit(1)

    with tempfile.TemporaryDirectory(prefix="moosync_pkg_") as workdir:
        key_path = resolve_signing_key_path(args.signing_key, workdir)
        if key_path:
            asc_path = os.path.join(workdir, "manifest.pb.asc")
            sign_manifest(by_basename["manifest.pb"], key_path, asc_path)
            by_basename["manifest.pb.asc"] = asc_path

        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with zipfile.ZipFile(args.out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname in sorted(by_basename.keys()):
                add_file_deterministic(zf, by_basename[arcname], arcname)


if __name__ == "__main__":
    main()
