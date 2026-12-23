from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from core.types.protos import extensions_pb2
from google.protobuf.message import Message

STORAGE_INT_TO_NAME: dict[int, str] = {
    0: "cookie",
    1: "local_storage",
    2: "indexed_db",
}

STORAGE_STR_TO_NAME: dict[str, str] = {
    "cookie": "cookie",
    "webview_storage_cookie": "cookie",
    "local_storage": "local_storage",
    "localstorage": "local_storage",
    "webview_storage_local_storage": "local_storage",
    "indexed_db": "indexed_db",
    "indexeddb": "indexed_db",
    "webview_storage_indexed_db": "indexed_db",
}

STORAGE_NAME_TO_INT: dict[str, int] = {
    "cookie": 0,
    "local_storage": 1,
    "indexed_db": 2,
}


@dataclass(frozen=True)
class WebviewKeyRule:
    """Validated manifest permission entry for capturing a single WebView key."""

    storage: str
    origin: str
    key: str
    database: str | None = None
    store: str | None = None
    justification: str = ""

    def identity(self) -> tuple[str, str, str | None, str | None, str]:
        return (self.storage, self.origin, self.database, self.store, self.key)

    def to_selector_dict(self) -> dict[str, str]:
        selector: dict[str, str] = {
            "storage": self.storage,
            "origin": self.origin,
            "key": self.key,
        }
        if self.database:
            selector["database"] = self.database
        if self.store:
            selector["store"] = self.store
        return selector


@dataclass
class WebviewLoginExpectation:
    """Manual WebView login expectation used in moounit record/replay tests."""

    cookies: dict[str | tuple[str, str], str] | None = None
    local_storage: dict[str | tuple[str, str], str] | None = None
    indexed_db: list[dict[str, str]] | None = None
    captured_keys: list[Any] | None = None
    final_url: str | None = None
    url: str | None = None
    times: int = 1


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _normalize_optional(value: Any) -> str | None:
    if value is None:
        return None
    stripped = str(value).strip()
    return stripped or None


def normalize_storage_kind(storage: int | str) -> str:
    """Canonicalizes a WebView storage enum value or string name."""
    if isinstance(storage, int) and not isinstance(storage, bool):
        if storage in STORAGE_INT_TO_NAME:
            return STORAGE_INT_TO_NAME[storage]
        raise ValueError(f"Unsupported WebView storage enum value: {storage!r}")

    key = str(storage).strip().lower()
    if key in STORAGE_STR_TO_NAME:
        return STORAGE_STR_TO_NAME[key]
    raise ValueError(
        f"Invalid WebView storage '{storage}'. Expected one of: cookie, local_storage, indexed_db."
    )


def normalize_origin(raw: str) -> str:
    """Validates and canonicalizes an exact https:// (or http://localhost/127.0.0.1) origin."""
    trimmed = str(raw).strip()
    if not trimmed or "*" in trimmed:
        raise ValueError(
            f"Invalid WebView origin '{raw}': wildcards and empty origins are not allowed."
        )
    try:
        parsed = urlparse(trimmed)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid WebView origin '{raw}': {exc}") from exc

    host = parsed.hostname
    if not host or "*" in host:
        raise ValueError(f"Invalid WebView origin '{raw}': missing or wildcard host.")

    is_localhost = host in ("localhost", "127.0.0.1")
    valid_scheme = parsed.scheme == "https" or (
        parsed.scheme == "http" and is_localhost
    )
    if not valid_scheme:
        raise ValueError(
            f"Invalid WebView origin '{raw}': expected https:// or http://localhost."
        )

    port_suffix = f":{port}" if port is not None else ""
    return f"{parsed.scheme}://{host}{port_suffix}"


def _validate_indexed_db_fields(
    storage: str, key: str, database: Any, store: Any
) -> tuple[str | None, str | None]:
    normalized_db = _normalize_optional(database)
    normalized_store = _normalize_optional(store)
    if storage == "indexed_db":
        if not normalized_db or not normalized_store:
            raise ValueError(
                f"IndexedDB WebView key '{key}' must specify both 'database' and 'store'."
            )
        return normalized_db, normalized_store

    if normalized_db or normalized_store:
        raise ValueError(
            f"WebView key '{key}' with storage '{storage}' must not specify 'database' or 'store'."
        )
    return None, None


def validate_manifest_webview_keys(permissions: Any) -> list[WebviewKeyRule]:
    """Validates manifest.permissions.webview_keys entries and rejects duplicates."""
    if not permissions:
        return []

    rules: list[WebviewKeyRule] = []
    seen: set[tuple[str, str, str | None, str | None, str]] = set()
    for permission in permissions:
        origin = normalize_origin(_get_field(permission, "origin", ""))
        key = str(_get_field(permission, "key", "")).strip()
        if not key:
            raise ValueError(f"WebView key on '{origin}' must not be empty.")
        justification = str(_get_field(permission, "justification", "")).strip()
        if not justification:
            raise ValueError(
                f"WebView key '{key}' on '{origin}' must declare a non-empty justification."
            )
        storage = normalize_storage_kind(_get_field(permission, "storage", 0))
        database, store = _validate_indexed_db_fields(
            storage,
            key,
            _get_field(permission, "database", None),
            _get_field(permission, "store", None),
        )
        rule = WebviewKeyRule(
            storage=storage,
            origin=origin,
            key=key,
            database=database,
            store=store,
            justification=justification,
        )
        identity = rule.identity()
        if identity in seen:
            raise ValueError(f"Duplicate WebView key '{key}' on '{origin}'.")
        seen.add(identity)
        rules.append(rule)
    return rules


def _validate_completion_url_prefix(raw: Any) -> str | None:
    prefix = _normalize_optional(raw)
    if not prefix:
        return None
    if prefix.startswith("moosync://"):
        return prefix
    normalize_origin(prefix)
    return prefix


def _get_manifest_webview_permissions(manifest: Any) -> list[Any]:
    if manifest is None:
        return []
    permissions = _get_field(manifest, "permissions", None)
    if permissions is None:
        return []
    return list(_get_field(permissions, "webview_keys", []) or [])


def has_webview_config(response: Any) -> bool:
    """Returns True when a PerformAccountLoginResponse explicitly requests a WebView login."""
    if response is None:
        return False
    if isinstance(response, Message):
        if "webview" not in response.DESCRIPTOR.fields_by_name:
            return False
        return response.HasField("webview")
    return _get_field(response, "webview", None) is not None


def resolve_allowed_webview_rules(
    manifest: Any, login_url: str, webview_config: Any
) -> list[WebviewKeyRule]:
    """Validates login_url and config selectors strictly against manifest.permissions.webview_keys."""
    normalize_origin(login_url)
    declared_rules = validate_manifest_webview_keys(
        _get_manifest_webview_permissions(manifest)
    )
    selectors = list(_get_field(webview_config, "keys", []) or [])

    if not selectors:
        allowed_rules = list(declared_rules)
    else:
        lookup = {rule.identity(): rule for rule in declared_rules}
        allowed_rules = []
        seen: set[tuple[str, str, str | None, str | None, str]] = set()
        for selector in selectors:
            origin = normalize_origin(_get_field(selector, "origin", ""))
            key = str(_get_field(selector, "key", "")).strip()
            if not key:
                raise ValueError(f"WebView selector on '{origin}' must not be empty.")
            storage = normalize_storage_kind(_get_field(selector, "storage", 0))
            database, store = _validate_indexed_db_fields(
                storage,
                key,
                _get_field(selector, "database", None),
                _get_field(selector, "store", None),
            )
            identity = (storage, origin, database, store, key)
            matched = lookup.get(identity)
            if matched is None:
                raise ValueError(
                    f"WebView key '{key}' ({storage}) on '{origin}' is not declared in manifest.permissions.webview_keys."
                )
            if identity not in seen:
                seen.add(identity)
                allowed_rules.append(matched)

    completion_prefix = _validate_completion_url_prefix(
        _get_field(webview_config, "completion_url_prefix", None)
    )
    if not allowed_rules and completion_prefix is None:
        raise ValueError(
            "WebView login config must allow at least one key or specify completion_url_prefix."
        )
    return allowed_rules


def _resolve_unique_rule(
    allowed_rules: list[WebviewKeyRule],
    storage: str,
    key: str,
    origin: str | None = None,
    database: str | None = None,
    store: str | None = None,
) -> WebviewKeyRule | None:
    if origin is not None:
        normalized_origin = normalize_origin(origin)
        target = (storage, normalized_origin, database, store, key)
        for rule in allowed_rules:
            if rule.identity() == target:
                return rule
        return None

    matches = [
        rule
        for rule in allowed_rules
        if rule.storage == storage
        and rule.key == key
        and rule.database == database
        and rule.store == store
    ]
    if len(matches) > 1:
        origins = sorted(rule.origin for rule in matches)
        raise ValueError(
            f"Ambiguous {storage} key '{key}' matches multiple origins {origins}; "
            f"pass an explicit (origin, key) tuple."
        )
    return matches[0] if matches else None


def _record_entry(
    entries_by_id: dict[tuple[str, str, str | None, str | None, str], dict[str, Any]],
    ordered_ids: list[tuple[str, str, str | None, str | None, str]],
    rule: WebviewKeyRule,
    value: Any,
) -> None:
    str_val = "" if value is None else str(value)
    if not str_val:
        return
    entry: dict[str, Any] = {
        "storage": rule.storage,
        "origin": rule.origin,
        "key": rule.key,
        "value": str_val,
    }
    if rule.database is not None:
        entry["database"] = rule.database
    if rule.store is not None:
        entry["store"] = rule.store
    identity = rule.identity()
    if identity not in entries_by_id:
        ordered_ids.append(identity)
    entries_by_id[identity] = entry


def build_captured_entries(
    allowed_rules: list[WebviewKeyRule],
    *,
    cookies: dict[str | tuple[str, str], str] | None = None,
    local_storage: dict[str | tuple[str, str], str] | None = None,
    indexed_db: list[dict[str, str]] | None = None,
    captured_keys: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Builds deduplicated captured key dicts strictly filtered to allowed_rules."""
    entries_by_id: dict[tuple[str, str, str | None, str | None, str], dict[str, Any]] = {}
    ordered_ids: list[tuple[str, str, str | None, str | None, str]] = []

    for storage_name, mapping in (
        ("cookie", cookies),
        ("local_storage", local_storage),
    ):
        if not mapping:
            continue
        for raw_key, value in mapping.items():
            if isinstance(raw_key, tuple):
                origin, key = raw_key
                rule = _resolve_unique_rule(
                    allowed_rules, storage_name, str(key).strip(), origin=origin
                )
            else:
                rule = _resolve_unique_rule(
                    allowed_rules, storage_name, str(raw_key).strip()
                )
            if rule is not None:
                _record_entry(entries_by_id, ordered_ids, rule, value)

    if indexed_db:
        for item in indexed_db:
            key = str(_get_field(item, "key", "")).strip()
            database = _normalize_optional(_get_field(item, "database", None))
            store = _normalize_optional(_get_field(item, "store", None))
            origin = _normalize_optional(_get_field(item, "origin", None))
            value = _get_field(item, "value", "")
            rule = _resolve_unique_rule(
                allowed_rules,
                "indexed_db",
                key,
                origin=origin,
                database=database,
                store=store,
            )
            if rule is not None:
                _record_entry(entries_by_id, ordered_ids, rule, value)

    if captured_keys:
        allowed_map = {rule.identity(): rule for rule in allowed_rules}
        for raw_entry in captured_keys:
            try:
                storage = normalize_storage_kind(_get_field(raw_entry, "storage", 0))
                origin = normalize_origin(_get_field(raw_entry, "origin", ""))
            except ValueError:
                continue
            key = str(_get_field(raw_entry, "key", "")).strip()
            database = _normalize_optional(_get_field(raw_entry, "database", None))
            store = _normalize_optional(_get_field(raw_entry, "store", None))
            value = _get_field(raw_entry, "value", "")
            rule = allowed_map.get((storage, origin, database, store, key))
            if rule is not None:
                _record_entry(entries_by_id, ordered_ids, rule, value)

    return [entries_by_id[identity] for identity in ordered_ids]


def entries_to_proto_captured_keys(entries: list[dict[str, Any]]) -> list[Any]:
    """Converts captured entry dicts into CapturedWebviewKey protos when available."""
    captured_cls = getattr(extensions_pb2, "CapturedWebviewKey", None)
    if captured_cls is None:
        return []

    proto_entries = []
    for entry in entries:
        storage_int = STORAGE_NAME_TO_INT[normalize_storage_kind(entry["storage"])]
        kwargs: dict[str, Any] = {
            "storage": storage_int,
            "origin": entry["origin"],
            "key": entry["key"],
            "value": entry["value"],
        }
        if entry.get("database"):
            kwargs["database"] = entry["database"]
        if entry.get("store"):
            kwargs["store"] = entry["store"]
        proto_entries.append(captured_cls(**kwargs))
    return proto_entries


def validate_captured_keys_against_manifest(
    manifest: Any, captured_keys: list[Any]
) -> None:
    """Asserts every captured key in an OauthCallbackRequest is declared in the manifest."""
    if not captured_keys:
        return

    declared_rules = validate_manifest_webview_keys(
        _get_manifest_webview_permissions(manifest)
    )
    allowed_ids = {rule.identity() for rule in declared_rules}
    for entry in captured_keys:
        storage = normalize_storage_kind(_get_field(entry, "storage", 0))
        origin = normalize_origin(_get_field(entry, "origin", ""))
        key = str(_get_field(entry, "key", "")).strip()
        database = _normalize_optional(_get_field(entry, "database", None))
        store = _normalize_optional(_get_field(entry, "store", None))
        if (storage, origin, database, store, key) not in allowed_ids:
            raise AssertionError(
                f"Captured WebView key '{key}' ({storage}) on '{origin}' is not declared in manifest.permissions.webview_keys."
            )
