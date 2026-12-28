import { LyricLine, Lyrics } from "./protos/songs_pb.js";

const DIGITS_ONLY = /^\d+$/;

function stripInlineLrcTags(input: string): string {
  let out = "";
  let rest = input.trim();
  while (true) {
    const openIdx = rest.indexOf("<");
    if (openIdx === -1) {
      out += rest;
      break;
    }
    const relClose = rest.indexOf(">", openIdx + 1);
    if (relClose !== -1) {
      const tag = rest.slice(openIdx + 1, relClose);
      if (parseLrcTimestamp(tag) !== null) {
        out += rest.slice(0, openIdx);
        rest = rest.slice(relClose + 1);
        continue;
      }
    }
    out += rest.slice(0, openIdx + 1);
    rest = rest.slice(openIdx + 1);
  }
  return out.trim().replace(/\s+/g, " ");
}

/**
 * Parses LRC-formatted lyric text into a structured {@link Lyrics} protobuf message.
 */
export function parseLrc(lrcText: string): Lyrics {
  const trimmed = lrcText.trim();
  if (!trimmed) {
    throw new Error("Empty LRC text");
  }

  const syncedLines: LyricLine[] = [];
  const plainLines: LyricLine[] = [];

  for (const rawLine of trimmed.split("\n")) {
    const line = rawLine.trim();
    if (!line) continue;

    let remaining = line;
    const timestamps: bigint[] = [];

    while (remaining.startsWith("[")) {
      const closeIdx = remaining.indexOf("]");
      if (closeIdx === -1) break;
      const tag = remaining.slice(1, closeIdx);
      const ms = parseLrcTimestamp(tag);
      if (ms !== null) {
        timestamps.push(ms);
        remaining = remaining.slice(closeIdx + 1);
      } else if (tag.includes(":") && !/^\d/.test(tag)) {
        remaining = remaining.slice(closeIdx + 1);
      } else {
        break;
      }
    }

    const text = stripInlineLrcTags(remaining);
    if (timestamps.length > 0) {
      for (const timeMs of timestamps) {
        syncedLines.push(new LyricLine({ text, timeMs }));
      }
    } else if (syncedLines.length === 0 && text.length > 0) {
      plainLines.push(new LyricLine({ text, timeMs: 0n }));
    }
  }

  const isSynced = syncedLines.length > 0;
  if (isSynced) {
    syncedLines.sort((a, b) => Number(a.timeMs - b.timeMs));
  }

  return new Lyrics({
    lines: isSynced ? syncedLines : plainLines,
    isSynced,
  });
}

/**
 * Parses an LRC timestamp tag (`MM:SS`, `MM:SS.xx`, or `MM:SS.xxx`) into milliseconds.
 *
 * Returns `null` when `tag` is not a valid timestamp.
 */
export function parseLrcTimestamp(tag: string): bigint | null {
  const colonIdx = tag.indexOf(":");
  if (colonIdx === -1 || tag.indexOf(":", colonIdx + 1) !== -1) return null;
  const minStr = tag.slice(0, colonIdx);
  if (!DIGITS_ONLY.test(minStr)) return null;
  const min = Number(minStr);

  const secPart = tag.slice(colonIdx + 1);
  const dotIdx = secPart.indexOf(".");
  if (dotIdx !== -1 && secPart.indexOf(".", dotIdx + 1) !== -1) return null;

  const secStr = dotIdx === -1 ? secPart : secPart.slice(0, dotIdx);
  if (!DIGITS_ONLY.test(secStr)) return null;
  const sec = Number(secStr);

  let millis = 0;
  if (dotIdx !== -1) {
    const frac = secPart.slice(dotIdx + 1);
    if (!DIGITS_ONLY.test(frac)) return null;
    if (frac.length === 1) millis = Number(frac) * 100;
    else if (frac.length === 2) millis = Number(frac) * 10;
    else millis = Number(frac.slice(0, 3));
  }

  return BigInt(min * 60000 + sec * 1000 + millis);
}
