// Moosync
// Copyright (C) 2024, 2025  Moosync <support@moosync.app>
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <http://www.gnu.org/licenses/>.

//! Spawn and control permitted native child processes on the host.
//!
//! Executables must be declared in `binaries` with a matching directory in
//! `allowed_paths`. Dropping a [`ChildProcess`] kills the running host process
//! and removes its callbacks.

use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, LazyLock, Mutex};

use extensions_proto::moosync::types::{
    GetProcessStatusRequest, ProcessEventRequest, ReadProcessStdoutRequest, SpawnProcessRequest,
    WriteProcessStdinRequest, process_event_request,
};
#[cfg(not(test))]
use extensions_proto::moosync::types::KillProcessRequest;

use crate::api::{self, MoosyncResult};
use crate::handler::MoosyncError;

type OutputCallback = Arc<dyn Fn(&[u8]) + Send + Sync>;
type ExitCallback = Arc<dyn Fn(i32) + Send + Sync>;

#[derive(Default)]
struct ProcessHandlers {
    on_stdout: Option<OutputCallback>,
    on_stderr: Option<OutputCallback>,
    on_exit: Option<ExitCallback>,
    terminated: Option<Arc<AtomicBool>>,
}

static PROCESS_HANDLERS: LazyLock<Mutex<HashMap<u64, ProcessHandlers>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));

#[cfg(test)]
static TEST_KILLED_IDS: LazyLock<Mutex<Vec<u64>>> = LazyLock::new(|| Mutex::new(Vec::new()));

fn remove_process_handlers(process_id: u64) {
    let mut handlers = PROCESS_HANDLERS.lock().unwrap();
    handlers.remove(&process_id);
}

#[cfg(not(test))]
fn kill_process_on_host(process_id: u64) -> MoosyncResult<bool> {
    let req = KillProcessRequest { process_id };
    let resp = api::host_kill_process(req)?;
    Ok(resp.success)
}

#[cfg(test)]
fn kill_process_on_host(process_id: u64) -> MoosyncResult<bool> {
    TEST_KILLED_IDS.lock().unwrap().push(process_id);
    Ok(true)
}

/// Handle to a child process managed by the host.
///
/// Implements [`Drop`] to remove registered callbacks and terminate the process
/// on the host if it has not already exited or been killed.
pub struct ChildProcess {
    /// Host-assigned logical process handle ID.
    pub id: usize,
    /// Operating system process ID reported by the host.
    pub pid: u32,
    terminated: Arc<AtomicBool>,
}

impl ChildProcess {
    fn new(id: usize, pid: u32) -> Self {
        let terminated = Arc::new(AtomicBool::new(false));
        let mut handlers = PROCESS_HANDLERS.lock().unwrap();
        let entry = handlers.entry(id as u64).or_default();
        entry.terminated = Some(Arc::clone(&terminated));
        Self {
            id,
            pid,
            terminated,
        }
    }

    pub(crate) fn handle_event(req: ProcessEventRequest) {
        let process_id = req.process_id;
        match req.event {
            Some(process_event_request::Event::Output(output)) => {
                let (on_stdout, on_stderr) = {
                    let handlers = PROCESS_HANDLERS.lock().unwrap();
                    handlers
                        .get(&process_id)
                        .map(|entry| (entry.on_stdout.clone(), entry.on_stderr.clone()))
                        .unwrap_or((None, None))
                };
                if !output.stdout.is_empty()
                    && let Some(cb) = on_stdout
                {
                    cb(&output.stdout);
                }
                if !output.stderr.is_empty()
                    && let Some(cb) = on_stderr
                {
                    cb(&output.stderr);
                }
            }
            Some(process_event_request::Event::Exited(code)) => {
                let removed = {
                    let mut handlers = PROCESS_HANDLERS.lock().unwrap();
                    handlers.remove(&process_id)
                };
                if let Some(entry) = removed {
                    if let Some(flag) = entry.terminated {
                        flag.store(true, Ordering::SeqCst);
                    }
                    if let Some(cb) = entry.on_exit {
                        cb(code);
                    }
                }
            }
            None => {}
        }
    }

    fn update_handlers(&self, f: impl FnOnce(&mut ProcessHandlers)) {
        let mut handlers = PROCESS_HANDLERS.lock().unwrap();
        let entry = handlers.entry(self.id as u64).or_default();
        f(entry);
    }

    /// Registers a callback for debounced stdout chunks from the host.
    pub fn on_stdout<F>(&self, callback: F)
    where
        F: Fn(&[u8]) + Send + Sync + 'static,
    {
        self.update_handlers(|entry| entry.on_stdout = Some(Arc::new(callback)));
    }

    /// Registers a callback for debounced stderr chunks from the host.
    pub fn on_stderr<F>(&self, callback: F)
    where
        F: Fn(&[u8]) + Send + Sync + 'static,
    {
        self.update_handlers(|entry| entry.on_stderr = Some(Arc::new(callback)));
    }

    /// Registers a callback invoked with the exit code when the process exits.
    pub fn on_exit<F>(&self, callback: F)
    where
        F: Fn(i32) + Send + Sync + 'static,
    {
        self.update_handlers(|entry| entry.on_exit = Some(Arc::new(callback)));
    }

    /// Writes `data` to the process's stdin and returns the bytes written.
    pub fn write_stdin(&self, data: &[u8]) -> MoosyncResult<u64> {
        let req = WriteProcessStdinRequest {
            process_id: self.id as u64,
            data: data.to_vec(),
        };
        let resp = api::host_write_process_stdin(req)?;
        Ok(resp.bytes_written)
    }

    /// Reads buffered stdout bytes from the process, optionally capped at `max_bytes`.
    pub fn read_stdout(&self, max_bytes: Option<u64>) -> MoosyncResult<Vec<u8>> {
        let req = ReadProcessStdoutRequest {
            process_id: self.id as u64,
            max_bytes,
        };
        let resp = api::host_read_process_stdout(req)?;
        Ok(resp.data)
    }

    /// Reads buffered stdout bytes and decodes them as UTF-8.
    pub fn read_stdout_string(&self, max_bytes: Option<u64>) -> MoosyncResult<String> {
        let bytes = self.read_stdout(max_bytes)?;
        String::from_utf8(bytes).map_err(|e| MoosyncError::String(e.to_string()))
    }

    /// Removes registered callbacks and terminates the host process.
    pub fn kill(&self) -> MoosyncResult<bool> {
        remove_process_handlers(self.id as u64);
        let killed = kill_process_on_host(self.id as u64)?;
        self.terminated.store(true, Ordering::SeqCst);
        Ok(killed)
    }

    /// Returns `(is_running, exit_code)` for the host process.
    pub fn get_status(&self) -> MoosyncResult<(bool, Option<i32>)> {
        let req = GetProcessStatusRequest {
            process_id: self.id as u64,
        };
        let resp = api::host_get_process_status(req)?;
        if !resp.is_running {
            self.terminated.store(true, Ordering::SeqCst);
        }
        Ok((resp.is_running, resp.exit_code))
    }
}

impl Drop for ChildProcess {
    fn drop(&mut self) {
        remove_process_handlers(self.id as u64);
        if !self.terminated.swap(true, Ordering::SeqCst) {
            let _ = kill_process_on_host(self.id as u64);
        }
    }
}

/// Spawns a permitted binary on the host and returns its [`ChildProcess`] handle.
///
/// The binary hash and directory are checked against the manifest before launch.
pub fn spawn_process(
    path: impl Into<String>,
    args: &[impl AsRef<str>],
    env: &HashMap<String, String>,
) -> MoosyncResult<ChildProcess> {
    let req = SpawnProcessRequest {
        path: path.into(),
        args: args.iter().map(|s| s.as_ref().to_string()).collect(),
        env: env.clone(),
    };
    let resp = api::host_spawn_process(req)?;
    Ok(ChildProcess::new(resp.process_id as usize, resp.pid))
}

#[cfg(test)]
mod tests {
    use super::*;
    use extensions_proto::moosync::types::ProcessOutput;

    #[test]
    fn test_child_process_handle_event() {
        let proc = ChildProcess::new(9876, 100);
        let stdout_buf = Arc::new(Mutex::new(Vec::new()));
        let stderr_buf = Arc::new(Mutex::new(Vec::new()));
        let exit_codes = Arc::new(Mutex::new(Vec::new()));

        let out_clone = stdout_buf.clone();
        proc.on_stdout(move |data| out_clone.lock().unwrap().extend_from_slice(data));
        let err_clone = stderr_buf.clone();
        proc.on_stderr(move |data| err_clone.lock().unwrap().extend_from_slice(data));
        let exit_clone = exit_codes.clone();
        proc.on_exit(move |code| exit_clone.lock().unwrap().push(code));

        ChildProcess::handle_event(ProcessEventRequest {
            process_id: 9876,
            event: Some(process_event_request::Event::Output(ProcessOutput {
                stdout: b"hello ".to_vec(),
                stderr: b"warn".to_vec(),
            })),
        });
        ChildProcess::handle_event(ProcessEventRequest {
            process_id: 9876,
            event: Some(process_event_request::Event::Exited(0)),
        });
        ChildProcess::handle_event(ProcessEventRequest {
            process_id: 9876,
            event: Some(process_event_request::Event::Output(ProcessOutput {
                stdout: b"ignored".to_vec(),
                stderr: Vec::new(),
            })),
        });

        assert_eq!(*stdout_buf.lock().unwrap(), b"hello ");
        assert_eq!(*stderr_buf.lock().unwrap(), b"warn");
        assert_eq!(*exit_codes.lock().unwrap(), vec![0]);
    }

    #[test]
    fn test_child_process_drop_kills_and_cleans_handlers() {
        let id = 9881usize;
        {
            let proc = ChildProcess::new(id, 101);
            proc.on_stdout(|_| {});
        }

        assert!(!PROCESS_HANDLERS.lock().unwrap().contains_key(&(id as u64)));
        assert_eq!(
            TEST_KILLED_IDS
                .lock()
                .unwrap()
                .iter()
                .filter(|&&killed| killed == id as u64)
                .count(),
            1
        );
    }

    #[test]
    fn test_child_process_kill_prevents_double_kill_on_drop() {
        let id = 9882usize;
        let killed = {
            let proc = ChildProcess::new(id, 102);
            proc.on_stderr(|_| {});
            proc.kill()
        };

        assert!(killed.unwrap());
        assert!(!PROCESS_HANDLERS.lock().unwrap().contains_key(&(id as u64)));
        assert_eq!(
            TEST_KILLED_IDS
                .lock()
                .unwrap()
                .iter()
                .filter(|&&killed_id| killed_id == id as u64)
                .count(),
            1
        );
    }

    #[test]
    fn test_child_process_exited_prevents_kill_on_drop_inside_callback() {
        let id = 9883usize;
        let holder = Arc::new(Mutex::new(Some(ChildProcess::new(id, 103))));
        let holder_for_cb = Arc::clone(&holder);
        holder
            .lock()
            .unwrap()
            .as_ref()
            .unwrap()
            .on_exit(move |_| {
                drop(holder_for_cb.lock().unwrap().take());
            });

        ChildProcess::handle_event(ProcessEventRequest {
            process_id: id as u64,
            event: Some(process_event_request::Event::Exited(0)),
        });

        assert!(holder.lock().unwrap().is_none());
        assert!(!PROCESS_HANDLERS.lock().unwrap().contains_key(&(id as u64)));
        assert_eq!(
            TEST_KILLED_IDS
                .lock()
                .unwrap()
                .iter()
                .filter(|&&killed_id| killed_id == id as u64)
                .count(),
            0
        );
    }
}
