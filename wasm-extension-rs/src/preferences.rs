use crate::api::{self, MoosyncResult};
use crate::handler::MoosyncError;
use extensions_proto::moosync::types::{
    GetPreferenceRequest, GetSecureRequest, PreferenceData, SetPreferenceRequest, SetSecureRequest,
};
use extensions_proto::struct_proto::google::protobuf::{
    value::Kind, ListValue, Struct as ProtoStruct, Value as ProtoValue,
};
use serde::de::DeserializeOwned;
use serde::Serialize;
use serde_json::{Map, Number, Value as JsonValue};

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
