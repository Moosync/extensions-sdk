package api

import (
	"errors"
	"sort"
	"strconv"
	"strings"

	songs "github.com/moosync/moosync/types/songs"
)

func isASCIIOnlyDigits(s string) bool {
	if len(s) == 0 {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}

func parseLrcTimestamp(tag string) (int64, bool) {
	minStr, secPart, ok := strings.Cut(tag, ":")
	if !ok || !isASCIIOnlyDigits(minStr) {
		return 0, false
	}
	min, err := strconv.ParseInt(minStr, 10, 64)
	if err != nil {
		return 0, false
	}
	secStr, fracStr, hasFrac := strings.Cut(secPart, ".")
	if !isASCIIOnlyDigits(secStr) {
		return 0, false
	}
	sec, err := strconv.ParseInt(secStr, 10, 64)
	if err != nil {
		return 0, false
	}
	var millis int64
	if hasFrac {
		if !isASCIIOnlyDigits(fracStr) {
			return 0, false
		}
		if len(fracStr) > 3 {
			fracStr = fracStr[:3]
		}
		val, err := strconv.ParseInt(fracStr, 10, 64)
		if err != nil {
			return 0, false
		}
		switch len(fracStr) {
		case 1:
			millis = val * 100
		case 2:
			millis = val * 10
		default:
			millis = val
		}
	}
	return min*60000 + sec*1000 + millis, true
}

func stripInlineLrcTags(input string) string {
	var out strings.Builder
	rest := strings.TrimSpace(input)
	for {
		openIdx := strings.IndexByte(rest, '<')
		if openIdx == -1 {
			out.WriteString(rest)
			break
		}
		relClose := strings.IndexByte(rest[openIdx+1:], '>')
		if relClose != -1 {
			tag := rest[openIdx+1 : openIdx+1+relClose]
			if _, ok := parseLrcTimestamp(tag); ok {
				out.WriteString(rest[:openIdx])
				rest = rest[openIdx+1+relClose+1:]
				continue
			}
		}
		out.WriteString(rest[:openIdx+1])
		rest = rest[openIdx+1:]
	}
	return strings.Join(strings.Fields(out.String()), " ")
}

func ParseLrc(lrcText string) (*songs.Lyrics, error) {
	trimmed := strings.TrimSpace(lrcText)
	if len(trimmed) == 0 {
		return nil, errors.New("empty LRC text")
	}

	var syncedLines []*songs.LyricLine
	var plainLines []*songs.LyricLine

	for _, rawLine := range strings.Split(trimmed, "\n") {
		line := strings.TrimSpace(rawLine)
		if len(line) == 0 {
			continue
		}

		remaining := line
		var timestamps []int64

		for strings.HasPrefix(remaining, "[") {
			closeIdx := strings.Index(remaining, "]")
			if closeIdx == -1 {
				break
			}
			tag := remaining[1:closeIdx]
			if ms, ok := parseLrcTimestamp(tag); ok {
				timestamps = append(timestamps, ms)
				remaining = remaining[closeIdx+1:]
			} else if strings.Contains(tag, ":") && (len(tag) == 0 || tag[0] < '0' || tag[0] > '9') {
				remaining = remaining[closeIdx+1:]
			} else {
				break
			}
		}

		text := stripInlineLrcTags(remaining)
		if len(timestamps) > 0 {
			for _, ms := range timestamps {
				syncedLines = append(syncedLines, &songs.LyricLine{
					Text:   text,
					TimeMs: ms,
				})
			}
		} else if len(syncedLines) == 0 && len(text) > 0 {
			plainLines = append(plainLines, &songs.LyricLine{
				Text:   text,
				TimeMs: 0,
			})
		}
	}

	isSynced := len(syncedLines) > 0
	var lines []*songs.LyricLine
	if isSynced {
		sort.SliceStable(syncedLines, func(i, j int) bool {
			return syncedLines[i].TimeMs < syncedLines[j].TimeMs
		})
		lines = syncedLines
	} else {
		lines = plainLines
	}

	return &songs.Lyrics{
		Lines:    lines,
		IsSynced: isSynced,
	}, nil
}
