"""LRC lyric text parser returning protobuf `Lyrics` messages."""

import re
from core.types.protos import songs_pb2

_WHITESPACE_RE = re.compile(r"\s+")


def _parse_lrc_timestamp(tag: str) -> int | None:
    if ":" not in tag:
        return None
    parts = tag.split(":")
    if len(parts) != 2:
        return None
    min_str, sec_part = parts
    if not min_str.isascii() or not min_str.isdigit():
        return None
    minutes = int(min_str)

    if "." in sec_part:
        sec_parts = sec_part.split(".")
        if len(sec_parts) != 2:
            return None
        sec_str, frac_str = sec_parts
        if not sec_str.isascii() or not sec_str.isdigit():
            return None
        if not frac_str.isascii() or not frac_str.isdigit():
            return None
        if len(frac_str) == 1:
            millis = int(frac_str) * 100
        elif len(frac_str) == 2:
            millis = int(frac_str) * 10
        else:
            millis = int(frac_str[:3])
    else:
        sec_str = sec_part
        if not sec_str.isascii() or not sec_str.isdigit():
            return None
        millis = 0

    seconds = int(sec_str)
    return minutes * 60000 + seconds * 1000 + millis


def _strip_inline_lrc_tags(text: str) -> str:
    out: list[str] = []
    rest = text.strip()
    while True:
        open_idx = rest.find("<")
        if open_idx == -1:
            out.append(rest)
            break
        close_idx = rest.find(">", open_idx + 1)
        if close_idx != -1:
            tag = rest[open_idx + 1 : close_idx]
            if _parse_lrc_timestamp(tag) is not None:
                out.append(rest[:open_idx])
                rest = rest[close_idx + 1 :]
                continue
        out.append(rest[: open_idx + 1])
        rest = rest[open_idx + 1 :]
    return _WHITESPACE_RE.sub(" ", "".join(out).strip())


def parse_lrc(lrc_text: str) -> songs_pb2.Lyrics:
    """Parses standard LRC content or plain lyrics into a Lyrics proto."""
    trimmed = lrc_text.strip()
    if not trimmed:
        raise ValueError("Empty LRC text")

    synced_lines: list[songs_pb2.LyricLine] = []
    plain_lines: list[songs_pb2.LyricLine] = []

    for raw_line in trimmed.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        remaining = line
        timestamps: list[int] = []

        while remaining.startswith("["):
            close_idx = remaining.find("]")
            if close_idx == -1:
                break
            tag = remaining[1:close_idx]
            ms = _parse_lrc_timestamp(tag)
            if ms is not None:
                timestamps.append(ms)
                remaining = remaining[close_idx + 1 :]
            elif ":" in tag and (not tag or not tag[0].isdigit()):
                remaining = remaining[close_idx + 1 :]
            else:
                break

        text = _strip_inline_lrc_tags(remaining)
        if timestamps:
            for time_ms in timestamps:
                synced_lines.append(songs_pb2.LyricLine(text=text, time_ms=time_ms))
        elif not synced_lines and text:
            plain_lines.append(songs_pb2.LyricLine(text=text, time_ms=0))

    is_synced = bool(synced_lines)
    if is_synced:
        synced_lines.sort(key=lambda l: l.time_ms)
        lines = synced_lines
    else:
        lines = plain_lines

    return songs_pb2.Lyrics(lines=lines, is_synced=is_synced)
