from typing import Any

from core.types.protos import extensions_pb2
from google.protobuf import struct_pb2
from moosync_edk.generated_api import (
    get_preference as host_get_preference,
    get_secure as host_get_secure,
    set_preference as host_set_preference,
    set_secure as host_set_secure,
)

_WRAPPER_KEYS = ("stringValue", "numberValue", "boolValue")


def proto_value_to_python(value: struct_pb2.Value | None) -> Any:
    if value is None:
        return None
    kind = value.WhichOneof("kind")
    if kind is None or kind == "null_value":
        return None
    if kind == "bool_value":
        return value.bool_value
    if kind == "string_value":
        return value.string_value
    if kind == "number_value":
        num = value.number_value
        return int(num) if num.is_integer() else num
    if kind == "list_value":
        return [proto_value_to_python(item) for item in value.list_value.values]
    if kind == "struct_value":
        fields = value.struct_value.fields
        if len(fields) == 1:
            only_key = next(iter(fields.keys()))
            if only_key in _WRAPPER_KEYS:
                return proto_value_to_python(fields[only_key])
        return proto_struct_to_dict(value.struct_value)
    return None


def proto_struct_to_dict(struct: struct_pb2.Struct | None) -> dict[str, Any]:
    if struct is None:
        return {}
    return {key: proto_value_to_python(val) for key, val in struct.fields.items()}


def python_to_proto_value(value: Any) -> struct_pb2.Value:
    proto = struct_pb2.Value()
    if value is None:
        proto.null_value = struct_pb2.NULL_VALUE
    elif isinstance(value, bool):
        proto.bool_value = value
    elif isinstance(value, (int, float)):
        proto.number_value = float(value)
    elif isinstance(value, str):
        proto.string_value = value
    elif isinstance(value, (list, tuple)):
        for item in value:
            proto.list_value.values.add().CopyFrom(python_to_proto_value(item))
    elif isinstance(value, dict):
        for key, item in value.items():
            proto.struct_value.fields[str(key)].CopyFrom(python_to_proto_value(item))
    else:
        proto.string_value = str(value)
    return proto


def _decode_pref_response(resp: Any, default: Any) -> Any:
    if not resp or not resp.HasField("data") or not resp.data.HasField("value"):
        return default
    decoded = proto_value_to_python(resp.data.value)
    return default if decoded is None else decoded


def _build_pref_data(key: str, value: Any) -> extensions_pb2.PreferenceData:
    if value is None:
        return extensions_pb2.PreferenceData(key=key)
    return extensions_pb2.PreferenceData(key=key, value=python_to_proto_value(value))


def get_preference(key: str, default: Any = None) -> Any:
    resp = host_get_preference(
        extensions_pb2.GetPreferenceRequest(data=extensions_pb2.PreferenceData(key=key))
    )
    return _decode_pref_response(resp, default)


def set_preference(key: str, value: Any) -> bool:
    resp = host_set_preference(
        extensions_pb2.SetPreferenceRequest(data=_build_pref_data(key, value))
    )
    return resp.success if resp else False


def delete_preference(key: str) -> bool:
    return set_preference(key, None)


def get_secure(key: str, default: Any = None) -> Any:
    resp = host_get_secure(
        extensions_pb2.GetSecureRequest(data=extensions_pb2.PreferenceData(key=key))
    )
    return _decode_pref_response(resp, default)


def set_secure(key: str, value: Any) -> bool:
    resp = host_set_secure(
        extensions_pb2.SetSecureRequest(data=_build_pref_data(key, value))
    )
    return resp.success if resp else False


def delete_secure(key: str) -> bool:
    return set_secure(key, None)
