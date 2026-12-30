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

//! Moosync Rust Extension Development Kit (`moosync_edk`).
//!
//! Write Moosync extensions as `#![no_main]` WebAssembly modules compiled for
//! `wasm32-wasip1`. Implement every service trait from [`api`] on your struct
//! and register it inside an exported `init` function:
//!
//! ```no_run
//! #![no_main]
//! use moosync_edk::api::*;
//!
//! struct MyExtension;
//! impl Extension for MyExtension {}
//! impl Provider for MyExtension {}
//! impl Accounts for MyExtension {}
//! impl ContextMenu for MyExtension {}
//! impl PlayerEvents for MyExtension {}
//! impl DatabaseEvents for MyExtension {}
//! impl PreferenceEvents for MyExtension {}
//! impl PlayerProvider for MyExtension {}
//!
//! #[unsafe(no_mangle)]
//! pub extern "C" fn init() {
//!     register_extension(Box::new(MyExtension)).unwrap();
//! }
//! ```
//!
//! Key modules:
//! - [`api`]: Generated host RPC functions and guest service traits.
//! - [`http`]: Single and parallel batch HTTP requests through the host.
//! - [`cache`]: Host memory cache for protobuf messages with optional TTL.
//! - [`process`]: Permitted child processes with streaming output callbacks.
//! - [`socket`]: Host-mediated local IPC sockets.
//! - [`websocket`]: Host-mediated WebSocket client connections.
//! - [`platform`]: Host OS and CPU architecture detection.
//! - [`lrc`]: Synchronized LRC lyric parsing.
//! - [`utils`]: Duration conversion helpers.
//! - [`preferences`]: Typed preference and keyring helpers.

pub use extism_pdk::{config, error, info, log, warn};
use extism_pdk::{plugin_fn, FnResult, Prost};

// Re-export generated types
pub use duration_proto;
pub use extension_service_proto;
pub use extensions_proto;
pub use player_proto;
pub use preferences_proto;
pub use prost;
pub use prost_types;
pub use serde;
pub use serde_json;
pub use songs_proto;
pub use themes_proto;
pub use tracing;
pub use ui_proto;

#[path = "generated_api.rs"]
pub mod api;
pub mod cache;
pub mod generated_dispatcher;
pub mod handler;
pub mod http;
pub mod lrc;
pub mod platform;
pub mod preferences;
pub mod process;
pub mod socket;
pub mod utils;
pub mod websocket;

/// Re-exported protobuf message types and SDK handle/error types.
pub mod types {
    pub use crate::api::MoosyncResult;
    pub use crate::handler::MoosyncError;
    pub use crate::lrc::LrcParseError;
    pub use crate::platform::PlatformInfo;
    pub use crate::process::ChildProcess;
    pub use crate::socket::SocketClient;
    pub use crate::websocket::{WebSocketClient, WebSocketMessage, WsCloseEvent};
    pub use duration_proto::google::protobuf::Duration;
    pub use extensions_proto::moosync::types::*;
    pub use extensions_proto::struct_proto::google::protobuf::{
        value, ListValue, Struct, Value,
    };
    pub use extensions_proto::timestamp_proto::google::protobuf::Timestamp;
    pub use player_proto::moosync::types::*;
    pub use preferences_proto::moosync::types::*;
    pub use songs_proto::moosync::types::*;
    pub use themes_proto::moosync::types::*;
    pub use ui_proto::moosync::types::*;
}

pub use api::MoosyncResult;
pub use handler::MoosyncError;

unsafe extern "C" {
    fn init();
}

/// Extism entrypoint invoked once by the host when loading the extension.
///
/// Calls the extension's exported `init` symbol to register its handler.
#[tracing::instrument(level = "debug", skip())]
#[plugin_fn]
pub fn entry() -> FnResult<()> {
    unsafe {
        init();
    }
    Ok(())
}

/// Extism entrypoint that dispatches an incoming [`types::ExtensionCommand`]
/// to the registered [`api::Extension`] implementation.
#[tracing::instrument(level = "debug", skip())]
#[plugin_fn]
pub fn handle_extension_command(
    Prost(cmd): Prost<types::ExtensionCommand>,
) -> FnResult<Prost<types::ExtensionCommandResponse>> {
    let res = handler::handle_command(cmd)?;
    Ok(Prost(res))
}
