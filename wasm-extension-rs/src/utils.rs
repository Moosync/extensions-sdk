use crate::api::{self, MoosyncResult};
use extensions_proto::moosync::types::{GetNetworkStatusRequest, SystemTimeRequest};

/// Converts a standard Rust `Duration` into a protobuf `Duration`.
pub fn duration_to_proto(d: std::time::Duration) -> duration_proto::google::protobuf::Duration {
    duration_proto::google::protobuf::Duration {
        seconds: d.as_secs() as i64,
        nanos: d.subsec_nanos() as i32,
    }
}

/// Converts a protobuf `Duration` into a standard Rust `Duration`.
pub fn proto_to_duration(d: &duration_proto::google::protobuf::Duration) -> std::time::Duration {
    let secs = if d.seconds >= 0 { d.seconds as u64 } else { 0 };
    let nanos = if d.nanos >= 0 { d.nanos as u32 } else { 0 };
    std::time::Duration::new(secs, nanos)
}

/// Returns the current host Unix timestamp in seconds.
pub fn unix_timestamp() -> MoosyncResult<u64> {
    Ok(api::system_time(SystemTimeRequest {})?.timestamp)
}

/// Returns whether the host currently reports network connectivity.
/// Fails open (`true`) with an error log if the host RPC fails.
pub fn is_online() -> bool {
    match api::get_network_status(GetNetworkStatusRequest {}) {
        Ok(resp) => resp.is_online,
        Err(err) => {
            extism_pdk::error!("Failed to query network status: {err:?}");
            true
        }
    }
}
