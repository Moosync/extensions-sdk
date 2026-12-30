---
title: Manifest, Permissions & Build Rules
description: Configure your extension's BUILD rule, package identity, bundled data files, provider scopes, and sandbox permissions.
---

Because extensions run inside a restricted WebAssembly sandbox, they cannot touch the network, filesystem, native processes, or browser storage unless your `BUILD` file explicitly requests permission. Understanding these build attributes early saves debugging time, because Bazel compiles them into `manifest.pb` and Moosync displays your justification strings to users before installation.

All four language rules (`rust_extension`, `go_extension`, `py_extension`, and `js_extension`) accept the exact same manifest and permission attributes.

## Identity, Assets, and Common Attributes

Every extension rule defines who the extension is and which extra files ship inside its `.msxt` archive:

```starlark title="my_extension/BUILD"
load("@extensions_sdk//:defs.bzl", "PROVIDER_SCOPES", "rust_extension")

rust_extension(
    name = "my_extension",
    srcs = glob(["src/**/*.rs"]),
    # Required: lowercase reverse-domain ID with 3+ segments (letters, digits, '_')
    package_name = "app.moosync.my_extension",
    display_name = "My Extension",
    # Bump semver on every release so registries detect updates
    version = "0.1.0",
    # Local raster image (.png, .webp, .jpg, .jpeg) or https:// URL; SVG is rejected
    icon = "assets/icon.png",
    # Extra files bundled into the .msxt archive and hashed into manifest.pb
    data = [":helper_assets"],
    # Runs wasm-opt to shrink and optimize the compiled .wasm module (default True)
    opt = True,
)
```

| Attribute | Purpose |
| :--- | :--- |
| `name` | Bazel target name used in `bazel build //<dir>:<name>`. |
| `srcs` | Source files compiled into the extension `.wasm` module. |
| `package_name` | Reverse-domain identifier (`>= 3` segments, lowercase letters/digits/`_`, each starting with `a-z`). |
| `display_name` | Human-readable title displayed in Moosync's Extensions UI. |
| `version` | Semantic version string compared by extension registries during updates. |
| `icon` | Local raster icon (`.png`, `.webp`, `.jpg`, `.jpeg`) or remote `http(s)` URL. Local icons are copied into `.msxt` and hashed automatically. |
| `data` | Additional files or binary targets packaged into `.msxt`, hashed in `file_hashes`, and extracted to `{EXT_DIR}` on install. |
| `opt` | Optimizes the compiled `.wasm` binary with `wasm-opt` (`True` by default). |
| `signing_key` | Optional label overriding the workspace OpenPGP signing key for this target. |
| `platforms` | Dictionary of `<os>/<arch>` build variants for multi-platform extensions. |

## Provider Scopes (`scopes`)

Provider scopes tell Moosync which application events your extension implements and which restricted host APIs (such as listening analytics or remote playback, library, provider, account, and settings controls) it can call. Pass a dictionary mapping `PROVIDER_SCOPES` constants to user-facing justification strings:

```starlark title="my_extension/BUILD"
    # Map each requested scope to a clear user-facing justification
    scopes = {
        PROVIDER_SCOPES.SEARCH: "Search songs, albums, and artists from My Service",
        PROVIDER_SCOPES.PLAYBACK_DETAILS: "Resolve playable audio stream URLs for tracks",
        PROVIDER_SCOPES.ACCOUNTS: "Sign in to your My Service account",
    },
```

See [Provider Scopes](../../reference/provider-scopes/) for the complete list of all 25 scopes and the extension events and host APIs each one unlocks.

## Network Domains (`allowed_hosts`)

Extensions have zero network access until you whitelist domains in `allowed_hosts`. You can match exact hostnames or use a leading `*.` wildcard for subdomains:

```starlark title="my_extension/BUILD"
    # Map each external hostname or subdomain wildcard to a justification
    allowed_hosts = {
        "api.example.com": "Query catalog search and playlist metadata",
        "*.cdn.example.com": "Fetch stream manifests and high-resolution cover art",
    },
```

## Filesystem Mounts (`allowed_paths`)

To read or write files on disk, map a host directory to a virtual guest path mounted inside the WebAssembly sandbox. Moosync expands path placeholders when launching the extension:

```starlark title="my_extension/BUILD"
    # Mount host directories (keys) to virtual paths inside WASM (target)
    allowed_paths = {
        "{DATA_DIR}/bin": {
            "target": "/cache/bin",
            "justification": "Store and run the native audio helper binary",
        },
        "{CACHE_DIR}": {
            "target": "/cache",
            "justification": "Cache temporary transcoding segments",
        },
    },
```

| Host Placeholder | Directory on the User's Device |
| :--- | :--- |
| `{CACHE_DIR}` | Ephemeral per-extension cache folder (`<app_cache>/extensions/<package_name>`). |
| `{DATA_DIR}` | Persistent per-extension data folder (`extension_data/<package_name>`). |
| `{EXT_DIR}` | Read-only installation folder where `.msxt` contents (including `data` files) are extracted. |
| `{ENV_VAR}` | Value of the named host environment variable (resolves to an empty string if unset). |

## Native Executables (`binaries`)

Spawning a child process requires declaring the executable in `binaries` with either `bundle_file` (when the binary is shipped in `data`) or explicit hashes (`sha256`, `sha512`, `md5`). The binary's parent directory must also appear in `allowed_paths`:

```starlark title="my_extension/BUILD"
    # Every permitted executable must live inside a directory covered by allowed_paths
    binaries = {
        "audio_helper": {
            "path": "{DATA_DIR}/bin/audio_helper",
            # Auto-computes sha256, sha512, and md5 from the matching file in `data`
            "bundle_file": "audio_helper",
            "justification": "Decode encrypted audio streams locally",
        },
    },
```

## Browser Storage Keys (`webview_keys`)

Extensions that authenticate through an embedded WebView can request specific cookies, `localStorage` entries, or `IndexedDB` records after login completes:

```starlark title="my_extension/BUILD"
    # Request specific browser credentials captured after WebView sign-in
    webview_keys = [
        {
            "storage": "cookie",
            # Must be an exact https:// origin (or http://localhost); wildcards are rejected
            "origin": "https://music.example.com",
            "key": "session_token",
            "justification": "Authenticate API requests on behalf of the signed-in user",
        },
        {
            "storage": "indexed_db",
            "origin": "https://music.example.com",
            # `database` and `store` are required for indexed_db (and forbidden otherwise)
            "database": "auth_db",
            "store": "tokens",
            "key": "refresh_token",
            "justification": "Refresh expired playback sessions without re-prompting login",
        },
    ],
```
