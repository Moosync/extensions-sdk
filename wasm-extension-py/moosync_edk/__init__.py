# Moosync Python Extension SDK (moosync_edk)

import os
import sys
from datetime import timedelta

import extism
from core.types.protos import extensions_pb2, preferences_pb2, songs_pb2, ui_pb2
from core.types.protos.extensions_pb2 import *
from core.types.protos.preferences_pb2 import *
from core.types.protos.songs_pb2 import *
from core.types.protos.ui_pb2 import *
from google.protobuf.duration_pb2 import Duration

edk_paths = [p + "/moosync_edk" for p in sys.path if p.endswith("wasm-extension-py")]
if "__file__" in globals():
    edk_paths.append(os.path.dirname(os.path.abspath(__file__)))

__package__ = "moosync_edk"
__path__ = edk_paths
if "moosync_edk" not in sys.modules:
    sys.modules["moosync_edk"] = sys.modules[__name__]


@extism.import_fn("extism:host/user", "send_main_command")
def send_main_command_raw(data: int) -> int: ...


def send_main_command(
    command: extensions_pb2.MainCommand,
) -> extensions_pb2.MainCommandResponse:
    serialized = command.SerializeToString()
    mem = extism.memory.alloc(serialized)
    if mem is None:
        raise RuntimeError("Failed to allocate memory for main command")
    try:
        res_offset = send_main_command_raw(mem.offset)
        res_handle = extism.memory.find(res_offset)
        if res_handle is None:
            raise RuntimeError(
                f"Failed to find memory for response at offset {res_offset}"
            )
        res_bytes = extism.memory.bytes(res_handle)
    finally:
        extism.memory.free(mem)
    res = extensions_pb2.MainCommandResponse()
    res.ParseFromString(res_bytes)
    return res


_extension_instance = None


def register_extension(instance):
    global _extension_instance
    _extension_instance = instance


def get_extension():
    return _extension_instance


from .generated_api import *
from .generated_dispatcher import *
from .platform import PlatformInfo, get_platform
from .cache import get_cache, set_cache
from .preferences import (
    delete_preference,
    delete_secure,
    dropdown_pref,
    extract_pref_value,
    get_bool_pref,
    get_preference,
    get_secure,
    get_secure_or_pref,
    get_trimmed_pref,
    is_pref_key,
    proto_struct_to_dict,
    proto_value_to_python,
    python_to_proto_value,
    set_preference,
    set_secure,
    status_group_pref,
    text_input_pref,
    toggle_pref,
)
from .socket import SocketClient
from .websocket import WebSocketClient, WebSocketMessage, WsCloseEvent
from .lrc import parse_lrc
from .http import (
    HttpRequest,
    HttpResponse,
    HttpResult,
    http_batch_request,
    http_batch_request_settled,
    http_batch_get,
    http_request,
    http_get,
)
from .process import ChildProcess, spawn_process


class CustomPrint:
    def __init__(self) -> None:
        self._buf = ""

    def write(self, text: str) -> None:
        self._buf += text
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            extism.log(extism.LogLevel.Debug, line)

    def flush(self) -> None:
        if self._buf:
            extism.log(extism.LogLevel.Debug, self._buf)
            self._buf = ""


def duration_to_proto(td: timedelta) -> Duration:
    """Convert datetime.timedelta to google.protobuf.Duration."""
    total_micros = (
        (td.days * 86400 + td.seconds) * 1_000_000 + td.microseconds
    )
    sign = -1 if total_micros < 0 else 1
    abs_micros = abs(total_micros)
    seconds, rem_micros = divmod(abs_micros, 1_000_000)
    return Duration(seconds=sign * seconds, nanos=sign * rem_micros * 1000)


def proto_to_duration(d: Duration) -> timedelta:
    """Convert google.protobuf.Duration to datetime.timedelta."""
    return timedelta(seconds=d.seconds, microseconds=int(d.nanos / 1000))


def unix_timestamp() -> int:
    """Returns the current host Unix timestamp in seconds."""
    return int(system_time(extensions_pb2.SystemTimeRequest()).timestamp)


def is_online() -> bool:
    """Returns whether the host currently reports network connectivity."""
    try:
        return bool(
            get_network_status(extensions_pb2.GetNetworkStatusRequest()).is_online
        )
    except Exception as err:
        extism.log(extism.LogLevel.Error, f"Failed to query network status: {err}")
        return True


for _name, _fn in (
    ("get_platform", get_platform),
    ("parse_lrc", parse_lrc),
    ("get_cache", get_cache),
    ("set_cache", set_cache),
    ("get_preference", get_preference),
    ("set_preference", set_preference),
    ("delete_preference", delete_preference),
    ("get_secure", get_secure),
    ("set_secure", set_secure),
    ("delete_secure", delete_secure),
    ("get_bool_pref", get_bool_pref),
    ("get_trimmed_pref", get_trimmed_pref),
    ("get_secure_or_pref", get_secure_or_pref),
    ("is_pref_key", is_pref_key),
    ("extract_pref_value", extract_pref_value),
    ("spawn_process", spawn_process),
    ("http_request", http_request),
    ("http_get", http_get),
    ("http_batch_request", http_batch_request),
    ("http_batch_request_settled", http_batch_request_settled),
    ("http_batch_get", http_batch_get),
    ("unix_timestamp", unix_timestamp),
    ("is_online", is_online),
):
    setattr(ExtensionApi, _name, staticmethod(_fn))


# Import extension module at the end to avoid circular dependency issues
extension_module = None
try:
    import sdk_main as extension_module
except ImportError as e:
    extism.log(extism.LogLevel.Warn, f"Could not import 'sdk_main' module: {e}")


@extism.plugin_fn
def entry():
    sys.stdout = CustomPrint()
    if extension_module:
        if hasattr(extension_module, "entry"):
            extension_module.entry()
        else:
            extism.log(
                extism.LogLevel.Warn,
                "'sdk_main' module does not have an 'entry' function",
            )
    else:
        raise RuntimeError("Extension module not loaded")
