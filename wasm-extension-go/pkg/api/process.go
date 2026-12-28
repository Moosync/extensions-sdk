package api

import (
	"sync"

	extensions "github.com/moosync/moosync/types/extensions"
)

type ChildProcess struct {
	ID  uint64
	PID uint32
}

type processHandlers struct {
	onStdout func([]byte)
	onStderr func([]byte)
	onExit   func(int32)
}

var (
	processHandlersMu   sync.Mutex
	processHandlersMap  = make(map[uint64]*processHandlers)
	defaultChildProcess = &ChildProcess{}
)

func SpawnProcess(path string, args []string, env map[string]string) (*ChildProcess, error) {
	resp, err := HostSpawnProcess(&extensions.SpawnProcessRequest{
		Path: path,
		Args: args,
		Env:  env,
	})
	if err != nil {
		return nil, err
	}
	return &ChildProcess{
		ID:  resp.ProcessId,
		PID: resp.Pid,
	}, nil
}

func updateProcessHandler(id uint64, fn func(*processHandlers)) {
	processHandlersMu.Lock()
	defer processHandlersMu.Unlock()
	entry, ok := processHandlersMap[id]
	if !ok {
		entry = &processHandlers{}
		processHandlersMap[id] = entry
	}
	fn(entry)
}

// OnStdout registers a callback for debounced stdout chunks from the host.
func (p *ChildProcess) OnStdout(cb func([]byte)) {
	updateProcessHandler(p.ID, func(entry *processHandlers) {
		entry.onStdout = cb
	})
}

// OnStderr registers a callback for debounced stderr chunks from the host.
func (p *ChildProcess) OnStderr(cb func([]byte)) {
	updateProcessHandler(p.ID, func(entry *processHandlers) {
		entry.onStderr = cb
	})
}

// OnExit registers a callback invoked with the exit code when the process terminates.
func (p *ChildProcess) OnExit(cb func(int32)) {
	updateProcessHandler(p.ID, func(entry *processHandlers) {
		entry.onExit = cb
	})
}

// Remove unregisters all callbacks associated with this child process.
func (p *ChildProcess) Remove() {
	processHandlersMu.Lock()
	defer processHandlersMu.Unlock()
	delete(processHandlersMap, p.ID)
}

func (c *ChildProcess) WriteStdin(data []byte) (uint64, error) {
	resp, err := HostWriteProcessStdin(&extensions.WriteProcessStdinRequest{
		ProcessId: c.ID,
		Data:      data,
	})
	if err != nil {
		return 0, err
	}
	return resp.BytesWritten, nil
}

func (c *ChildProcess) ReadStdout(maxBytes uint64) ([]byte, error) {
	var max *uint64
	if maxBytes > 0 {
		max = &maxBytes
	}
	resp, err := HostReadProcessStdout(&extensions.ReadProcessStdoutRequest{
		ProcessId: c.ID,
		MaxBytes:  max,
	})
	if err != nil {
		return nil, err
	}
	return resp.Data, nil
}

func (c *ChildProcess) ReadStdoutString(maxBytes uint64) (string, error) {
	bytes, err := c.ReadStdout(maxBytes)
	if err != nil {
		return "", err
	}
	return string(bytes), nil
}

func (c *ChildProcess) Kill() (bool, error) {
	c.Remove()
	resp, err := HostKillProcess(&extensions.KillProcessRequest{
		ProcessId: c.ID,
	})
	if err != nil {
		return false, err
	}
	return resp.Success, nil
}

func (c *ChildProcess) GetStatus() (bool, *int32, error) {
	resp, err := HostGetProcessStatus(&extensions.GetProcessStatusRequest{
		ProcessId: c.ID,
	})
	if err != nil {
		return false, nil, err
	}
	return resp.IsRunning, resp.ExitCode, nil
}

func (*ChildProcess) handleEvent(req *extensions.ProcessEventRequest) {
	if req == nil {
		return
	}
	switch ev := req.Event.(type) {
	case *extensions.ProcessEventRequest_Output:
		if ev.Output == nil {
			return
		}
		processHandlersMu.Lock()
		var onStdout func([]byte)
		var onStderr func([]byte)
		if entry, ok := processHandlersMap[req.ProcessId]; ok {
			onStdout = entry.onStdout
			onStderr = entry.onStderr
		}
		processHandlersMu.Unlock()
		if len(ev.Output.Stdout) > 0 && onStdout != nil {
			onStdout(ev.Output.Stdout)
		}
		if len(ev.Output.Stderr) > 0 && onStderr != nil {
			onStderr(ev.Output.Stderr)
		}
	case *extensions.ProcessEventRequest_Exited:
		processHandlersMu.Lock()
		var cb func(int32)
		if entry, ok := processHandlersMap[req.ProcessId]; ok {
			cb = entry.onExit
			delete(processHandlersMap, req.ProcessId)
		}
		processHandlersMu.Unlock()
		if cb != nil {
			cb(ev.Exited)
		}
	}
}
