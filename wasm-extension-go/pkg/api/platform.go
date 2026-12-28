package api

import (
	pdk "github.com/extism/go-pdk"
)

// PlatformInfo describes the host operating system and CPU architecture.
type PlatformInfo struct {
	OS   string
	Arch string
}

// GetPlatform reads the host OS and architecture from Extism plugin config.
func GetPlatform() PlatformInfo {
	osVal, ok := pdk.GetConfig("os")
	if !ok || osVal == "" {
		osVal = "unknown"
	}
	archVal, ok := pdk.GetConfig("arch")
	if !ok || archVal == "" {
		archVal = "unknown"
	}
	return PlatformInfo{
		OS:   osVal,
		Arch: archVal,
	}
}
