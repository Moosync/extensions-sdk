---
title: Testing with Moounit
description: Write end-to-end extension tests in Python, mock host preferences and caches, record live HTTP traffic once, and replay hermetically in Bazel.
---

Moounit is Moosync's integration testing harness for WebAssembly extensions. Instead of mocking internal functions inside your code, Moounit loads your actual compiled `.wasm` module and `manifest.pb` inside Extism, enforces your declared scopes and permissions just like Moosync does, lets you script host responses (`get_preference`, `get_secure`, `get_cache`), and records real external HTTP/WebSocket/process traffic into `expectations.json` so CI tests replay deterministically offline.

## How `moounit_test` Works in `BUILD`

Every scaffolded extension already includes a `moounit_test` rule in its `BUILD` file. That macro generates two Bazel targets from a single definition:

- `//my_extension:test` runs offline **replay mode** via `bazel test`.
- `//my_extension:test_record` runs live **record mode** via `bazel run` and saves interactions into `expectations.json`.

```starlark title="my_extension/BUILD"
load("@extensions_sdk//moounit:defs.bzl", "moounit_test")

moounit_test(
    # Generates both `:test` (offline replay) and `:test_record` (live capture)
    name = "test",
    srcs = ["test.py"],
    # Stream print() and extension logs directly to terminal output
    debug = True,
    # Points Moounit at your packaged extension target (wasm + manifest.pb)
    extension = ":my_extension",
)
```

## Write a Complete `test.py`

Moounit injects a `moounit: Moounit` pytest fixture into your tests. The `Moounit` object inherits typed methods for every extension event and every host command defined in `extension_service.proto`:

- **Set up startup expectations (`moounit.expect_*`)**: If your `entry()` function reads preferences, checks keyring tokens, or registers an account at startup, declare those expected host calls *before* calling `moounit.call_entry()`. Use `times=-1` for preferences read multiple times.
- **Invoke extension events directly (`entry.<event_name>(...)`)**: Call typed methods like `entry.requested_search_result(...)`, `entry.requested_lyrics(...)`, or `entry.perform_account_login(...)`. Moounit automatically verifies that your `BUILD` file declared the required `PROVIDER_SCOPES` constant before dispatching the command!

```python title="my_extension/test.py"
import pytest
from core.types.protos.extensions_pb2 import (
    BatchHttpRequest,
    ExtensionAccountDetail,
    ExtensionProviderScope,
    GetCacheRequest,
    GetCacheResponse,
    GetPreferenceRequest,
    GetPreferenceResponse,
    GetSecureRequest,
    GetSecureResponse,
    PreferenceData,
    RequestedLyricsRequest,
    RequestedSearchResultRequest,
    SetAccountRequest,
    SetAccountResponse,
)
from core.types.protos.songs_pb2 import Artist, InnerSong, LyricLine, Lyrics, Song
from google.protobuf.struct_pb2 import Value
from moounit import Moounit


@pytest.fixture
def entry(moounit: Moounit) -> Moounit:
    # 1. Ignore volatile HTTP headers that change across machines or OS versions
    moounit.replay_ignore(
        request=BatchHttpRequest(),
        ignore_fields=["headers.user-agent", "headers.User-Agent"],
    )

    # 2. Mock host calls that your extension's entry() makes during startup
    moounit.expect_get_preference(
        GetPreferenceRequest(data=PreferenceData(key="server_url")),
        GetPreferenceResponse(
            data=PreferenceData(
                key="server_url",
                value=Value(string_value="https://api.example.com"),
            )
        ),
        # Allow the extension to read this preference any number of times
        times=-1,
    )
    moounit.expect_get_secure(
        GetSecureRequest(data=PreferenceData(key="api_token")),
        GetSecureResponse(
            data=PreferenceData(
                key="api_token",
                value=Value(string_value="dummy_token"),
            )
        ),
        times=-1,
    )
    moounit.expect_set_account(
        SetAccountRequest(
            account=ExtensionAccountDetail(
                id="my_service",
                package_name="app.moosync.my_extension",
                name="My Service",
                logged_in=True,
            )
        ),
        SetAccountResponse(success=True),
    )

    # 3. Run the extension's entry() export once startup expectations are registered
    moounit.call_entry()
    return moounit


def test_manifest_scopes(entry: Moounit):
    # Verify that BUILD declared the exact provider scopes and non-empty justifications
    scopes = sorted(s.scope for s in entry.manifest.scopes)
    assert scopes == sorted([
        ExtensionProviderScope.ACCOUNTS,
        ExtensionProviderScope.SEARCH,
        ExtensionProviderScope.LYRICS,
    ])
    assert all(s.justification for s in entry.manifest.scopes)


def test_search_tracks(entry: Moounit):
    # Call the extension's `requested_search_result` handler directly.
    # During `test_record`, live HTTP requests made inside this call are saved to expectations.json.
    # During `bazel test`, recorded HTTP responses replay offline automatically.
    res = entry.requested_search_result(
        RequestedSearchResultRequest(query="Yesterday")
    )

    # Always assert concrete IDs, titles, artists, and durations
    # Note: Moounit applies host ID sanitization (<package_name>:<id>), matching Moosync at runtime
    assert len(res.songs) >= 1
    assert res.songs[0].song.id == "app.moosync.my_extension:track_101"
    assert res.songs[0].song.title == "Yesterday"
    assert res.songs[0].artists[0].artist_name == "The Beatles"
    assert res.songs[0].song.duration.seconds == 125


def test_lyrics_from_host_cache(entry: Moounit):
    # Script a specific host cache hit for this single test
    cached_lyrics = Lyrics(
        lines=[LyricLine(text="Yesterday, all my troubles seemed so far away", time_ms=1200)],
        is_synced=True,
    )
    entry.expect_get_cache(
        GetCacheRequest(key="lyrics:track_101"),
        GetCacheResponse(data=cached_lyrics.SerializeToString()),
    )

    song = Song(
        song=InnerSong(id="app.moosync.my_extension:track_101", title="Yesterday"),
        artists=[Artist(artist_name="The Beatles")],
    )
    res = entry.requested_lyrics(RequestedLyricsRequest(song=song))

    assert res.lyrics.is_synced is True
    assert res.lyrics.lines[0].time_ms == 1200
    assert res.lyrics.lines[0].text == "Yesterday, all my troubles seemed so far away"
```

## Record Live Traffic and Replay Offline

Never write `expectations.json` by hand. Run the `_record` target once against the real API so Moounit captures genuine HTTP payloads, then replay hermetically with `bazel test`:

```bash title="Terminal"
# Record all tests in test.py and write expectations.json in your extension directory
bazel run //my_extension:test_record

# Re-record only a single test function without overwriting other recorded tests
bazel run //my_extension:test_record -- -k test_search_tracks

# Run the hermetic offline test suite (used in CI)
bazel test //my_extension:test
```

When an outgoing request in replay mode does not match `expectations.json`, Moounit prints a colored field-by-field diff showing the exact URL, header, or body difference along with a suggested `replay_ignore` rule.

```diff title="Replay mismatch output"
Field mismatch at 'batch_http_request.requests[0].url' (unified diff):
--- expected
+++ actual
@@ -1 +1 @@
-https://api.example.com/search?q=bohemian&timestamp=1700000000
+https://api.example.com/search?q=bohemian&timestamp=1700000412
Tip: If 'batch_http_request.requests[0].url' contains dynamic data (e.g. timestamp, random token), you can ignore it in your test using replay_ignore:
    moounit.replay_ignore(
        request=BatchHttpRequest(...),
        ignore_fields=["batch_http_request.requests[0].url"],
    )
```

## Filter Out Dynamic Timestamps, Nonces, and Query Params

APIs often include current timestamps, random salts, or visitor tokens inside URLs or JSON bodies. Use `replay_ignore` with a `regex` so Moounit strips only the volatile substring while still verifying the rest of the URL or body:

```python title="my_extension/test.py"
from core.types.protos.extensions_pb2 import BatchHttpRequest, MainCommand

# Strip volatile `&timestamp=...` or `&nonce=...` query parameters when matching URLs
entry.replay_ignore(
    request=BatchHttpRequest(),
    ignore_fields=["requests.url"],
    regex=r"(?<=[?&])(timestamp|nonce)=[^&]*",
)

# Strip a dynamic `"visitorData": "..."` field inside a JSON request body
entry.replay_ignore(
    request=BatchHttpRequest(),
    ignore_fields=[r'requests.body[regex:"visitorData":\s*"[^"]*"]'],
)
```

## Test WebView Cookie and Storage Logins

If your extension uses `webview_keys` to capture cookies, `localStorage`, or `IndexedDB` tokens after a browser sign-in, script the captured credentials with `expect_webview_login` and trigger the full login-to-callback flow via `login_with_webview`. Moounit validates every captured key against your manifest's `webview_keys` permissions:

```python title="my_extension/test.py"
def test_webview_cookie_login(entry: Moounit):
    # Provide the cookie values that the embedded WebView would capture on login
    entry.expect_webview_login(
        url="https://music.example.com/login",
        final_url="https://music.example.com/home",
        cookies={
            ("https://music.example.com", "session_token"): "dummy_session_cookie",
        },
    )

    # Calls perform_account_login(login_status=True), validates webview_keys, and fires oauth_callback
    entry.login_with_webview(account_id="my_service")
    assert entry.accounts["my_service"].logged_in is True
```

## Sanitize Secrets Before Committing

:::danger
Never commit live OAuth access tokens, refresh tokens, session cookies, or `Authorization` headers inside `expectations.json`.
:::

Before committing a newly recorded `expectations.json` to Git:

1. Replace real tokens or cookies in recorded HTTP response bodies with deterministic placeholders such as `"dummy_access_token"`.
2. Replace matching `Authorization: Bearer ...` or `Cookie` request headers and `set_secure` values with the exact same placeholders.
3. Re-run `bazel test //my_extension:test` to confirm offline replay passes 100% with the sanitized file.
