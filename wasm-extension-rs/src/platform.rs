// Moosync
// Copyright (C) 2024, 2025, 2026 Moosync <support@moosync.app>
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

//! Host OS and CPU architecture inspection.

use crate::MoosyncError;
use crate::api::MoosyncResult;

/// Host operating system and CPU architecture reported by Moosync.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlatformInfo {
    /// Host OS name (for example `"linux"`, `"windows"`, `"macos"`, or `"android"`).
    pub os: String,
    /// Host CPU architecture (for example `"x86_64"` or `"aarch64"`).
    pub arch: String,
}

/// Returns the host operating system and CPU architecture from plugin config.
pub fn get_platform() -> MoosyncResult<PlatformInfo> {
    let os = extism_pdk::config::get("os")
        .map_err(|e| MoosyncError::String(e.to_string()))?
        .ok_or_else(|| MoosyncError::String("Host OS not provided by host".into()))?;
    let arch = extism_pdk::config::get("arch")
        .map_err(|e| MoosyncError::String(e.to_string()))?
        .ok_or_else(|| MoosyncError::String("Host architecture not provided by host".into()))?;
    Ok(PlatformInfo { os, arch })
}
