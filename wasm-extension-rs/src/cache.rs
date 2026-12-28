use crate::api::MoosyncResult;
use crate::handler::MoosyncError;
use extensions_proto::moosync::types::{GetCacheRequest, SetCacheRequest};
use serde::de::DeserializeOwned;
use serde::Serialize;

const DEFAULT_CACHE_TTL_SECS: u64 = 7 * 24 * 3600;

pub fn get_cache<T: DeserializeOwned>(key: &str) -> MoosyncResult<Option<T>> {
    let req = GetCacheRequest {
        key: key.to_string(),
    };
    let resp = crate::api::host_get_cache(req)?;
    let Some(data) = resp.data else {
        return Ok(None);
    };
    if data.is_empty() {
        return Ok(None);
    }
    let value = serde_json::from_slice(&data).map_err(|e| MoosyncError::String(e.to_string()))?;
    Ok(Some(value))
}

pub fn set_cache<T: Serialize>(key: &str, data: &T) -> MoosyncResult<()> {
    set_cache_with_ttl(key, data, Some(DEFAULT_CACHE_TTL_SECS))
}

pub fn set_cache_with_ttl<T: Serialize>(
    key: &str,
    data: &T,
    ttl_seconds: Option<u64>,
) -> MoosyncResult<()> {
    let encoded = serde_json::to_vec(data).map_err(|e| MoosyncError::String(e.to_string()))?;
    let req = SetCacheRequest {
        key: key.to_string(),
        data: encoded,
        ttl_seconds,
    };
    let resp = crate::api::host_set_cache(req)?;
    if resp.success {
        Ok(())
    } else {
        Err(MoosyncError::String("Failed to set cache".to_string()))
    }
}
