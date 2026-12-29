use crate::api::{self, MoosyncResult};
use crate::handler::MoosyncError;
use extensions_proto::moosync::types::{
    GetPreferenceRequest, GetSecureRequest, PreferenceData, SetPreferenceRequest, SetSecureRequest,
};
use extensions_proto::struct_proto::google::protobuf::{
    value::Kind, ListValue, Struct as ProtoStruct, Value as ProtoValue,
};
use preferences_proto::moosync::types::{
    preference_value, PreferenceItem, PreferenceOption, PreferenceType, PreferenceValue,
};
use serde::de::DeserializeOwned;
use serde::Serialize;
use serde_json::{Map, Number, Value as JsonValue};

/// Checks whether a preference-change key matches `target_key` either directly
/// or with a `<package_name>:` prefix.
pub fn is_pref_key(changed_key: &str, target_key: &str) -> bool {
    changed_key == target_key
        || changed_key
            .strip_suffix(target_key)
            .is_some_and(|prefix| prefix.ends_with(':'))
}

/// Extracts a typed value from a `PreferenceChangedRequest` struct payload,
/// unwrapping common `{ value: ... }` or `{ <target_key>: ... }` containers.
pub fn extract_pref_value<T: DeserializeOwned>(
    proto: ProtoStruct,
    target_key: &str,
) -> MoosyncResult<Option<T>> {
    let json = proto_struct_to_json(proto);
    let candidate = json
        .get("value")
        .or_else(|| json.get(target_key))
        .unwrap_or(&json);
    if candidate.is_null() {
        return Ok(None);
    }
    serde_json::from_value(candidate.clone())
        .map(Some)
        .map_err(|e| MoosyncError::String(e.to_string()))
}

pub fn get_bool_pref(key: impl Into<String>, default: bool) -> bool {
    get_preference::<bool>(key)
        .ok()
        .flatten()
        .unwrap_or(default)
}

pub fn get_trimmed_pref(key: impl Into<String>) -> Option<String> {
    get_preference::<String>(key)
        .ok()
        .flatten()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
}

pub fn get_secure_or_pref(key: impl Into<String>) -> Option<String> {
    let key = key.into();
    get_secure::<String>(&key)
        .ok()
        .flatten()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .or_else(|| get_trimmed_pref(key))
}

pub fn text_input_pref(id: &str, title: &str, subtitle: &str, default: Option<&str>) -> PreferenceItem {
    let val = default.map(|d| PreferenceValue {
        value: Some(preference_value::Value::StringValue(d.into())),
    });
    PreferenceItem {
        pref_type: PreferenceType::TextInputGroup as i32,
        id: id.into(),
        title: title.into(),
        subtitle: subtitle.into(),
        default: val.clone(),
        value: val,
        ..Default::default()
    }
}

pub fn toggle_pref(id: &str, title: &str, subtitle: &str, default: bool) -> PreferenceItem {
    let val = PreferenceValue {
        value: Some(preference_value::Value::BoolValue(default)),
    };
    PreferenceItem {
        pref_type: PreferenceType::ToggleGroup as i32,
        id: id.into(),
        title: title.into(),
        subtitle: subtitle.into(),
        default: Some(val.clone()),
        value: Some(val),
        ..Default::default()
    }
}

pub fn dropdown_pref(
    id: &str,
    title: &str,
    subtitle: &str,
    default: &str,
    options: &[(&str, &str)],
) -> PreferenceItem {
    let val = PreferenceValue {
        value: Some(preference_value::Value::StringValue(default.into())),
    };
    PreferenceItem {
        pref_type: PreferenceType::DropdownGroup as i32,
        id: id.into(),
        title: title.into(),
        subtitle: subtitle.into(),
        default: Some(val.clone()),
        value: Some(val),
        options: options
            .iter()
            .map(|(opt_id, label)| PreferenceOption {
                id: (*opt_id).into(),
                label: (*label).into(),
            })
            .collect(),
        ..Default::default()
    }
}

pub fn status_group_pref(id: &str, title: &str, subtitle: &str, value: &str) -> PreferenceItem {
    let val = PreferenceValue {
        value: Some(preference_value::Value::StringValue(value.into())),
    };
    PreferenceItem {
        pref_type: PreferenceType::StatusGroup as i32,
        id: id.into(),
        title: title.into(),
        subtitle: subtitle.into(),
        value: Some(val),
        ..Default::default()
    }
}

pub fn single_file_input_pref(
    id: &str,
    title: &str,
    subtitle: &str,
    filter: Option<&str>,
) -> PreferenceItem {
    PreferenceItem {
        pref_type: PreferenceType::SingleFileInput as i32,
        id: id.into(),
        title: title.into(),
        subtitle: subtitle.into(),
        validation: filter.unwrap_or_default().into(),
        ..Default::default()
    }
}

pub fn get_preference<T: DeserializeOwned>(key: impl Into<String>) -> MoosyncResult<Option<T>> {
    let resp = api::host_get_preference(GetPreferenceRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: None,
        }),
    })?;
    match resp.data.and_then(|d| d.value) {
        Some(value) => from_proto_value(value),
        None => Ok(None),
    }
}

pub fn set_preference<T: Serialize>(key: impl Into<String>, value: &T) -> MoosyncResult<()> {
    let proto_value = to_optional_proto_value(value)?;
    api::host_set_preference(SetPreferenceRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: proto_value,
        }),
    })?;
    Ok(())
}

pub fn delete_preference(key: impl Into<String>) -> MoosyncResult<()> {
    api::host_set_preference(SetPreferenceRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: None,
        }),
    })?;
    Ok(())
}

pub fn get_secure<T: DeserializeOwned>(key: impl Into<String>) -> MoosyncResult<Option<T>> {
    let resp = api::host_get_secure(GetSecureRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: None,
        }),
    })?;
    match resp.data.and_then(|d| d.value) {
        Some(value) => from_proto_value(value),
        None => Ok(None),
    }
}

pub fn set_secure<T: Serialize>(key: impl Into<String>, value: &T) -> MoosyncResult<()> {
    let proto_value = to_optional_proto_value(value)?;
    api::host_set_secure(SetSecureRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: proto_value,
        }),
    })?;
    Ok(())
}

pub fn delete_secure(key: impl Into<String>) -> MoosyncResult<()> {
    api::host_set_secure(SetSecureRequest {
        data: Some(PreferenceData {
            key: key.into(),
            value: None,
        }),
    })?;
    Ok(())
}

pub fn from_proto_value<T: DeserializeOwned>(value: ProtoValue) -> MoosyncResult<Option<T>> {
    let json = proto_value_to_json(value);
    if json.is_null() {
        return Ok(None);
    }
    serde_json::from_value(json)
        .map(Some)
        .map_err(|e| MoosyncError::String(e.to_string()))
}

pub fn from_proto_struct<T: DeserializeOwned>(proto: ProtoStruct) -> MoosyncResult<T> {
    let json = proto_struct_to_json(proto);
    serde_json::from_value(json).map_err(|e| MoosyncError::String(e.to_string()))
}

pub fn to_proto_value<T: Serialize>(value: &T) -> MoosyncResult<ProtoValue> {
    let json = serde_json::to_value(value).map_err(|e| MoosyncError::String(e.to_string()))?;
    Ok(json_to_proto_value(json))
}

fn to_optional_proto_value<T: Serialize>(value: &T) -> MoosyncResult<Option<ProtoValue>> {
    let json = serde_json::to_value(value).map_err(|e| MoosyncError::String(e.to_string()))?;
    Ok((!json.is_null()).then(|| json_to_proto_value(json)))
}

fn proto_value_to_json(value: ProtoValue) -> JsonValue {
    match value.kind {
        Some(Kind::NullValue(_)) | None => JsonValue::Null,
        Some(Kind::NumberValue(n))
            if n.fract() == 0.0 && n >= (i64::MIN as f64) && n <= (i64::MAX as f64) =>
        {
            JsonValue::Number(Number::from(n as i64))
        }
        Some(Kind::NumberValue(n)) => {
            JsonValue::Number(Number::from_f64(n).unwrap_or_else(|| Number::from(0)))
        }
        Some(Kind::StringValue(s)) => JsonValue::String(s),
        Some(Kind::BoolValue(b)) => JsonValue::Bool(b),
        Some(Kind::StructValue(mut s)) => {
            if s.fields.len() == 1 {
                for wrapper_key in ["stringValue", "numberValue", "boolValue"] {
                    if let Some(inner) = s.fields.remove(wrapper_key) {
                        return proto_value_to_json(inner);
                    }
                }
            }
            proto_struct_to_json(s)
        }
        Some(Kind::ListValue(list)) => {
            JsonValue::Array(list.values.into_iter().map(proto_value_to_json).collect())
        }
    }
}

fn proto_struct_to_json(proto: ProtoStruct) -> JsonValue {
    let mut map = Map::new();
    for (k, v) in proto.fields {
        map.insert(k, proto_value_to_json(v));
    }
    JsonValue::Object(map)
}

fn json_to_proto_value(value: JsonValue) -> ProtoValue {
    let kind = match value {
        JsonValue::Null => Kind::NullValue(0),
        JsonValue::Bool(b) => Kind::BoolValue(b),
        JsonValue::Number(n) => Kind::NumberValue(n.as_f64().unwrap_or(0.0)),
        JsonValue::String(s) => Kind::StringValue(s),
        JsonValue::Array(items) => Kind::ListValue(ListValue {
            values: items.into_iter().map(json_to_proto_value).collect(),
        }),
        JsonValue::Object(map) => Kind::StructValue(ProtoStruct {
            fields: map
                .into_iter()
                .map(|(k, v)| (k, json_to_proto_value(v)))
                .collect(),
        }),
    };
    ProtoValue { kind: Some(kind) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_is_pref_key_matches_exact_and_prefixed() {
        assert!(is_pref_key("api_key", "api_key"));
        assert!(is_pref_key("app.moosync.ext:api_key", "api_key"));
        assert!(!is_pref_key("other_api_key", "api_key"));
        assert!(!is_pref_key("api_key_extra", "api_key"));
    }

    #[test]
    fn test_extract_pref_value_unwraps_value_and_key() {
        let mut fields = std::collections::BTreeMap::new();
        fields.insert(
            "value".to_string(),
            ProtoValue {
                kind: Some(Kind::StringValue("secret".into())),
            },
        );
        let parsed: Option<String> =
            extract_pref_value(ProtoStruct { fields }, "token").unwrap();
        assert_eq!(parsed.as_deref(), Some("secret"));

        let mut keyed = std::collections::BTreeMap::new();
        keyed.insert(
            "token".to_string(),
            ProtoValue {
                kind: Some(Kind::StringValue("from_key".into())),
            },
        );
        let parsed2: Option<String> =
            extract_pref_value(ProtoStruct { fields: keyed }, "token").unwrap();
        assert_eq!(parsed2.as_deref(), Some("from_key"));
    }

    #[test]
    fn test_single_file_input_pref_sets_validation_filter() {
        let with_filter = single_file_input_pref(
            "wvd_file",
            "Widevine Device (.wvd)",
            "Optional Widevine L3 file",
            Some("wvd"),
        );
        let without_filter =
            single_file_input_pref("dir_pref", "Folder", "Pick a folder", None);

        assert_eq!(with_filter.pref_type, PreferenceType::SingleFileInput as i32);
        assert_eq!(with_filter.id, "wvd_file");
        assert_eq!(with_filter.title, "Widevine Device (.wvd)");
        assert_eq!(with_filter.subtitle, "Optional Widevine L3 file");
        assert_eq!(with_filter.validation, "wvd");
        assert_eq!(
            without_filter.pref_type,
            PreferenceType::SingleFileInput as i32
        );
        assert_eq!(without_filter.validation, "");
    }
}
