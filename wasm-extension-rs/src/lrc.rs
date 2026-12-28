use songs_proto::moosync::types::{LyricLine, Lyrics};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum LrcParseError {
    Empty,
}

impl std::fmt::Display for LrcParseError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            LrcParseError::Empty => write!(f, "LRC content is empty"),
        }
    }
}

impl std::error::Error for LrcParseError {}

/// Parses standard LRC content or plain lyrics into a `Lyrics` proto.
/// Returns `Ok(Lyrics)` or `Err(LrcParseError::Empty)` if input contains no text.
#[tracing::instrument(level = "debug", skip_all)]
pub fn parse_lrc(lrc_text: &str) -> Result<Lyrics, LrcParseError> {
    let trimmed = lrc_text.trim();
    if trimmed.is_empty() {
        return Err(LrcParseError::Empty);
    }

    let mut synced_lines = Vec::new();
    let mut plain_lines = Vec::new();

    for line in trimmed.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }

        let mut remaining = line;
        let mut timestamps = Vec::new();

        while remaining.starts_with('[') {
            if let Some(close_idx) = remaining.find(']') {
                let tag = &remaining[1..close_idx];
                if let Some(ms) = parse_lrc_timestamp(tag) {
                    timestamps.push(ms);
                    remaining = &remaining[close_idx + 1..];
                } else if tag.contains(':')
                    && !tag.chars().next().is_some_and(|c| c.is_ascii_digit())
                {
                    remaining = &remaining[close_idx + 1..];
                } else {
                    break;
                }
            } else {
                break;
            }
        }

        let text = strip_inline_lrc_tags(remaining);
        if !timestamps.is_empty() {
            for time_ms in timestamps {
                synced_lines.push(LyricLine {
                    text: text.clone(),
                    time_ms,
                });
            }
        } else if synced_lines.is_empty() && !text.is_empty() {
            plain_lines.push(LyricLine { text, time_ms: 0 });
        }
    }

    let is_synced = !synced_lines.is_empty();
    let lines = if is_synced {
        synced_lines.sort_by_key(|l| l.time_ms);
        synced_lines
    } else {
        plain_lines
    };

    Ok(Lyrics {
        lines,
        is_synced,
        ..Default::default()
    })
}

fn strip_inline_lrc_tags(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    let mut rest = input.trim();
    while let Some(open_idx) = rest.find('<') {
        if let Some(rel_close) = rest[open_idx + 1..].find('>') {
            let tag = &rest[open_idx + 1..open_idx + 1 + rel_close];
            if parse_lrc_timestamp(tag).is_some() {
                out.push_str(&rest[..open_idx]);
                rest = &rest[open_idx + 1 + rel_close + 1..];
                continue;
            }
        }
        out.push_str(&rest[..open_idx + 1]);
        rest = &rest[open_idx + 1..];
    }
    out.push_str(rest);
    out.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn parse_lrc_timestamp(tag: &str) -> Option<i64> {
    let (min_str, sec_part) = tag.split_once(':')?;
    if min_str.is_empty() || !min_str.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let minutes: i64 = min_str.parse().ok()?;

    let (sec_str, frac_opt) = match sec_part.split_once('.') {
        Some((s, f)) => (s, Some(f)),
        None => (sec_part, None),
    };
    if sec_str.is_empty() || !sec_str.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let seconds: i64 = sec_str.parse().ok()?;

    let millis: i64 = if let Some(frac) = frac_opt {
        if frac.is_empty() || !frac.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        match frac.len() {
            1 => frac.parse::<i64>().ok()? * 100,
            2 => frac.parse::<i64>().ok()? * 10,
            3 => frac.parse::<i64>().ok()?,
            _ => frac[..3].parse::<i64>().ok()?,
        }
    } else {
        0
    };

    Some(minutes * 60_000 + seconds * 1_000 + millis)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_parse_lrc_empty() {
        assert!(parse_lrc("").is_err());
        assert!(parse_lrc("   \n\t  ").is_err());
    }

    #[test]
    fn test_parse_lrc_synced() {
        let lrc = "[00:12.50]Line 1\n[00:15.80]Line 2\n[01:02.00]Line 3";
        let lyrics = parse_lrc(lrc).unwrap();
        assert!(lyrics.is_synced);
        assert_eq!(lyrics.lines.len(), 3);
        assert_eq!(lyrics.lines[0].text, "Line 1");
        assert_eq!(lyrics.lines[0].time_ms, 12500);
        assert_eq!(lyrics.lines[1].text, "Line 2");
        assert_eq!(lyrics.lines[1].time_ms, 15800);
        assert_eq!(lyrics.lines[2].text, "Line 3");
        assert_eq!(lyrics.lines[2].time_ms, 62000);
    }

    #[test]
    fn test_parse_lrc_metadata_and_multiple_timestamps() {
        let lrc = "[ti:Song Title]\n[ar:Artist Name]\n[00:01.00][00:05.00]Repeated line";
        let lyrics = parse_lrc(lrc).unwrap();
        assert!(lyrics.is_synced);
        assert_eq!(lyrics.lines.len(), 2);
        assert_eq!(lyrics.lines[0].time_ms, 1000);
        assert_eq!(lyrics.lines[0].text, "Repeated line");
        assert_eq!(lyrics.lines[1].time_ms, 5000);
        assert_eq!(lyrics.lines[1].text, "Repeated line");
    }

    #[test]
    fn test_parse_lrc_plain() {
        let plain = "First line\nSecond line\nThird line";
        let lyrics = parse_lrc(plain).unwrap();
        assert!(!lyrics.is_synced);
        assert_eq!(lyrics.lines.len(), 3);
        assert_eq!(lyrics.lines[0].text, "First line");
        assert_eq!(lyrics.lines[0].time_ms, 0);
    }

    #[test]
    fn test_parse_lrc_drops_leading_plain_lines_when_synced() {
        let lrc = "Intro header\n[00:05.00]Second\n[00:01.00]First <00:01.50>word";
        let lyrics = parse_lrc(lrc).unwrap();
        assert!(lyrics.is_synced);
        assert_eq!(lyrics.lines.len(), 2);
        assert_eq!(lyrics.lines[0].time_ms, 1000);
        assert_eq!(lyrics.lines[0].text, "First word");
        assert_eq!(lyrics.lines[1].time_ms, 5000);
        assert_eq!(lyrics.lines[1].text, "Second");
    }

    #[test]
    fn test_parse_lrc_timestamp() {
        assert_eq!(parse_lrc_timestamp("00:01.50"), Some(1500));
        assert_eq!(parse_lrc_timestamp("01:30.123"), Some(90123));
        assert_eq!(parse_lrc_timestamp("02:00.5"), Some(120500));
        assert_eq!(parse_lrc_timestamp("120:00.00"), Some(7_200_000));
        assert_eq!(parse_lrc_timestamp("00:00.00"), Some(0));
        assert_eq!(parse_lrc_timestamp("00:01.1234"), Some(1123));
        assert_eq!(parse_lrc_timestamp("00:01.éééé"), None);
        assert_eq!(parse_lrc_timestamp("00:01.12abc"), None);
        assert_eq!(parse_lrc_timestamp("invalid"), None);
        assert_eq!(parse_lrc_timestamp("ti:Title"), None);
    }
}
