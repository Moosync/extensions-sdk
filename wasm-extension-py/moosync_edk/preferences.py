from typing import Any

from core.types.protos import extensions_pb2, preferences_pb2
from google.protobuf import struct_pb2
from moosync_edk.generated_api import (
    host_get_preference,
    host_get_secure,
    host_set_preference,
    host_set_secure,
)

_WRAPPER_KEYS = ("stringValue", "numberValue", "boolValue")


def is_pref_key(changed_key: str, target_key: str) -> bool:
    if changed_key == target_key:
        return True
    return changed_key.endswith(target_key) and changed_key[
        : len(changed_key) - len(target_key)
    ].endswith(":")


def extract_pref_value(struct: struct_pb2.Struct | None, target_key: str) -> Any:
    if struct is None:
        return None
    if "value" in struct.fields:
        return proto_value_to_python(struct.fields["value"])
    if target_key in struct.fields:
        return proto_value_to_python(struct.fields[target_key])
    return proto_struct_to_dict(struct)


def get_bool_pref(key: str, default: bool) -> bool:
    val = get_preference(key, None)
    return val if isinstance(val, bool) else default


def get_trimmed_pref(key: str) -> str | None:
    val = get_preference(key, None)
    if not isinstance(val, str):
        return None
    trimmed = val.strip()
    return trimmed if trimmed else None


def get_secure_or_pref(key: str) -> str | None:
    val = get_secure(key, None)
    if isinstance(val, str) and val.strip():
        return val.strip()
    return get_trimmed_pref(key)


def text_input_pref(
    id: str, title: str, subtitle: str, default: str | None = None
) -> preferences_pb2.PreferenceItem:
    kwargs: dict[str, Any] = {
        "pref_type": preferences_pb2.PREFERENCE_TYPE_TEXT_INPUT_GROUP,
        "id": id,
        "title": title,
        "subtitle": subtitle,
    }
    if default is not None:
        val = preferences_pb2.PreferenceValue(string_value=default)
        kwargs["default"] = val
        kwargs["value"] = val
    return preferences_pb2.PreferenceItem(**kwargs)


def toggle_pref(
    id: str, title: str, subtitle: str, default: bool
) -> preferences_pb2.PreferenceItem:
    val = preferences_pb2.PreferenceValue(bool_value=default)
    return preferences_pb2.PreferenceItem(
        pref_type=preferences_pb2.PREFERENCE_TYPE_TOGGLE_GROUP,
        id=id,
        title=title,
        subtitle=subtitle,
        default=val,
        value=val,
    )


def dropdown_pref(
    id: str, title: str, subtitle: str, default: str, options: list[tuple[str, str]]
) -> preferences_pb2.PreferenceItem:
    val = preferences_pb2.PreferenceValue(string_value=default)
    return preferences_pb2.PreferenceItem(
        pref_type=preferences_pb2.PREFERENCE_TYPE_DROPDOWN_GROUP,
        id=id,
        title=title,
        subtitle=subtitle,
        default=val,
        value=val,
        options=[
            preferences_pb2.PreferenceOption(id=opt_id, label=label)
            for opt_id, label in options
        ],
    )


def status_group_pref(
    id: str, title: str, subtitle: str, value: str
) -> preferences_pb2.PreferenceItem:
    return preferences_pb2.PreferenceItem(
        pref_type=preferences_pb2.PREFERENCE_TYPE_STATUS_GROUP,
        id=id,
        title=title,
        subtitle=subtitle,
        value=preferences_pb2.PreferenceValue(string_value=value),
    )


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
