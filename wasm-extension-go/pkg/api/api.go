package api

import (
	"fmt"
	"net/http"
	"time"

	pdk "github.com/extism/go-pdk"
	pdkhttp "github.com/extism/go-pdk/http"
	"google.golang.org/protobuf/proto"
	"google.golang.org/protobuf/types/known/durationpb"

	extensions "github.com/moosync/moosync/types/extensions"
)

var extension any

func RegisterExtension(ext any) {
	extension = ext
}

//go:wasmimport extism:host/user send_main_command
func send_main_command(uint64) uint64

func DispatchMainCommand(cmd *extensions.MainCommand) (*extensions.MainCommandResponse, error) {
	cmdBytes, err := proto.Marshal(cmd)
	if err != nil {
		return nil, err
	}

	mem := pdk.AllocateBytes(cmdBytes)
	defer mem.Free()
	ptr := send_main_command(mem.Offset())
	resMem := pdk.FindMemory(ptr)

	res := &extensions.MainCommandResponse{}
	if err := proto.Unmarshal(resMem.ReadBytes(), res); err != nil {
		return nil, err
	}

	if errResp, ok := res.Response.(*extensions.MainCommandResponse_Error); ok {
		return nil, fmt.Errorf("Host error: %s", errResp.Error.Message)
	}

	return res, nil
}

func LogTrace(format string, args ...any) {
	pdk.Log(pdk.LogTrace, fmt.Sprintf(format, args...))
}

func LogDebug(format string, args ...any) {
	pdk.Log(pdk.LogDebug, fmt.Sprintf(format, args...))
}

func LogInfo(format string, args ...any) {
	pdk.Log(pdk.LogInfo, fmt.Sprintf(format, args...))
}

func LogWarn(format string, args ...any) {
	pdk.Log(pdk.LogWarn, fmt.Sprintf(format, args...))
}

func LogError(format string, args ...any) {
	pdk.Log(pdk.LogError, fmt.Sprintf(format, args...))
}

func EnableHttp() {
	http.DefaultTransport = &pdkhttp.HTTPTransport{}
}

func init() {
	// Force export of handle_extension_command to prevent dead code elimination
	_ = handle_extension_command
}

// DurationToProto converts a native time.Duration to a protobuf duration.
func DurationToProto(d time.Duration) *durationpb.Duration {
	return durationpb.New(d)
}

// ProtoToDuration converts a protobuf duration to a native time.Duration.
func ProtoToDuration(d *durationpb.Duration) time.Duration {
	if d == nil {
		return 0
	}
	return d.AsDuration()
}

// UnixTimestamp returns the current host Unix timestamp in seconds.
func UnixTimestamp() (uint64, error) {
	resp, err := SystemTime(&extensions.SystemTimeRequest{})
	if err != nil {
		return 0, err
	}
	return resp.Timestamp, nil
}

// IsOnline returns whether the host currently reports network connectivity.
// Fails open (true) with an error log if the host RPC fails.
func IsOnline() bool {
	resp, err := GetNetworkStatus(&extensions.GetNetworkStatusRequest{})
	if err != nil {
		LogError("Failed to query network status: %v", err)
		return true
	}
	return resp.IsOnline
}
