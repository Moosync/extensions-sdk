---
title: Troubleshooting Common Errors
description: Diagnose and fix frequent Bazel build failures, manifest permission rejections, WASI runtime traps, and Moounit replay mismatches.
---

When building, running, or testing a Moosync extension, most failures trace back to one of three places: the Bazel toolchain configuration, manifest permissions enforced by the sandbox, or unrecorded commands inside a Moounit test. Use the sections below to match an exact error message to its cause and fix.

## Build & Toolchain Errors

These errors occur during `bazel build` or `bazel test` before your extension loads in Moosync.

### Incompatible Target Platform

Running a build directly against an internal `wasm32-wasip1` library target or running a wildcard build across the repository triggers this error on a host machine:

```bash title="Commands that trigger the error"
bazel build //wasm-extension-rs:wasm_extension_rs
bazel build //...
```

```text title="Error output"
ERROR: Target //wasm-extension-rs:wasm_extension_rs is incompatible with target platform
```

Building an internal WASI library target directly with your host platform fails because the target is constrained to `wasm32-wasip1`. Always build the extension macro target declared in your `BUILD` file (such as `rust_extension`, `go_extension`, `py_extension`, or `js_extension`). Those rules handle the WASI platform transition automatically.

```bash title="Build the extension rule target"
bazel build //my_extension:my_extension
```

### `crate_universe` or `Cargo.Bazel.lock` Resolution Failures

```text title="Error output"
ERROR: Failed to resolve Cargo dependencies / lockfile out of date
```

When you add or upgrade a Rust crate in `Cargo.toml`, regenerate the Bazel lockfile so `rules_rust` stays in sync with your manifest. If resolution fails on a crate that pulls in OpenSSL, `mio`, or native OS TLS backends, disable its default features and switch to pure-Rust or `reqwest-extism` features that compile cleanly for `wasm32-wasip1`.

```bash title="Repin Cargo.Bazel.lock"
CARGO_BAZEL_REPIN=1 bazel build //my_extension:my_extension
```

```toml title="Cargo.toml"
# Disable default native TLS and OS-dependent features for WASI builds
some_http_crate = { version = "0.1", default-features = false, features = ["json"] }
```

### Missing `manifest.pb` in Extension Inputs

```text title="Error output"
Error: manifest.pb is required in extension inputs
```

Packaging and test rules expect the full extension rule target rather than a raw `.wasm` binary. Pass your extension macro target (for example `:my_extension`) to `moounit_test` and `package_extension` so `manifest.pb`, icons, and `data` files are included alongside the module.

```starlark title="BUILD"
load("@extensions_sdk//:defs.bzl", "moounit_test", "rust_extension")

rust_extension(
    name = "my_extension",
    srcs = ["src/lib.rs"],
    package_name = "app.moosync.my_extension",
    display_name = "My Extension",
    version = "0.1.0",
)

# Pass the extension target, not a raw .wasm file
moounit_test(
    name = "test",
    extension = ":my_extension",
    tests = ["tests/test_extension.py"],
)
```

### Protobuf Schema Mismatch Between SDK and Moosync

```text title="Error output"
AttributeError: module 'core.types.protos.extensions_pb2' has no attribute 'WEBVIEW_STORAGE_COOKIE'
```

```text title="Error output"
ValueError: Protocol message ExtensionManifest has no "webview_keys" field.
```

Your workspace's `@moosync` dependency is pointing at an older commit that lacks newer protobuf fields or enum values. Update the `@moosync` revision in `MODULE.bazel` to match your `extensions-sdk` version. When testing changes against a local Moosync checkout, add a temporary override inside your gitignored `.bazelrc.user` file instead of modifying `MODULE.bazel`.

```text title=".bazelrc.user"
# Point Bazel at a local Moosync checkout while developing schema changes
common --override_module=moosync=/path/to/Moosync
```

### Python 3.11 WASI F-String Syntax Error

```text title="Error output"
SyntaxError: f-string expression part cannot include a backslash
```

Python extensions run under CPython 3.11 inside WASI, which forbids backslashes inside f-string `{...}` expressions. Move string escapes or replacements into a local variable before formatting the f-string.

```python title="main.py"
# Bind escaped values before interpolating inside an f-string on Python 3.11
escaped_title = title.replace('"', '\\"')
label = f'"{escaped_title}"'
```

## Permissions, Manifest & Runtime Sandbox Errors

These errors occur when Moosync validates your manifest or executes your extension inside the Extism (Wasmtime) sandbox.

### Blocked HTTP or WebSocket Host

```text title="Error output"
Host "api.example.com" is not allowed by extension manifest
```

Every outbound HTTP request, batch HTTP request, and WebSocket connection must match an entry in your `BUILD` file's `allowed_hosts` map. Specify exact hostnames or a leading `*.` subdomain wildcard. Do not include schemes (`https://`), ports, or URL paths.

```starlark title="BUILD"
# Match exact domains or leading *. subdomain wildcards (no scheme or path)
allowed_hosts = {
    "api.example.com": "Fetch search results and track metadata",
    "*.cdn.example.com": "Download album artwork",
}
```

### Invalid `webview_keys` Manifest Rules

```text title="Error output"
Invalid webview_keys entry: origin must use https:// (or http://localhost / http://127.0.0.1) without wildcards
```

Both build-time manifest generation and Moosync's runtime consent flow validate every `webview_keys` entry strictly:

- Use an exact `https://` origin, or `http://localhost` / `http://127.0.0.1` for local development. Wildcard origins like `*.example.com` are rejected.
- Only include `database` and `store` when `storage` is `"indexed_db"`. Omit them for `"cookie"` and `"local_storage"`.
- Ensure every runtime `WebviewKeySelector` returned from `perform_account_login` matches an entry declared in `BUILD`. Duplicate tuples are rejected.

### Local IPC Socket Connection Failures

```text title="Error output"
failed to connect to socket: path is outside allowed_paths
```

Pass the virtual path mapped in `allowed_paths`, not the raw operating system path. If your extension targets Linux, macOS, and Windows, map each OS-specific socket directory to one virtual mount name in `BUILD` and pass that virtual path to `SocketClient::connect`, `api.ConnectSocket`, or `SocketClient.connect`.

```starlark title="BUILD"
# Map host socket directories to a single virtual mount inside the sandbox
allowed_paths = {
    "{XDG_RUNTIME_DIR}": "/run",
    "/tmp": "/run",
    "\\\\.\\pipe\\": "/run",
}
```

### Binary Hash Mismatch, Argument Confinement, or Android Alignment Crash

```text title="Error output"
spawn_process rejected: binary digest does not match permissions.binaries
```

```text title="Error output"
spawn_process rejected: path argument resolves outside allowed_paths
```

Moosync verifies bundled executables and their arguments before launch:

- Recompute and update the entry's SHA-256 hash in `binaries` whenever you replace a bundled executable.
- Any path-like CLI argument (`/abs`, `./rel`, `../rel`, `~/`, or a Windows drive path) must resolve inside one of your `allowed_paths` mounts.
- On Android, ensure bundled native binaries have 16 KB `PT_LOAD` ELF segment alignment before computing their final hash so the OS loader does not abort on startup.

### Rust Background `ChildProcess` Exits Immediately

In Rust, `ChildProcess` implements `Drop`, which removes output listeners and sends `kill_process` to the host as soon as the value goes out of scope. If you create a `ChildProcess` inside a local function and return without saving it, Moosync kills the daemon right away. Store the handle in your extension struct (inside a `Mutex<Option<ChildProcess>>`) or static state for as long as the daemon should run.

```rust title="src/lib.rs"
// Keep the handle alive inside extension state so Drop does not kill the daemon
struct MyExtension {
    daemon: std::sync::Mutex<Option<moosync_edk::process::ChildProcess>>,
}
```

### QuickJS `TypeError` on Host Responses or Stored JSON

```text title="Error output"
TypeError: cannot read property 'readBytes' of undefined
```

```text title="Error output"
SyntaxError: unexpected token in JSON at position 0
```

QuickJS surfaces missing host return values and malformed preference strings immediately as runtime exceptions. Guard optional responses before reading fields or bytes, wrap `JSON.parse` on stored preferences or cache entries in a `try`/`catch`, and always keep `export { handle_extension_command } from "wasm-extension-js";` in your entry file so host RPC dispatch stays exported.

### WASI Traps and the 30-Second Recovery Cooldown

```text title="Error output"
error while executing at wasm backtrace
```

An unhandled panic, unwrap failure, or out-of-memory abort causes a WASI trap (exit code `134`). Moosync drops the faulted instance, closes all owned sockets and WebSockets, kills spawned child processes, and re-instantiates the module from the compiled cache. After **5 consecutive traps**, Moosync enters a **30-second recovery cooldown** and rejects incoming commands until the timer expires. Return structured errors from handlers instead of panicking, and persist critical state through host preferences, secure storage, or cache APIs.

## Moounit Testing & Replay Errors

These errors appear when running `moounit_test` suites against your built extension.

### Unexpected Host Command During Test or Replay

```text title="Error output"
AssertionError: Unexpected command: batch_http_request
```

```text title="Error output"
AssertionError: Unexpected command: set_cache
```

Moounit fails fast whenever your extension emits a host call that has no registered expectation. This commonly happens when startup hooks call `register_oauth`, `set_account`, `get_network_status`, or `set_cache` before your test action runs. Register the missing `expect_*` calls (including startup expectations) or re-record the fixture with `MOOUNIT_RECORD=1`.

```bash title="Re-record Moounit expectations"
bazel test --test_env=MOOUNIT_RECORD=1 //my_extension:test
```

### Field Mismatch on Non-Deterministic Values

```text title="Error output"
AssertionError: Field mismatch at 'batch_http_request.requests[0].url'
```

```text title="Error output"
AssertionError: Field mismatch at 'open_external_url.url'
```

Timestamps, request nonces, cache payloads, and OAuth PKCE `state` or `code_challenge` values change on every run. Tell Moounit to skip volatile fields during matching using `moounit.replay_ignore(...)` with `ignore_fields` (or `regex` when you want to mask only a dynamic substring).

```python title="tests/test_extension.py"
# Ignore volatile fields such as timestamps, nonces, or PKCE parameters
moounit.replay_ignore(
    request=OpenExternalUrlRequest(),
    ignore_fields=["url"],
)
```

### `No module named 'google'` or `No module named 'moounit.moounit'`

```text title="Error output"
ModuleNotFoundError: No module named 'google'
```

```text title="Error output"
ModuleNotFoundError: No module named 'moounit.moounit'
```

Running test files with a system `python3` interpreter bypasses Bazel's packaged protobuf and `moounit` dependencies. Run your suite through Bazel, or activate the Bazel-generated virtual environment when executing scripts from your editor.

```bash title="Run tests with hermetic Bazel dependencies"
bazel test //my_extension:test
```
