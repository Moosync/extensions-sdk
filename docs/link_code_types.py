"""Post-processes generated Starlight HTML to link SDK/protobuf symbols, methods, events, and imports inside code blocks."""

import argparse
import os
import pathlib
import re

RUST_SUBDIRS = (
    "api",
    "websocket",
    "socket",
    "process",
    "http",
    "platform",
    "cache",
    "lrc",
    "utils",
    "preferences",
    "types",
)

RUST_TRAIT_NAMES = (
    "Provider",
    "Accounts",
    "ContextMenu",
    "PlayerEvents",
    "DatabaseEvents",
    "PreferenceEvents",
    "PlayerProvider",
)

RUST_CLASS_DOC_PATHS = (
    "websocket/struct.WebSocketClient.html",
    "socket/struct.SocketClient.html",
    "process/struct.ChildProcess.html",
    "http/struct.HttpRequest.html",
    "http/struct.HttpResponse.html",
)

RUST_EXCLUDED_TYPES = {
    "Error",
    "Result",
    "Option",
    "Vec",
    "String",
    "Box",
    "Arc",
    "Mutex",
    "HashMap",
    "HashSet",
    "Some",
    "None",
    "Default",
    "Clone",
    "Debug",
    "Copy",
    "Send",
    "Sync",
    "Drop",
    "From",
    "Into",
}

RUST_EXCLUDED_FUNCS = {
    "get",
    "new",
    "init",
    "entry",
    "request",
    "post",
    "put",
    "delete",
    "error",
    "warn",
    "info",
    "log",
    "text",
    "json",
    "read",
    "write",
    "close",
    "kill",
    "connect",
}

GO_PROTO_PACKAGES = ("extensions", "songs", "preferences", "ui", "themes")

GO_INTERFACE_NAMES = (
    "Provider",
    "Accounts",
    "ContextMenu",
    "PlayerEvents",
    "DatabaseEvents",
    "PreferenceEvents",
    "PlayerProvider",
)

GO_EXCLUDED_FUNCS = {
    "Read",
    "Write",
    "Close",
    "Text",
    "JSON",
    "Kill",
    "OK",
    "Get",
    "Set",
    "New",
    "Init",
    "Main",
}

PYTHON_EXCLUDED_NAMES = {
    "navtoggle",
    "togglestate",
    "CustomPrint",
    "get",
    "set",
    "read",
    "write",
    "close",
    "kill",
    "entry",
    "init",
    "text",
    "json",
    "connect",
    "main",
    "Error",
}

PYTHON_PREFERRED_METHOD_CLASSES = (
    "Extension",
    "ExtensionApi",
    "WebSocketClient",
    "SocketClient",
    "ChildProcess",
    "Provider",
    "Accounts",
    "ContextMenu",
    "PlayerEvents",
    "DatabaseEvents",
    "PreferenceEvents",
    "PlayerProvider",
)

JS_SUBDIRS = ("classes", "interfaces", "enums", "types")

JS_METHOD_CLASSES = ("WebSocketClient", "SocketClient", "ChildProcess")

JS_EXCLUDED_NAMES = {
    "Error",
    "Request",
    "Response",
    "Headers",
    "URL",
    "Promise",
    "Record",
    "Array",
    "Object",
    "Map",
    "Set",
    "Date",
    "Number",
    "String",
    "Boolean",
    "Function",
    "Symbol",
    "AbortController",
    "Uint8Array",
    "TextEncoder",
    "TextDecoder",
    "JSON",
    "BigInt",
    "Buffer",
    "ReadableStream",
    "fetch",
    "on",
    "read",
    "write",
    "close",
    "kill",
    "connect",
    "entry",
    "init",
    "text",
    "json",
    "log",
    "warn",
    "error",
    "info",
    "get",
    "set",
}

LANG_MAP = {
    "rust": "rust",
    "go": "go",
    "python": "python",
    "py": "python",
    "ts": "ts",
    "typescript": "ts",
    "js": "ts",
    "javascript": "ts",
}

PRE_RE = re.compile(
    r'(<pre\b[^>]*\bdata-language="([^"]+)"[^>]*>)(.*?)(</pre>)',
    re.DOTALL,
)

LINE_RE = re.compile(r'(<div class="ec-line">.*?</div></div>)', re.DOTALL)

SPAN_RE = re.compile(r'(<span\b[^>]*\bstyle="([^"]*)"[^>]*>)([^<]*)(</span>)')

IDENT_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9_]{2,})\b")

RUST_TYPE_FILE_RE = re.compile(r"^(?:struct|enum|trait|type)\.([A-Z][A-Za-z0-9_]+)\.html$")
RUST_FN_FILE_RE = re.compile(r"^fn\.([a-z][a-z0-9_]+)\.html$")
RUST_METHOD_ID_RE = re.compile(r'id="method\.([a-z][a-z0-9_]+)"')

GO_TYPE_ID_RE = re.compile(r'id="type-([A-Z][A-Za-z0-9_]+)"')
GO_FUNC_ID_RE = re.compile(r'id="func-([A-Z][A-Za-z0-9_]+)"')
GO_METHOD_ID_RE = re.compile(r'id="method-([A-Z][A-Za-z0-9_]+)\.([A-Z][A-Za-z0-9_]+)"')
GO_IFACE_METHOD_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9_]+)\s*\(", re.MULTILINE)

PY_TOP_ID_RE = re.compile(r'id="([A-Za-z][A-Za-z0-9_]+)"')
PY_METHOD_ID_RE = re.compile(r'id="([A-Z][A-Za-z0-9_]+)\.([a-z][a-z0-9_]+)"')

JS_FILE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]+)\.html$")
JS_METHOD_ID_RE = re.compile(r'id="([a-z][a-zA-Z0-9_]+)"')
JS_EVENT_ID_RE = re.compile(r'id="([a-z][a-zA-Z0-9_]+)"')

IGNORED_JS_DOM_IDS = {
    "tsd-search",
    "tsd-search-field",
    "tsd-filter-inherited",
    "tsd-filter-external",
    "tsd-theme",
    "tsd-overlay",
    "tsd-sidebar",
    "tsd-toolbar",
    "constructor",
    "handlers",
    "setHandler",
    "handleEvent",
}

QUOTED_RE = re.compile(r'^([\'"])(.+?)\1$')


def _new_bucket() -> dict[str, dict[str, str]]:
    return {
        "identifiers": {},
        "strings": {},
        "imports": {},
    }


def collect_rust_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, str]]:
    bucket = _new_bucket()
    rust_root = site_dir / "rust" / "moosync_edk"
    if not rust_root.is_dir():
        return bucket

    bucket["imports"]["moosync_edk"] = "rust/moosync_edk/index.html"

    for subdir in RUST_SUBDIRS:
        folder = rust_root / subdir
        if not folder.is_dir():
            continue
        if (folder / "index.html").is_file():
            bucket["imports"][subdir] = f"rust/moosync_edk/{subdir}/index.html"
        for entry in sorted(folder.iterdir()):
            type_match = RUST_TYPE_FILE_RE.match(entry.name)
            if type_match:
                name = type_match.group(1)
                if name not in RUST_EXCLUDED_TYPES and name not in bucket["identifiers"]:
                    bucket["identifiers"][name] = f"rust/moosync_edk/{subdir}/{entry.name}"
                continue
            fn_match = RUST_FN_FILE_RE.match(entry.name)
            if fn_match:
                name = fn_match.group(1)
                if name not in RUST_EXCLUDED_FUNCS and name not in bucket["identifiers"]:
                    bucket["identifiers"][name] = f"rust/moosync_edk/{subdir}/{entry.name}"

    for trait_name in RUST_TRAIT_NAMES:
        trait_file = rust_root / "api" / f"trait.{trait_name}.html"
        if not trait_file.is_file():
            continue
        text = trait_file.read_text(encoding="utf-8", errors="replace")
        for match in RUST_METHOD_ID_RE.finditer(text):
            method = match.group(1)
            if method not in RUST_EXCLUDED_FUNCS and method not in bucket["identifiers"]:
                bucket["identifiers"][method] = f"rust/moosync_edk/api/trait.{trait_name}.html#method.{method}"

    for rel_path in RUST_CLASS_DOC_PATHS:
        cls_file = rust_root / rel_path
        if not cls_file.is_file():
            continue
        text = cls_file.read_text(encoding="utf-8", errors="replace")
        for match in RUST_METHOD_ID_RE.finditer(text):
            method = match.group(1)
            if method not in RUST_EXCLUDED_FUNCS and method not in bucket["identifiers"]:
                bucket["identifiers"][method] = f"rust/moosync_edk/{rel_path}#method.{method}"

    return bucket


def collect_go_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, str]]:
    bucket = _new_bucket()
    go_dir = site_dir / "go"
    go_index = go_dir / "index.html"
    if not go_index.is_file():
        return bucket

    bucket["strings"]["github.com/Moosync/extensions-sdk/wasm-extension-go/pkg/api"] = "go/index.html"
    text = go_index.read_text(encoding="utf-8", errors="replace")

    for match in GO_TYPE_ID_RE.finditer(text):
        name = match.group(1)
        if name not in bucket["identifiers"]:
            bucket["identifiers"][name] = f"go/index.html#type-{name}"

    for match in GO_FUNC_ID_RE.finditer(text):
        name = match.group(1)
        if name not in GO_EXCLUDED_FUNCS and name not in bucket["identifiers"]:
            bucket["identifiers"][name] = f"go/index.html#func-{name}"

    for match in GO_METHOD_ID_RE.finditer(text):
        type_name, method_name = match.group(1), match.group(2)
        if method_name not in GO_EXCLUDED_FUNCS and method_name not in bucket["identifiers"]:
            bucket["identifiers"][method_name] = f"go/index.html#method-{type_name}.{method_name}"

    for iface in GO_INTERFACE_NAMES:
        pat = re.compile(
            rf'id="type-{iface}".*?<pre><code>(.*?)</code></pre>',
            re.DOTALL,
        )
        iface_match = pat.search(text)
        if not iface_match:
            continue
        for m in GO_IFACE_METHOD_RE.finditer(iface_match.group(1)):
            method = m.group(1)
            if method not in GO_EXCLUDED_FUNCS and method not in bucket["identifiers"]:
                bucket["identifiers"][method] = f"go/index.html#type-{iface}"

    for pkg in GO_PROTO_PACKAGES:
        proto_page = go_dir / f"{pkg}.html"
        if not proto_page.is_file():
            continue
        bucket["strings"][f"github.com/moosync/moosync/types/{pkg}"] = f"go/{pkg}.html"
        proto_text = proto_page.read_text(encoding="utf-8", errors="replace")
        for match in GO_TYPE_ID_RE.finditer(proto_text):
            name = match.group(1)
            if name == "Error":
                continue
            if name not in bucket["identifiers"]:
                bucket["identifiers"][name] = f"go/{pkg}.html#type-{name}"

    return bucket


def collect_python_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, str]]:
    bucket = _new_bucket()
    py_root = site_dir / "py"
    if not py_root.is_dir():
        return bucket

    if (py_root / "moosync_edk.html").is_file():
        bucket["imports"]["moosync_edk"] = "py/moosync_edk.html"

    # Prefer specific moosync_edk submodule pages over moosync_edk.html and proto pages.
    html_files = sorted(
        py_root.rglob("*.html"),
        key=lambda p: (
            str(p.relative_to(py_root)).startswith("core/"),
            str(p.relative_to(py_root)) == "moosync_edk.html",
            str(p.relative_to(py_root)) == "index.html",
            str(p),
        ),
    )

    methods_by_class: dict[str, list[tuple[str, str]]] = {}

    for html_file in html_files:
        rel = html_file.relative_to(py_root).as_posix()
        if rel == "index.html":
            continue
        if rel.startswith("core/types/protos/") and rel.endswith("_pb2.html"):
            mod_name = pathlib.Path(rel).stem
            bucket["imports"][mod_name] = f"py/{rel}"

        text = html_file.read_text(encoding="utf-8", errors="replace")
        for match in PY_TOP_ID_RE.finditer(text):
            name = match.group(1)
            if name in PYTHON_EXCLUDED_NAMES or name in bucket["identifiers"]:
                continue
            bucket["identifiers"][name] = f"py/{rel}#{name}"

        if not rel.startswith("core/"):
            for match in PY_METHOD_ID_RE.finditer(text):
                cls_name, method_name = match.group(1), match.group(2)
                if method_name in PYTHON_EXCLUDED_NAMES:
                    continue
                methods_by_class.setdefault(cls_name, []).append(
                    (method_name, f"py/{rel}#{cls_name}.{method_name}")
                )

    for cls_name in PYTHON_PREFERRED_METHOD_CLASSES:
        for method_name, target in methods_by_class.get(cls_name, []):
            if method_name not in bucket["identifiers"]:
                bucket["identifiers"][method_name] = target

    for cls_name, entries in methods_by_class.items():
        if cls_name in PYTHON_PREFERRED_METHOD_CLASSES:
            continue
        for method_name, target in entries:
            if method_name not in bucket["identifiers"]:
                bucket["identifiers"][method_name] = target

    return bucket


def collect_js_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, str]]:
    bucket = _new_bucket()
    js_root = site_dir / "js"
    if not js_root.is_dir():
        return bucket

    bucket["strings"]["wasm-extension-js"] = "js/index.html"

    for subdir in JS_SUBDIRS:
        folder = js_root / subdir
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            match = JS_FILE_RE.match(entry.name)
            if not match:
                continue
            name = match.group(1)
            if name in JS_EXCLUDED_NAMES or name in bucket["identifiers"]:
                continue
            bucket["identifiers"][name] = f"js/{subdir}/{entry.name}"

    fn_dir = js_root / "functions"
    if fn_dir.is_dir():
        for entry in sorted(fn_dir.iterdir()):
            match = JS_FILE_RE.match(entry.name)
            if not match:
                continue
            name = match.group(1)
            if name in JS_EXCLUDED_NAMES or name in bucket["identifiers"]:
                continue
            bucket["identifiers"][name] = f"js/functions/{entry.name}"

    for cls_name in JS_METHOD_CLASSES:
        cls_file = js_root / "classes" / f"{cls_name}.html"
        if not cls_file.is_file():
            continue
        text = cls_file.read_text(encoding="utf-8", errors="replace")
        for match in JS_METHOD_ID_RE.finditer(text):
            method = match.group(1)
            if method in IGNORED_JS_DOM_IDS or method in JS_EXCLUDED_NAMES:
                continue
            if method not in bucket["identifiers"]:
                bucket["identifiers"][method] = f"js/classes/{cls_name}.html#{method}"

    event_map_file = js_root / "interfaces" / "ExtensionEventMap.html"
    if event_map_file.is_file():
        text = event_map_file.read_text(encoding="utf-8", errors="replace")
        for match in JS_EVENT_ID_RE.finditer(text):
            event_name = match.group(1)
            if event_name in IGNORED_JS_DOM_IDS or event_name.startswith("tsd-"):
                continue
            if event_name not in bucket["strings"]:
                bucket["strings"][event_name] = f"js/interfaces/ExtensionEventMap.html#{event_name}"

    return bucket


def collect_all_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, dict[str, str]]]:
    return {
        "rust": collect_rust_symbols(site_dir),
        "go": collect_go_symbols(site_dir),
        "python": collect_python_symbols(site_dir),
        "ts": collect_js_symbols(site_dir),
    }


def _is_comment(style: str, text: str) -> bool:
    lower_style = style.lower()
    if "font-style:italic" in lower_style or "#637777" in lower_style:
        return True
    stripped = text.lstrip()
    return stripped.startswith(("//", "#", "/*", "*"))


def _is_string_span(style: str, text: str) -> bool:
    lower_style = style.lower()
    if "#ecc48d" in lower_style or "#c96765" in lower_style or "#addb67" in lower_style:
        return True
    stripped = text.strip()
    return bool(QUOTED_RE.match(stripped))


def _link_text_tokens(
    text: str,
    identifiers: dict[str, str],
    prefix: str,
    imports: dict[str, str] | None = None,
) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        start = match.start()
        if start > 0 and text[start - 1] in ('"', "'", "`"):
            return name
        target = None
        if imports:
            target = imports.get(name)
        if not target:
            target = identifiers.get(name)
        if not target:
            return name
        return f'<a class="ec-type-link" href="{prefix}{target}">{name}</a>'

    return IDENT_RE.sub(replace, text)


def _link_string_span(text: str, string_links: dict[str, str], prefix: str) -> str:
    stripped = text.strip()
    if not string_links:
        return text
    # Case 1: whole quoted literal span like "wasm-extension-js" or "requestedSearchResult"
    match = QUOTED_RE.match(stripped)
    if match:
        inner = match.group(2)
        target = string_links.get(inner)
        if target:
            return text.replace(
                inner,
                f'<a class="ec-type-link" href="{prefix}{target}">{inner}</a>',
                1,
            )
    # Case 2: Shiki splits quotes and string body into separate spans
    target = string_links.get(stripped)
    if target:
        return text.replace(
            stripped,
            f'<a class="ec-type-link" href="{prefix}{target}">{stripped}</a>',
            1,
        )
    return text


def _line_plain_text(line_html: str) -> str:
    return re.sub(r"<[^>]+>", "", line_html).lstrip()


def link_html_content(
    html: str,
    symbol_map: dict[str, dict[str, dict[str, str]]],
    prefix: str,
) -> tuple[str, int]:
    total_links = 0

    def rewrite_pre(pre_match: re.Match[str]) -> str:
        nonlocal total_links
        open_tag, raw_lang, body, close_tag = pre_match.groups()
        lang_key = LANG_MAP.get(raw_lang.lower())
        if not lang_key:
            return pre_match.group(0)
        bucket = symbol_map.get(lang_key)
        if not bucket:
            return pre_match.group(0)

        identifiers = bucket["identifiers"]
        string_links = bucket["strings"]
        imports = bucket["imports"]

        def rewrite_line(line_match: re.Match[str]) -> str:
            nonlocal total_links
            line_html = line_match.group(1)
            plain = _line_plain_text(line_html)
            is_import_line = (
                (lang_key == "rust" and plain.startswith(("use ", "pub use ")))
                or (lang_key == "python" and plain.startswith(("from ", "import ")))
            )

            def rewrite_span(span_match: re.Match[str]) -> str:
                nonlocal total_links
                span_open, style, text, span_close = span_match.groups()
                if not text or _is_comment(style, text):
                    return span_match.group(0)
                if _is_string_span(style, text):
                    linked = _link_string_span(text, string_links, prefix)
                else:
                    linked = _link_text_tokens(
                        text,
                        identifiers,
                        prefix,
                        imports if is_import_line else None,
                    )
                if linked == text:
                    return span_match.group(0)
                total_links += linked.count('<a class="ec-type-link"')
                return f"{span_open}{linked}{span_close}"

            return SPAN_RE.sub(rewrite_span, line_html)

        if '<div class="ec-line">' in body:
            return f"{open_tag}{LINE_RE.sub(rewrite_line, body)}{close_tag}"

        def rewrite_span_flat(span_match: re.Match[str]) -> str:
            nonlocal total_links
            span_open, style, text, span_close = span_match.groups()
            if not text or _is_comment(style, text):
                return span_match.group(0)
            if _is_string_span(style, text):
                linked = _link_string_span(text, string_links, prefix)
            else:
                linked = _link_text_tokens(text, identifiers, prefix, None)
            if linked == text:
                return span_match.group(0)
            total_links += linked.count('<a class="ec-type-link"')
            return f"{span_open}{linked}{span_close}"

        return f"{open_tag}{SPAN_RE.sub(rewrite_span_flat, body)}{close_tag}"

    updated = PRE_RE.sub(rewrite_pre, html)
    return updated, total_links


def process_site(site_dir: pathlib.Path) -> int:
    symbol_map = collect_all_symbols(site_dir)
    skip_tops = {"rust", "go", "py", "js", "_astro"}
    total_links = 0

    for html_path in sorted(site_dir.rglob("*.html")):
        rel = html_path.relative_to(site_dir)
        if rel.parts and rel.parts[0] in skip_tops:
            continue
        rel_dir = html_path.parent
        prefix_raw = os.path.relpath(site_dir, rel_dir).replace("\\", "/")
        prefix = "./" if prefix_raw == "." else f"{prefix_raw}/"

        original = html_path.read_text(encoding="utf-8")
        updated, count = link_html_content(original, symbol_map, prefix)
        if count > 0 and updated != original:
            html_path.write_text(updated, encoding="utf-8")
            total_links += count

    return total_links


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Link SDK and protobuf symbols inside Starlight code blocks."
    )
    parser.add_argument(
        "--site-dir",
        required=True,
        type=pathlib.Path,
        help="Path to the assembled documentation site directory.",
    )
    args = parser.parse_args()
    process_site(args.site_dir)


if __name__ == "__main__":
    main()
