#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import sys
from urllib.parse import urlparse

# Ensure external repos with protos (e.g. moosync) are in sys.path
for p in list(sys.path):
    for entry in os.listdir(p) if os.path.isdir(p) else []:
        if entry.startswith("moosync"):
            full_entry = os.path.join(p, entry)
            if full_entry not in sys.path:
                sys.path.insert(0, full_entry)

try:
    from core.types.protos import extensions_pb2
except ImportError:
    from moosync.core.types.protos import extensions_pb2


VALID_HASH_ALGORITHMS = {"sha256", "sha512", "md5"}
VALID_WEBVIEW_STORAGE = {"cookie", "local_storage", "indexed_db"}
VALID_ICON_EXTENSIONS = {".png", ".webp", ".jpg", ".jpeg"}
VALID_OS = {"linux", "windows", "macos", "android", "ios", "freebsd", "universal", ""}
VALID_ARCH = {"x86_64", "aarch64", "x86", "arm", "universal", ""}
REVERSE_DOMAIN_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")


def compute_sha256(file_path):
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def compute_binary_hashes(file_path):
    h_sha256 = hashlib.sha256()
    h_sha512 = hashlib.sha512()
    h_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h_sha256.update(chunk)
            h_sha512.update(chunk)
            h_md5.update(chunk)
    return {
        "sha256": h_sha256.hexdigest(),
        "sha512": h_sha512.hexdigest(),
        "md5": h_md5.hexdigest(),
    }


def normalize_directory(path_str):
    """Returns normalized directory of a path."""
    clean = path_str.replace("\\", "/").rstrip("/")
    if "/" in clean:
        return clean.rsplit("/", 1)[0]
    return clean


def is_path_covered(target_dir, allowed_paths):
    """
    Checks if target_dir is covered by any path in allowed_paths.
    Matches either source or target (guest) paths.
    """
    target_clean = target_dir.replace("\\", "/").rstrip("/")
    for p in allowed_paths:
        src = p.get("source", "").replace("\\", "/").rstrip("/")
        tgt = p.get("target", "").replace("\\", "/").rstrip("/")

        for base in [src, tgt]:
            if not base:
                continue
            if target_clean == base or target_clean.startswith(base + "/"):
                return True
    return False


def validate_webview_keys(webview_keys_data):
    validated = []
    seen = set()
    for item in webview_keys_data:
        storage = str(item.get("storage", "")).strip().lower()
        if storage not in VALID_WEBVIEW_STORAGE:
            raise ValueError(
                f"Invalid webview_keys storage '{storage}'. Allowed: {sorted(VALID_WEBVIEW_STORAGE)}"
            )
        origin = str(item.get("origin", "")).strip()
        if not origin or "*" in origin:
            raise ValueError(f"Invalid webview_keys origin '{origin}': wildcards are not allowed.")
        parsed = urlparse(origin)
        is_localhost = parsed.hostname in {"localhost", "127.0.0.1"}
        valid_scheme = parsed.scheme == "https" or (parsed.scheme == "http" and is_localhost)
        if not valid_scheme or not parsed.hostname:
            raise ValueError(
                f"Invalid webview_keys origin '{origin}': expected an exact https:// or localhost URL."
            )
        port_suffix = f":{parsed.port}" if parsed.port else ""
        normalized_origin = f"{parsed.scheme}://{parsed.hostname}{port_suffix}"

        key = str(item.get("key", "")).strip()
        if not key:
            raise ValueError(f"webview_keys entry for '{normalized_origin}' has an empty key.")

        justification = str(item.get("justification", "")).strip()
        if not justification:
            raise ValueError(
                f"webview_keys entry '{key}' on '{normalized_origin}' must provide a non-empty justification."
            )

        database = str(item.get("database", "")).strip()
        store = str(item.get("store", "")).strip()
        if storage == "indexed_db":
            if not database or not store:
                raise ValueError(
                    f"IndexedDB webview_keys entry '{key}' must specify both 'database' and 'store'."
                )
        elif database or store:
            raise ValueError(
                f"webview_keys entry '{key}' must not specify 'database' or 'store' for storage '{storage}'."
            )

        identity = (storage, normalized_origin, database, store, key)
        if identity in seen:
            raise ValueError(f"Duplicate webview_keys entry '{key}' on '{normalized_origin}'.")
        seen.add(identity)
        validated.append(
            {
                "storage": storage,
                "origin": normalized_origin,
                "key": key,
                "database": database,
                "store": store,
                "justification": justification,
            }
        )
    return validated


def main():
    parser = argparse.ArgumentParser(description="Generate manifest.pb")
    parser.add_argument("--out", required=True, help="Output manifest.pb path")
    parser.add_argument("--name", default="", help="Extension package name")
    parser.add_argument("--display-name", default="", help="Display name")
    parser.add_argument("--version", default="0.0.0", help="Version")
    parser.add_argument("--entry", default="", help="Entry wasm filename")
    parser.add_argument("--entry-path", default="", help="Path to entry wasm file for hashing")
    parser.add_argument("--icon", default="", help="Icon filename")
    parser.add_argument("--icon-path", default="", help="Path to icon file for hashing")
    parser.add_argument(
        "--extra-file",
        action="append",
        default=[],
        help="Additional bundled file path for hashing into file_hashes",
    )
    parser.add_argument("--author", default="", help="Author")
    parser.add_argument("--description", default="", help="Description")

    # JSON-based permission inputs
    parser.add_argument("--hosts-json", default="", help="JSON array of HostPermission")
    parser.add_argument("--paths-json", default="", help="JSON array of PathPermission")
    parser.add_argument("--binaries-json", default="", help="JSON array of BinaryPermission")
    parser.add_argument("--webview-keys-json", default="", help="JSON array of WebviewKeyPermission")
    parser.add_argument("--scopes-json", default="", help="JSON array of ScopePermission")

    # Legacy CLI arguments for fallback compatibility
    parser.add_argument("--allowed-host", action="append", default=[], help="Allowed host")
    parser.add_argument("--allowed-path", action="append", default=[], help="Allowed path pair host:guest")
    parser.add_argument("--binary", action="append", default=[], help="Allowed binary hash")
    parser.add_argument("--scope", action="append", default=[], help="Provider scope")
    parser.add_argument("--os", default="", help="Target OS (e.g. linux, windows, macos, android, universal)")
    parser.add_argument("--arch", default="", help="Target CPU arch (e.g. x86_64, aarch64, x86, arm, universal)")

    args = parser.parse_args()

    if not REVERSE_DOMAIN_RE.fullmatch(args.name):
        raise ValueError(
            f"Invalid package_name '{args.name}': must be a reverse-domain identifier like 'app.moosync.spotify'"
        )
    if args.os not in VALID_OS:
        raise ValueError(f"Invalid --os '{args.os}'. Allowed: {sorted(VALID_OS - {''})}")
    if args.arch not in VALID_ARCH:
        raise ValueError(f"Invalid --arch '{args.arch}'. Allowed: {sorted(VALID_ARCH - {''})}")

    m = extensions_pb2.ExtensionManifest()
    m.moosync_extension = True
    m.package_name = args.name
    m.display_name = args.display_name
    m.version = args.version
    m.extension_entry = args.entry
    build = m.builds.add()
    if args.os:
        build.os = args.os
    if args.arch:
        build.arch = args.arch
    if args.entry_path:
        build.file_hashes[os.path.basename(args.entry)] = compute_sha256(args.entry_path)
    if args.icon:
        icon_ext = os.path.splitext(args.icon.split("?", 1)[0].split("#", 1)[0])[1].lower()
        if icon_ext not in VALID_ICON_EXTENSIONS:
            raise ValueError(
                f"Unsupported icon format '{args.icon}': use one of {sorted(VALID_ICON_EXTENSIONS)}"
            )
        m.icon = args.icon
        if args.icon_path:
            build.file_hashes[os.path.basename(args.icon)] = compute_sha256(args.icon_path)
    for extra_path in args.extra_file:
        build.file_hashes[os.path.basename(extra_path)] = compute_sha256(extra_path)
    if args.author:
        m.author = args.author
    if args.description:
        m.description = args.description

    scope_map = {
        name.lower(): val
        for name, val in extensions_pb2.ExtensionProviderScope.items()
    }

    # Process Scopes
    scopes_data = json.loads(args.scopes_json) if args.scopes_json else []
    for s in args.scope:
        scopes_data.append({"scope": s, "justification": ""})

    for s_item in scopes_data:
        raw_scope = str(s_item.get("scope", "")).strip().lower()
        if raw_scope.startswith("provider_scopes."):
            raw_scope = raw_scope.split(".", 1)[1]
        if raw_scope not in scope_map:
            raise ValueError(f"Unknown provider scope: '{raw_scope}'. Valid: {list(scope_map.keys())}")

        sp = m.scopes.add()
        sp.scope = scope_map[raw_scope]
        sp.justification = s_item.get("justification", "").strip()

    # Process Allowed Paths
    paths_data = json.loads(args.paths_json) if args.paths_json else []
    for p_pair in args.allowed_path:
        if ":" in p_pair:
            k, v = p_pair.split(":", 1)
            paths_data.append({"source": k, "target": v, "justification": ""})

    # Process Allowed Hosts
    hosts_data = json.loads(args.hosts_json) if args.hosts_json else []
    for h in args.allowed_host:
        hosts_data.append({"host": h, "justification": ""})

    # Process Binaries
    binaries_data = json.loads(args.binaries_json) if args.binaries_json else []
    for b in args.binary:
        binaries_data.append({
            "name": b,
            "path": b,
            "hashes": {"sha256": b.strip().lower()},
            "justification": "",
        })

    # Process WebView key permissions
    webview_keys_data = (
        validate_webview_keys(json.loads(args.webview_keys_json))
        if args.webview_keys_json
        else []
    )

    extra_files_by_name = {os.path.basename(p): p for p in args.extra_file}

    # Validate Binaries & directory containment in allowed_paths
    for b_item in binaries_data:
        b_name = b_item.get("name") or b_item.get("path", "")
        b_path = b_item.get("path") or b_name
        if not b_path:
            raise ValueError("Binary must specify a valid name or path.")

        hashes = b_item.get("hashes", {})
        bundle_file = str(b_item.get("bundle_file", "")).strip()
        if bundle_file:
            if any(str(h).strip() for h in hashes.values()):
                raise ValueError(
                    f"Binary '{b_path}' cannot specify both 'bundle_file' and explicit hashes."
                )
            bundle_path = extra_files_by_name.get(bundle_file)
            if not bundle_path:
                raise ValueError(
                    f"Binary '{b_path}' references bundle_file '{bundle_file}', which was not found in bundled files."
                )
            b_item["valid_hashes"] = compute_binary_hashes(bundle_path)
        else:
            valid_hashes = {
                alg.lower(): h.strip().lower()
                for alg, h in hashes.items()
                if alg.lower() in VALID_HASH_ALGORITHMS and h.strip()
            }
            if not valid_hashes:
                raise ValueError(
                    f"Binary '{b_path}' must have at least one valid hash among {sorted(VALID_HASH_ALGORITHMS)}. Found: {hashes}"
                )
            b_item["valid_hashes"] = valid_hashes

        # Check binary directory presence in allowed_paths
        binary_dir = normalize_directory(b_path)
        if binary_dir and not is_path_covered(binary_dir, paths_data):
            raise ValueError(
                f"Binary '{b_path}' is located in directory '{binary_dir}', but this directory is not in allowed_paths! "
                f"You must add '{binary_dir}' to allowed_paths."
            )

    # Populate ManifestPermissions
    if hosts_data or paths_data or binaries_data or webview_keys_data:
        perms = extensions_pb2.ManifestPermissions()

        for h_item in hosts_data:
            host_val = h_item.get("host", "").strip()
            if not host_val:
                continue
            hp = perms.hosts.add()
            hp.host = host_val
            hp.justification = h_item.get("justification", "").strip()

        for p_item in paths_data:
            source_val = p_item.get("source", "").strip()
            target_val = p_item.get("target", "").strip()
            if not source_val or not target_val:
                continue
            pp = perms.paths.add()
            pp.source = source_val
            pp.target = target_val
            pp.justification = p_item.get("justification", "").strip()

        for b_item in binaries_data:
            b_path = b_item.get("path") or b_item.get("name", "")
            bp = perms.binaries.add()
            bp.name = b_path
            bp.justification = b_item.get("justification", "").strip()
            for alg, h in b_item["valid_hashes"].items():
                bp.hashes[alg] = h

        storage_enum_map = {
            "cookie": extensions_pb2.WEBVIEW_STORAGE_COOKIE,
            "local_storage": extensions_pb2.WEBVIEW_STORAGE_LOCAL_STORAGE,
            "indexed_db": extensions_pb2.WEBVIEW_STORAGE_INDEXED_DB,
        }
        for wk_item in webview_keys_data:
            wk = perms.webview_keys.add()
            wk.storage = storage_enum_map[wk_item["storage"]]
            wk.origin = wk_item["origin"]
            wk.key = wk_item["key"]
            wk.justification = wk_item["justification"]
            if wk_item["database"]:
                wk.database = wk_item["database"]
            if wk_item["store"]:
                wk.store = wk_item["store"]

        m.permissions.CopyFrom(perms)

    with open(args.out, "wb") as f:
        f.write(m.SerializeToString())


if __name__ == "__main__":
    main()
