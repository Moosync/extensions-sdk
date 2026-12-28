"""Post-processes generated Starlight HTML to link SDK/protobuf types inside code blocks."""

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

PYTHON_EXCLUDED_TYPES = {
    "CustomPrint",
}

JS_SUBDIRS = ("classes", "interfaces", "enums", "types")

JS_EXCLUDED_TYPES = {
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

SPAN_RE = re.compile(r'(<span\b[^>]*\bstyle="([^"]*)"[^>]*>)([^<]*)(</span>)')

IDENT_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]{2,})\b")

RUST_FILE_RE = re.compile(r"^(?:struct|enum|trait|type)\.([A-Z][A-Za-z0-9_]+)\.html$")
GO_TYPE_RE = re.compile(r'id="type-([A-Z][A-Za-z0-9_]+)"')
PY_ID_RE = re.compile(r'id="([A-Z][A-Za-z0-9_]+)"')
JS_FILE_RE = re.compile(r"^([A-Z][A-Za-z0-9_]+)\.html$")


def collect_rust_symbols(site_dir: pathlib.Path) -> dict[str, str]:
    symbols: dict[str, str] = {}
    rust_root = site_dir / "rust" / "moosync_edk"
    if not rust_root.is_dir():
        return symbols
    for subdir in RUST_SUBDIRS:
        folder = rust_root / subdir
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            match = RUST_FILE_RE.match(entry.name)
            if not match:
                continue
            name = match.group(1)
            if name in RUST_EXCLUDED_TYPES or name in symbols:
                continue
            symbols[name] = f"rust/moosync_edk/{subdir}/{entry.name}"
    return symbols


def collect_go_symbols(site_dir: pathlib.Path) -> dict[str, str]:
    symbols: dict[str, str] = {}
    go_index = site_dir / "go" / "index.html"
    if not go_index.is_file():
        return symbols
    text = go_index.read_text(encoding="utf-8", errors="replace")
    for match in GO_TYPE_RE.finditer(text):
        name = match.group(1)
        if name not in symbols:
            symbols[name] = f"go/index.html#type-{name}"
    return symbols


def collect_python_symbols(site_dir: pathlib.Path) -> dict[str, str]:
    symbols: dict[str, str] = {}
    py_root = site_dir / "py"
    if not py_root.is_dir():
        return symbols
    html_files = sorted(
        py_root.rglob("*.html"),
        key=lambda p: (str(p.relative_to(py_root)) == "moosync_edk.html", str(p)),
    )
    for html_file in html_files:
        rel = html_file.relative_to(py_root).as_posix()
        text = html_file.read_text(encoding="utf-8", errors="replace")
        for match in PY_ID_RE.finditer(text):
            name = match.group(1)
            if name in PYTHON_EXCLUDED_TYPES or name in symbols:
                continue
            symbols[name] = f"py/{rel}#{name}"
    return symbols


def collect_js_symbols(site_dir: pathlib.Path) -> dict[str, str]:
    symbols: dict[str, str] = {}
    js_root = site_dir / "js"
    if not js_root.is_dir():
        return symbols
    for subdir in JS_SUBDIRS:
        folder = js_root / subdir
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            match = JS_FILE_RE.match(entry.name)
            if not match:
                continue
            name = match.group(1)
            if name in JS_EXCLUDED_TYPES or name in symbols:
                continue
            symbols[name] = f"js/{subdir}/{entry.name}"
    return symbols


def collect_all_symbols(site_dir: pathlib.Path) -> dict[str, dict[str, str]]:
    return {
        "rust": collect_rust_symbols(site_dir),
        "go": collect_go_symbols(site_dir),
        "python": collect_python_symbols(site_dir),
        "ts": collect_js_symbols(site_dir),
    }


def _is_comment_or_string(style: str, text: str) -> bool:
    lower_style = style.lower()
    if "font-style:italic" in lower_style or "#637777" in lower_style:
        return True
    if "#ecc48d" in lower_style or "#c96765" in lower_style:
        return True
    stripped = text.lstrip()
    if stripped.startswith(("//", "#", "/*", "*", '"', "'", "`")):
        return True
    return False


def _link_text_tokens(text: str, symbols: dict[str, str], prefix: str) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        target = symbols.get(name)
        if not target:
            return name
        start = match.start()
        if start > 0 and text[start - 1] in ('"', "'", "`"):
            return name
        return f'<a class="ec-type-link" href="{prefix}{target}">{name}</a>'

    return IDENT_RE.sub(replace, text)


def link_html_content(
    html: str,
    symbol_map: dict[str, dict[str, str]],
    prefix: str,
) -> tuple[str, int]:
    total_links = 0

    def rewrite_pre(pre_match: re.Match[str]) -> str:
        nonlocal total_links
        open_tag, raw_lang, body, close_tag = pre_match.groups()
        lang_key = LANG_MAP.get(raw_lang.lower())
        if not lang_key:
            return pre_match.group(0)
        symbols = symbol_map.get(lang_key)
        if not symbols:
            return pre_match.group(0)

        def rewrite_span(span_match: re.Match[str]) -> str:
            nonlocal total_links
            span_open, style, text, span_close = span_match.groups()
            if not text or _is_comment_or_string(style, text):
                return span_match.group(0)
            linked = _link_text_tokens(text, symbols, prefix)
            if linked == text:
                return span_match.group(0)
            total_links += linked.count('<a class="ec-type-link"')
            return f"{span_open}{linked}{span_close}"

        return f"{open_tag}{SPAN_RE.sub(rewrite_span, body)}{close_tag}"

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
        description="Link SDK and protobuf type names inside Starlight code blocks."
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
