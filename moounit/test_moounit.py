# pylint: disable=unused-import,too-many-locals,too-many-statements,protected-access,no-member,too-few-public-methods,line-too-long,import-outside-toplevel,unspecified-encoding,too-many-lines,duplicate-code
import gzip
import hashlib
import inspect
import json
import uuid
import extism
from extism.extism import Function, TypeInferredFunction
import pytest
from core.types.protos.extensions_pb2 import (
    AddPlaylistRequest,
    AddSongsRequest,
    AddToPlaylistRequest,
    BatchHttpRequest,
    BatchHttpResponse,
    BinaryPermission,
    ExtensionAccountDetail,
    ExtensionCommand,
    ExtensionCommandResponse,
    ExtensionManifest,
    GetCacheRequest,
    GetNetworkStatusRequest,
    GetNetworkStatusResponse,
    GetPreferenceRequest,
    GetSecureRequest,
    GetSecureResponse,
    GetSongRequest,
    GetSongResponse,
    HttpRequest,
    HttpResponse,
    HttpResult,
    MainCommand,
    MainCommandResponse,
    OpenClientFdRequest,
    OpenClientFdResponse,
    PreferenceData,
    ReadSockRequest,
    ReadSockResponse,
    RegisterUserPreferenceRequest,
    RemoveSongRequest,
    RequestedAlbumSongsResponse,
    RequestedArtistSongsResponse,
    RequestedPlaylistSongsResponse,
    RequestedPlaylistsResponse,
    RequestedRecommendationsRequest,
    RequestedRecommendationsResponse,
    RequestedSearchResultResponse,
    RequestedSongFromIdResponse,
    ScopePermission,
    SetAccountRequest,
    SetCacheRequest,
    SetPreferenceRequest,
    SetSecureRequest,
    SpawnProcessRequest,
    SpawnProcessResponse,
    SystemTimeRequest,
    SystemTimeResponse,
    WriteProcessStdinRequest,
    WriteProcessStdinResponse,
    WriteSockRequest,
    WriteSockResponse,
    ReadProcessStdoutRequest,
    ReadProcessStdoutResponse,
    KillProcessRequest,
    KillProcessResponse,
    GetProcessStatusRequest,
    GetProcessStatusResponse,
    NotifyPlayerEventRequest,
    NotifyPlayerEventResponse,
    CanPlayRequest,
    CanPlayResponse,
    ExtensionProviderScope,
    UpdateSongRequest,
)
from core.types.protos.songs_pb2 import (
    Album,
    Artist,
    Genre,
    GetSongOptions,
    InnerSong,
    Playlist,
    Song,
)
from moounit.core import Moounit
from moounit.defaults import (
    default_batch_http_response,
    default_main_command_response,
)
from moounit.expectations import ExpectationManager, current_scope
from moounit.matcher import partial_match
from moounit.models import Scope
from moounit.pytest_plugin import pytest_collection_modifyitems
from moounit.recorder import Recorder, _matches_filter
from moounit.sanitize import (
    MAX_RECOMMENDATION_EXCLUSIONS,
    sanitize_album,
    sanitize_artist,
    sanitize_extension_command,
    sanitize_extension_response,
    sanitize_genre,
    sanitize_main_command,
    sanitize_playlist,
    sanitize_song,
)


def test_defaults():
    cmd = MainCommand(get_song=GetSongRequest(options=GetSongOptions()))
    resp = default_main_command_response(cmd)
    assert resp.WhichOneof("response") == "get_song"

    sec_cmd = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="my_token"))
    )
    sec_resp = default_main_command_response(sec_cmd)
    assert sec_resp.WhichOneof("response") == "get_secure"
    assert sec_resp.get_secure.data.key == "my_token"

    http_req = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com", method="GET")]
    )
    http_resp = default_batch_http_response(http_req)
    assert len(http_resp.responses) == 1
    assert http_resp.responses[0].response.status_code == 200

    cache_cmd = MainCommand(get_cache=GetCacheRequest(key="cached_key"))
    cache_resp = default_main_command_response(cache_cmd)
    assert cache_resp.WhichOneof("response") == "get_cache"

    set_cache_cmd = MainCommand(
        set_cache=SetCacheRequest(key="cached_key", data=b"val")
    )
    set_cache_resp = default_main_command_response(set_cache_cmd)
    assert set_cache_resp.WhichOneof("response") == "set_cache"
    assert set_cache_resp.set_cache.success is True


def test_matcher_with_ignored_fields():
    req1 = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com/v1?token=123", method="GET")]
    )
    req2 = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com/v1?token=456", method="GET")]
    )

    # Without ignore: mismatch with colored diff
    matched, err = partial_match(req1, req2, root_call="batch_http_request")
    assert not matched
    assert "requests[0].url" in err or "requests.url" in err
    assert "replay_ignore" in err
    assert "\033[" in err  # ANSI colored diff present

    # With ignore: match succeeds
    matched, err = partial_match(req1, req2, ignored_fields=["requests.url"])
    assert matched
    assert err is None


def test_matcher_with_regex_ignored_fields():
    # Value regex ignoring visitorData in request body while treating body as string
    body1 = b'{"client": {"visitorData": "VISITOR_111", "name": "web"}}'
    body2 = b'{"client": {"visitorData": "VISITOR_222", "name": "web"}}'
    body3 = b'{"client": {"visitorData": "VISITOR_222", "name": "mobile"}}'

    req1 = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com", method="POST", body=body1)]
    )
    req2 = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com", method="POST", body=body2)]
    )
    req3 = BatchHttpRequest(
        requests=[HttpRequest(url="https://example.com", method="POST", body=body3)]
    )

    regex_rule = r'"visitorData":\s*"[^"]*"'

    # Dict format ignore rule
    matched, err = partial_match(
        req1,
        req2,
        ignored_fields=[{"path": "requests.body", "regex": regex_rule}],
        root_call="batch_http_request",
    )
    assert matched
    assert err is None

    # String format ignore rule: requests.body[regex:...]
    matched, err = partial_match(
        req1,
        req2,
        ignored_fields=[f"requests.body[regex:{regex_rule}]"],
        root_call="batch_http_request",
    )
    assert matched
    assert err is None

    # String format ignore rule: requests.body["visitorData":\s*"[^"]*"]
    matched, err = partial_match(
        req1,
        req2,
        ignored_fields=[f"requests.body[{regex_rule}]"],
        root_call="batch_http_request",
    )
    assert matched
    assert err is None

    # Should still fail if other parts of body differ, and return colored diff
    matched, err = partial_match(
        req1,
        req3,
        ignored_fields=[{"path": "requests.body", "regex": regex_rule}],
        root_call="batch_http_request",
    )
    assert not matched
    assert "requests[0].body" in err
    assert "\033[31m" in err  # Red for deleted/expected
    assert "\033[32m" in err  # Green for added/actual


def test_recorder_flow(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    cmd_session = MainCommand(get_song=GetSongRequest(options=GetSongOptions()))
    resp_session = MainCommandResponse(get_song=GetSongResponse(songs=[Song()]))

    # Record in session scope
    recorder.record_call("send_main_command", cmd_session, resp_session, Scope.SESSION)

    # Record in test scope
    recorder.set_current_test("test_custom_method")
    cmd_test = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="secret"))
    )
    resp_test = MainCommandResponse(
        get_secure=GetSecureResponse(data=PreferenceData(key="secret"))
    )
    recorder.record_call("send_main_command", cmd_test, resp_test, Scope.LOCAL)
    recorder.clear_current_test()

    recorder.save_recorded_expectations()

    # Verify JSON structure
    with open(expectations_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert "session" not in data
        assert "tests" in data
        assert "test_custom_method" in data["tests"]
        assert len(data["tests"]["test_custom_method"]) == 2

    # Replay
    replay_recorder = Recorder(record_mode=False, expectations_file=expectations_path)
    replay_recorder.set_current_test("test_custom_method")

    # Replay first call (which was recorded in session scope)
    res, err = replay_recorder.match_and_consume_replay(
        "send_main_command", cmd_session, Scope.LOCAL
    )
    assert err is None
    assert isinstance(res, MainCommandResponse)
    assert res.WhichOneof("response") == "get_song"

    # Replay second call (which was recorded in test scope)
    res_local, err_local = replay_recorder.match_and_consume_replay(
        "send_main_command", cmd_test, Scope.LOCAL
    )
    assert err_local is None
    assert isinstance(res_local, MainCommandResponse)
    assert res_local.WhichOneof("response") == "get_secure"


def test_replay_ignore_batch_http_request_header(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    recorder.set_current_test("test_search")
    recorded_req = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/search?q=rust",
                    method="GET",
                    headers={"user-agent": "Agent-v1.0", "accept": "text/html"},
                )
            ]
        )
    )
    resp = MainCommandResponse(
        batch_http_request=BatchHttpResponse(
            responses=[
                HttpResult(response=HttpResponse(status_code=200, status_text="OK"))
            ]
        )
    )
    recorder.record_call("send_main_command", recorded_req, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    incoming_req = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/search?q=rust",
                    method="GET",
                    headers={"user-agent": "Agent-v2.0", "accept": "text/html"},
                )
            ]
        )
    )

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_search")
    res, err = replay.match_and_consume_replay(
        "send_main_command", incoming_req, Scope.LOCAL
    )
    assert res is None
    assert err is not None

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_search")
    replay.replay_ignore(
        request=BatchHttpRequest(requests=[HttpRequest(url="www.google.com")]),
        ignore_field=["headers.user-agent"],
    )
    res, err = replay.match_and_consume_replay(
        "send_main_command", incoming_req, Scope.LOCAL
    )
    assert err is None
    assert isinstance(res, MainCommandResponse)
    assert res.batch_http_request.responses[0].response.status_code == 200


def test_replay_ignore_times_limit(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    recorder.set_current_test("test_search")
    req1 = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/api/v1",
                    method="GET",
                    headers={"user-agent": "v1"},
                )
            ]
        )
    )
    req2 = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/api/v2",
                    method="GET",
                    headers={"user-agent": "v1"},
                )
            ]
        )
    )
    resp = MainCommandResponse(
        batch_http_request=BatchHttpResponse(
            responses=[HttpResult(response=HttpResponse(status_code=200))]
        )
    )
    recorder.record_call("send_main_command", req1, resp, Scope.LOCAL)
    recorder.record_call("send_main_command", req2, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_search")
    replay.replay_ignore(
        request=HttpRequest(url="www.google.com"),
        ignore_field=["headers.user-agent"],
    ).times(1)

    incoming1 = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/api/v1",
                    method="GET",
                    headers={"user-agent": "v2"},
                )
            ]
        )
    )
    res1, err1 = replay.match_and_consume_replay(
        "send_main_command", incoming1, Scope.LOCAL
    )
    assert err1 is None
    assert res1 is not None

    incoming2 = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/api/v2",
                    method="GET",
                    headers={"user-agent": "v2"},
                )
            ]
        )
    )
    res2, err2 = replay.match_and_consume_replay(
        "send_main_command", incoming2, Scope.LOCAL
    )
    assert res2 is None
    assert err2 is not None


def test_replay_ignore_regex_body(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    recorder.set_current_test("test_search")
    body_recorded = b'{"system_time": 1000000000, "client": "web", "version": "1.0"}'
    recorded_req = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/search",
                    method="POST",
                    body=body_recorded,
                )
            ]
        )
    )
    resp = MainCommandResponse(
        batch_http_request=BatchHttpResponse(
            responses=[HttpResult(response=HttpResponse(status_code=200))]
        )
    )
    recorder.record_call("send_main_command", recorded_req, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    body_incoming = b'{"system_time": 9999999999, "client": "web", "version": "1.0"}'
    incoming_req = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/search",
                    method="POST",
                    body=body_incoming,
                )
            ]
        )
    )

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_search")
    replay.replay_ignore(
        request=BatchHttpRequest(requests=[HttpRequest(url="www.google.com")]),
        ignore_field=["body"],
        regex=r'"system_time":\s*\d+',
    )

    res, err = replay.match_and_consume_replay(
        "send_main_command", incoming_req, Scope.LOCAL
    )
    assert err is None
    assert res is not None

    body_bad = b'{"system_time": 9999999999, "client": "mobile", "version": "1.0"}'
    incoming_bad = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(
                    url="https://www.google.com/search",
                    method="POST",
                    body=body_bad,
                )
            ]
        )
    )
    replay2 = Recorder(record_mode=False, expectations_file=expectations_path)
    replay2.set_current_test("test_search")
    replay2.replay_ignore(
        request=BatchHttpRequest(requests=[HttpRequest(url="www.google.com")]),
        ignore_field=["body"],
        regex=r'"system_time":\s*\d+',
    )
    res_bad, err_bad = replay2.match_and_consume_replay(
        "send_main_command", incoming_bad, Scope.LOCAL
    )
    assert res_bad is None
    assert err_bad is not None


def test_replay_ignore_test_name_scoping(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    recorder.set_current_test("test_search")
    req = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(url="https://www.google.com", headers={"token": "t1"})
            ]
        )
    )
    resp = MainCommandResponse(
        batch_http_request=BatchHttpResponse(
            responses=[HttpResult(response=HttpResponse(status_code=200))]
        )
    )
    recorder.record_call("send_main_command", req, resp, Scope.LOCAL)
    recorder.clear_current_test()

    recorder.set_current_test("test_other")
    recorder.record_call("send_main_command", req, resp, Scope.LOCAL)
    recorder.clear_current_test()

    recorder.save_recorded_expectations()

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_search")
    replay.replay_ignore(
        request=HttpRequest(url="www.google.com"),
        ignore_field=["headers.token"],
        test_name="test_search",
    )

    incoming = MainCommand(
        batch_http_request=BatchHttpRequest(
            requests=[
                HttpRequest(url="https://www.google.com", headers={"token": "t2"})
            ]
        )
    )
    res_search, err_search = replay.match_and_consume_replay(
        "send_main_command", incoming, Scope.LOCAL
    )
    assert err_search is None
    assert res_search is not None

    replay.clear_local_replay_ignore_rules()
    replay.set_current_test("test_other")
    res_other, err_other = replay.match_and_consume_replay(
        "send_main_command", incoming, Scope.LOCAL
    )
    assert res_other is None
    assert err_other is not None


def test_replay_ignore_main_command(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)

    recorder.set_current_test("test_secure")
    recorded_cmd = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="api_key_v1"))
    )
    resp = MainCommandResponse(
        get_secure=GetSecureResponse(data=PreferenceData(key="api_key_v1"))
    )
    recorder.record_call("send_main_command", recorded_cmd, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    # Replay with different key
    incoming_cmd = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="api_key_v2"))
    )

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_secure")
    replay.replay_ignore(
        request=MainCommand(get_secure=GetSecureRequest()),
        ignore_field=["get_secure.data.key"],
    )

    res, err = replay.match_and_consume_replay(
        "send_main_command", incoming_cmd, Scope.LOCAL
    )
    assert err is None
    assert isinstance(res, MainCommandResponse)
    assert res.get_secure.data.key == "api_key_v1"


def test_replay_ignore_other_calls(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)
    recorder.set_current_test("test_primitives")

    open_cmd = MainCommand(
        open_client_fd=OpenClientFdRequest(path="/var/run/moosync.sock")
    )
    open_resp = MainCommandResponse(open_client_fd=OpenClientFdResponse(sock_id=10))
    write_cmd = MainCommand(write_sock=WriteSockRequest(sock_id=10, buf=b"data"))
    write_resp = MainCommandResponse(write_sock=WriteSockResponse(bytes_written=4))
    read_cmd = MainCommand(read_sock=ReadSockRequest(sock_id=10, read_len=4))
    read_resp = MainCommandResponse(read_sock=ReadSockResponse(data=b"resp"))
    time_cmd = MainCommand(system_time=SystemTimeRequest())
    time_resp = MainCommandResponse(system_time=SystemTimeResponse(timestamp=12345))

    recorder.record_call("send_main_command", open_cmd, open_resp, Scope.LOCAL)
    recorder.record_call("send_main_command", write_cmd, write_resp, Scope.LOCAL)
    recorder.record_call("send_main_command", read_cmd, read_resp, Scope.LOCAL)
    recorder.record_call("send_main_command", time_cmd, time_resp, Scope.LOCAL)

    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    replay = Recorder(record_mode=False, expectations_file=expectations_path)
    replay.set_current_test("test_primitives")

    res, err = replay.match_and_consume_replay(
        "send_main_command", open_cmd, Scope.LOCAL
    )
    assert err is None and res.open_client_fd.sock_id == 10

    res, err = replay.match_and_consume_replay(
        "send_main_command", write_cmd, Scope.LOCAL
    )
    assert err is None and res.write_sock.bytes_written == 4

    res, err = replay.match_and_consume_replay(
        "send_main_command", read_cmd, Scope.LOCAL
    )
    assert err is None and res.read_sock.data == b"resp"

    res, err = replay.match_and_consume_replay(
        "send_main_command", time_cmd, Scope.LOCAL
    )
    assert err is None and res.system_time.timestamp == 12345


class FakeMoounit:
    def __init__(self, mapped_paths=None):
        self.passthrough = False
        self._mapped_paths = mapped_paths or {}
        self.socket_manager = None

    def send_command(self, _command):
        return None


def test_expect_command_and_handle_main_command():
    manager = ExpectationManager(recorder=Recorder(record_mode=False))
    cmd = MainCommand(get_song=GetSongRequest(options=GetSongOptions()))
    expected_resp = MainCommandResponse(get_song=GetSongResponse(songs=[Song()]))
    manager.expect_command(cmd, expected_resp)

    res_bytes = manager.handle_main_command(cmd.SerializeToString())
    res = MainCommandResponse.FromString(res_bytes)
    assert res.WhichOneof("response") == "get_song"
    assert len(res.get_song.songs) == 1

    wrong_cmd = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="secret"))
    )
    with pytest.raises(AssertionError, match="Unexpected command"):
        manager.handle_main_command(wrong_cmd.SerializeToString())

    rec_manager = ExpectationManager(recorder=Recorder(record_mode=True))
    rec_res_bytes = rec_manager.handle_main_command(wrong_cmd.SerializeToString())
    rec_res = MainCommandResponse.FromString(rec_res_bytes)
    assert rec_res.WhichOneof("response") == "get_secure"


def test_default_response_fallback():
    fake = FakeMoounit()
    manager = ExpectationManager(recorder=Recorder(record_mode=True), moounit=fake)
    assert not manager.passthrough_enabled

    time_cmd = MainCommand(system_time=SystemTimeRequest())
    res = MainCommandResponse.FromString(
        manager.handle_main_command(time_cmd.SerializeToString())
    )
    assert res.system_time.timestamp == 0

    open_cmd = MainCommand(open_client_fd=OpenClientFdRequest(path="test.sock"))
    res = MainCommandResponse.FromString(
        manager.handle_main_command(open_cmd.SerializeToString())
    )
    assert res.open_client_fd.sock_id == 100

    write_cmd = MainCommand(write_sock=WriteSockRequest(sock_id=1, buf=b"hello"))
    res = MainCommandResponse.FromString(
        manager.handle_main_command(write_cmd.SerializeToString())
    )
    assert res.write_sock.bytes_written == 5

    read_cmd = MainCommand(read_sock=ReadSockRequest(sock_id=1, read_len=10))
    res = MainCommandResponse.FromString(
        manager.handle_main_command(read_cmd.SerializeToString())
    )
    assert res.read_sock.data == b""

    http_req = BatchHttpRequest(
        requests=[HttpRequest(url="https://fallback.example.com", method="GET")]
    )
    http_cmd = MainCommand(batch_http_request=http_req)
    res = MainCommandResponse.FromString(
        manager.handle_main_command(http_cmd.SerializeToString())
    )
    assert (
        res.batch_http_request.SerializeToString()
        == default_batch_http_response(http_req).SerializeToString()
    )


def test_callable_return_values():
    manager = ExpectationManager(recorder=Recorder(record_mode=False))

    assert manager._get_value(lambda: 42) == 42
    assert manager._get_value("static") == "static"

    token = current_scope.set(Scope.LOCAL)
    try:
        manager.expect_system_time(
            SystemTimeRequest(), lambda: SystemTimeResponse(timestamp=99999)
        )
        res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(system_time=SystemTimeRequest()).SerializeToString()
            )
        )
        assert res.system_time.timestamp == 99999
    finally:
        current_scope.reset(token)

    token = current_scope.set(Scope.SESSION)
    try:
        manager.expect_open_client_fd(
            OpenClientFdRequest(path="test.sock"),
            lambda: OpenClientFdResponse(sock_id=42),
        )
        res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(
                    open_client_fd=OpenClientFdRequest(path="test.sock")
                ).SerializeToString()
            )
        )
        assert res.open_client_fd.sock_id == 42
    finally:
        current_scope.reset(token)


def test_recorder_filter():
    recorder = Recorder(record_mode=True, filter="target")

    # Call under non-matching test name should raise RuntimeError
    with pytest.raises(RuntimeError, match="not included in test filter"):
        recorder.set_current_test("other_test")

    # Call under matching test name should be recorded
    recorder.set_current_test("my_target_test")
    recorder.record_call("system_time", {}, 200, Scope.LOCAL)
    assert len(recorder.recorded_test_calls["my_target_test"]) == 1
    assert recorder.recorded_test_calls["my_target_test"][0]["response"] == 200
    recorder.clear_current_test()

    # Direct testing of _matches_filter
    assert _matches_filter(None, "anything")
    assert _matches_filter("foo", "foobar")
    assert not _matches_filter("baz", "foobar")
    assert _matches_filter(b"part", b"full_part_byte")
    assert not _matches_filter(b"missing", b"full_part_byte")


def test_recorder_filter_preserves_other_expectations(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    initial_data = {
        "tests": {
            "test_stay": [{"type": "system_time", "request": {}, "response": 111}],
            "test_update": [{"type": "system_time", "request": {}, "response": 222}],
        }
    }
    with open(expectations_path, "w", encoding="utf-8") as f:
        json.dump(initial_data, f, indent=2)

    recorder = Recorder(
        record_mode=True,
        expectations_file=expectations_path,
        test_filter="test_update",
    )
    recorder.set_current_test("test_update")
    recorder.record_call("system_time", {}, 999, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    with open(expectations_path, "r", encoding="utf-8") as f:
        saved_data = json.load(f)

    assert "tests" in saved_data
    assert saved_data["tests"]["test_stay"] == [
        {"type": "system_time", "request": {}, "response": 111}
    ]
    assert saved_data["tests"]["test_update"] == [
        {"type": "system_time", "request": {}, "response": 999}
    ]


def test_recorder_multiple_filters_preserve_others(tmp_path):
    expectations_path = str(tmp_path / "expectations.json")
    initial_data = {
        "tests": {
            "test_a": [{"type": "system_time", "request": {}, "response": 1}],
            "test_b": [{"type": "system_time", "request": {}, "response": 2}],
            "test_c": [{"type": "system_time", "request": {}, "response": 3}],
        }
    }
    with open(expectations_path, "w", encoding="utf-8") as f:
        json.dump(initial_data, f, indent=2)

    recorder = Recorder(
        record_mode=True,
        expectations_file=expectations_path,
        test_filter=["test_a", "test_b"],
    )
    recorder.set_current_test("test_a")
    recorder.record_call("system_time", {}, 10, Scope.LOCAL)
    recorder.clear_current_test()

    recorder.set_current_test("test_b")
    recorder.record_call("system_time", {}, 20, Scope.LOCAL)
    recorder.clear_current_test()

    recorder.save_recorded_expectations()

    with open(expectations_path, "r", encoding="utf-8") as f:
        saved_data = json.load(f)

    assert saved_data["tests"]["test_a"] == [
        {"type": "system_time", "request": {}, "response": 10}
    ]
    assert saved_data["tests"]["test_b"] == [
        {"type": "system_time", "request": {}, "response": 20}
    ]
    assert saved_data["tests"]["test_c"] == [
        {"type": "system_time", "request": {}, "response": 3}
    ]


class DummyItem:
    def __init__(self, name: str, nodeid: str):
        self.name = name
        self.nodeid = nodeid


class DummyConfig:
    def __init__(self, test_filter: str | None = None):
        self._test_filter = test_filter
        self.deselected_items = []
        self.hook = self

    def getoption(self, name: str, default=None):
        if name == "--test-filter":
            return self._test_filter
        return default

    def pytest_deselected(self, items):
        self.deselected_items.extend(items)


def test_pytest_collection_modifyitems():
    item1 = DummyItem("test_foo", "test_file.py::test_foo")
    item2 = DummyItem("test_bar", "test_file.py::test_bar")
    item3 = DummyItem("test_baz", "test_file.py::test_baz")

    # When no filter: nothing deselected
    items = [item1, item2, item3]
    config_none = DummyConfig(test_filter=None)
    pytest_collection_modifyitems(config_none, items)
    assert items == [item1, item2, item3]
    assert len(config_none.deselected_items) == 0

    # With single filter:
    items = [item1, item2, item3]
    config_single = DummyConfig(test_filter="test_foo")
    pytest_collection_modifyitems(config_single, items)
    assert items == [item1]
    assert config_single.deselected_items == [item2, item3]

    # With comma-separated filter:
    items = [item1, item2, item3]
    config_multi = DummyConfig(test_filter="test_foo, test_baz")
    pytest_collection_modifyitems(config_multi, items)
    assert items == [item1, item3]
    assert config_multi.deselected_items == [item2]


def test_session_expectations_lifecycle():
    token = current_scope.set(Scope.SESSION)
    try:
        manager = ExpectationManager(recorder=Recorder(record_mode=False))
        manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=100)
        )

        with pytest.raises(AssertionError, match="Unused session command expectations"):
            manager.verify_and_clear_session_expectations()

        manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=100)
        )
        res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(system_time=SystemTimeRequest()).SerializeToString()
            )
        )
        assert res.system_time.timestamp == 100
        manager.verify_and_clear_session_expectations()

        manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=200)
        )
        manager.clear_session_expectations()
        manager.verify_and_clear_session_expectations()
    finally:
        current_scope.reset(token)


def test_get_mapped_paths():
    fake = FakeMoounit(mapped_paths={"/ext/data": "/tmp/moosync_test"})
    manager = ExpectationManager(moounit=fake)
    assert manager.get_mapped_paths() == {"/ext/data": "/tmp/moosync_test"}

    manager_standalone = ExpectationManager(moounit=None)
    assert manager_standalone.get_mapped_paths() == {}


def test_verify_and_clear_local_expectations():
    token = current_scope.set(Scope.LOCAL)
    try:
        manager = ExpectationManager(recorder=Recorder(record_mode=False))
        manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=500)
        )

        with pytest.raises(AssertionError, match="Unused command expectations"):
            manager.verify_and_clear_local_expectations()

        manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=500)
        )
        res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(system_time=SystemTimeRequest()).SerializeToString()
            )
        )
        assert res.system_time.timestamp == 500
        manager.verify_and_clear_local_expectations()

        rec_manager = ExpectationManager(recorder=Recorder(record_mode=True))
        rec_manager.expect_system_time(
            SystemTimeRequest(), SystemTimeResponse(timestamp=600)
        )
        rec_manager.verify_and_clear_local_expectations()
        assert len(rec_manager.local_expectations) == 0
    finally:
        current_scope.reset(token)


def test_extism_http_interception(tmp_path):
    class FakeBuffer:
        def __init__(self, data: bytes):
            self._data = bytearray(data)

        def __bytes__(self) -> bytes:
            return bytes(self._data)

        def __setitem__(self, key, value):
            self._data[key] = value

    class FakeMemory:
        def __init__(self, offset: int, length: int):
            self.offset = offset
            self.length = length

    class FakePlugin:
        def __init__(self, req_data: bytes, body_data: bytes = b""):
            self._memory_store: dict[int, FakeBuffer] = {}
            self._next_offset = 100
            self._req_offset = self._store(req_data)
            self._body_offset = self._store(body_data) if body_data else 0
            self.allocations: list[FakeMemory] = []

        def _store(self, data: bytes) -> int:
            offset = self._next_offset
            self._next_offset += 1
            self._memory_store[offset] = FakeBuffer(data)
            return offset

        def memory_at_offset(self, offs: int):
            buf = self._memory_store.get(offs)
            length = len(buf._data) if buf else 0
            return FakeMemory(offs, length)

        def memory(self, mem):
            return self._memory_store.get(mem.offset, FakeBuffer(b""))

        def alloc(self, size: int):
            offset = self._next_offset
            self._next_offset += 1
            buf = FakeBuffer(b"\x00" * size)
            self._memory_store[offset] = buf
            fake_mem = FakeMemory(offset, size)
            self.allocations.append(fake_mem)
            return fake_mem

        def return_bytes(self, slot, value: bytes):
            slot.value = int.from_bytes(value, "little")

    recorder = Recorder(record_mode=False)
    recorder.replay_session_calls = [
        {
            "type": "send_main_command",
            "request": {
                "batch_http_request": {
                    "requests": [
                        {
                            "url": "https://api.test/data",
                            "method": "POST",
                            "headers": {"content-type": "application/json"},
                            "body": "eyJpZCI6MX0=",
                        }
                    ]
                }
            },
            "response": {
                "batch_http_request": {
                    "responses": [
                        {
                            "response": {
                                "status_code": 201,
                                "headers": {"x-res": "ok"},
                                "body": "eyJyZXN1bHQiOiAid29ya2VkIn0=",
                            }
                        }
                    ]
                }
            },
        }
    ]

    moounit = Moounit.__new__(Moounit)
    moounit.passthrough = False
    moounit.recorder = recorder
    moounit.manager = ExpectationManager(recorder=recorder, moounit=moounit)
    moounit._host_exception = None
    moounit._temp_dirs = []
    moounit._mapped_paths = {}

    uid = uuid.uuid4()
    moounit._plugin_id = uid
    Moounit._instances[uid] = moounit

    try:
        manifest_proto = ExtensionManifest(
            moosync_extension=True,
            package_name="mock_ext",
            display_name="mock_ext",
            version="1.0.0",
            extension_entry="entry.wasm",
        )
        (tmp_path / "manifest.pb").write_bytes(manifest_proto.SerializeToString())
        (tmp_path / "entry.wasm").write_bytes(b"\x00asm\x01\x00\x00\x00")

        new_id, compiled = moounit._get_extism_manifest(
            moounit._parse_manifest(str(tmp_path))
        )
        Moounit._instances[new_id] = moounit
        fns_by_name = {f.name: f for f in compiled.functions}

        assert "http_request" in fns_by_name
        assert "http_status_code" in fns_by_name
        assert "http_headers" in fns_by_name

        req_fn = fns_by_name["http_request"]
        status_fn = fns_by_name["http_status_code"]
        headers_fn = fns_by_name["http_headers"]

        raw_req_fn = req_fn.func
        raw_status_fn = status_fn.func
        raw_headers_fn = headers_fn.func

        # Call wrapped host functions
        req_payload = json.dumps(
            {
                "url": "https://api.test/data",
                "method": "POST",
                "headers": {"content-type": "application/json"},
            }
        ).encode("utf-8")
        body_payload = b'{"id":1}'

        plugin = FakePlugin(req_payload, body_payload)
        in_slots = [
            extism.Val(extism.ValType.I64, plugin._req_offset),
            extism.Val(extism.ValType.I64, plugin._body_offset),
        ]
        out_slots = [extism.Val(extism.ValType.I64, 0)]
        raw_req_fn(plugin, in_slots, out_slots)
        resp_mem = plugin.allocations[0]
        assert bytes(plugin.memory(resp_mem)) == b'{"result": "worked"}'

        out_status = [extism.Val(extism.ValType.I32, 0)]
        raw_status_fn(plugin, [], out_status)
        assert out_status[0].value == 201

        out_headers = [extism.Val(extism.ValType.I64, 0)]
        raw_headers_fn(plugin, [], out_headers)
        headers_mem = plugin.allocations[1]
        res_headers = json.loads(bytes(plugin.memory(headers_mem)).decode("utf-8"))
        assert res_headers == {"x-res": "ok"}
    finally:
        if uid in Moounit._instances:
            del Moounit._instances[uid]
        if "new_id" in locals() and new_id in Moounit._instances:
            del Moounit._instances[new_id]


def test_sanitize_main_command_preferences():
    pkg = "my.ext"
    cmd1 = MainCommand(
        get_preference=GetPreferenceRequest(data=PreferenceData(key="theme"))
    )
    sanitize_main_command(cmd1, pkg)
    assert cmd1.get_preference.data.key == "my.ext.theme"
    sanitize_main_command(cmd1, pkg)
    assert cmd1.get_preference.data.key == "my.ext.theme"

    cmd2 = MainCommand(
        set_preference=SetPreferenceRequest(data=PreferenceData(key="volume"))
    )
    sanitize_main_command(cmd2, pkg)
    assert cmd2.set_preference.data.key == "my.ext.volume"

    cmd3 = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="auth_token"))
    )
    sanitize_main_command(cmd3, pkg)
    assert cmd3.get_secure.data.key == "my.ext.auth_token"

    cmd4 = MainCommand(
        set_secure=SetSecureRequest(data=PreferenceData(key="refresh_token"))
    )
    sanitize_main_command(cmd4, pkg)
    assert cmd4.set_secure.data.key == "my.ext.refresh_token"


def test_sanitize_main_command_cache():
    pkg = "my.ext"
    cmd1 = MainCommand(get_cache=GetCacheRequest(key="cached_token"))
    sanitize_main_command(cmd1, pkg)
    assert cmd1.get_cache.key == "my.ext.cached_token"
    sanitize_main_command(cmd1, pkg)
    assert cmd1.get_cache.key == "my.ext.cached_token"

    cmd2 = MainCommand(set_cache=SetCacheRequest(key="session_data", data=b"abc"))
    sanitize_main_command(cmd2, pkg)
    assert cmd2.set_cache.key == "my.ext.session_data"


def test_sanitize_main_command_entities():
    pkg = "my.ext"
    song = Song(
        song=InnerSong(id="s1"),
        album=Album(album_id="al1"),
        artists=[Artist(artist_id="ar1")],
        genre=[Genre(genre_id="g1")],
    )

    cmd = MainCommand(add_songs=AddSongsRequest(songs=[song]))
    sanitize_main_command(cmd, pkg)
    assert cmd.add_songs.songs[0].song.id == "my.ext:s1"
    assert cmd.add_songs.songs[0].album.album_id == "my.ext:al1"
    assert cmd.add_songs.songs[0].artists[0].artist_id == "my.ext:ar1"
    assert cmd.add_songs.songs[0].genre[0].genre_id == "my.ext:g1"

    pl_cmd = MainCommand(
        add_playlist=AddPlaylistRequest(playlist=Playlist(playlist_id="p1"))
    )
    sanitize_main_command(pl_cmd, pkg)
    assert pl_cmd.add_playlist.playlist.playlist_id == "my.ext:p1"

    acc_cmd = MainCommand(
        set_account=SetAccountRequest(account=ExtensionAccountDetail(id="acc1"))
    )
    sanitize_main_command(acc_cmd, pkg)
    assert acc_cmd.set_account.account.package_name == "my.ext"

    empty_song_cmd = MainCommand(add_songs=AddSongsRequest(songs=[Song()]))
    with pytest.raises(ValueError, match="Song cannot be empty"):
        sanitize_main_command(empty_song_cmd, pkg)


def test_sanitize_extension_response():
    pkg = "my.ext"

    resp1 = ExtensionCommandResponse(
        requested_playlists=RequestedPlaylistsResponse(
            playlists=[Playlist(playlist_id="p1", playlist_name="Favorites")]
        )
    )
    sanitize_extension_response(resp1, pkg)
    assert resp1.requested_playlists.playlists[0].playlist_id == "my.ext:p1"
    assert resp1.requested_playlists.playlists[0].extension == "my.ext"

    resp2 = ExtensionCommandResponse(
        requested_search_result=RequestedSearchResultResponse(
            songs=[
                Song(
                    song=InnerSong(id="s1", title="Song 1"),
                    album=Album(album_id="al1", album_name="Album 1"),
                    artists=[Artist(artist_id="ar1", artist_name="Artist 1")],
                    genre=[Genre(genre_id="g1")],
                )
            ],
            playlists=[Playlist(playlist_id="p2")],
            artists=[Artist(artist_id="ar2")],
            albums=[Album(album_id="al2")],
        )
    )
    sanitize_extension_response(resp2, pkg)
    s = resp2.requested_search_result.songs[0]
    assert s.song.id == "my.ext:s1"
    assert s.song.extension == "my.ext"
    assert s.album.album_id == "my.ext:al1"
    assert s.album.extension == "my.ext"
    assert s.artists[0].artist_id == "my.ext:ar1"
    assert s.artists[0].extension == "my.ext"
    assert s.genre[0].genre_id == "my.ext:g1"
    assert resp2.requested_search_result.playlists[0].playlist_id == "my.ext:p2"
    assert resp2.requested_search_result.playlists[0].extension == "my.ext"
    assert resp2.requested_search_result.artists[0].artist_id == "my.ext:ar2"
    assert resp2.requested_search_result.artists[0].extension == "my.ext"
    assert resp2.requested_search_result.albums[0].album_id == "my.ext:al2"
    assert resp2.requested_search_result.albums[0].extension == "my.ext"


def test_expectation_manager_sanitization():
    class DummyMoounit:
        package_name = "test.pkg"
        passthrough = False

    mgr = ExpectationManager(moounit=DummyMoounit())

    mgr.expect_command(
        MainCommand(get_secure=GetSecureRequest(data=PreferenceData(key="my_secret"))),
        MainCommandResponse(
            get_secure=GetSecureResponse(data=PreferenceData(key="test.pkg.my_secret"))
        ),
    )

    raw_cmd = MainCommand(
        get_secure=GetSecureRequest(data=PreferenceData(key="my_secret"))
    )
    resp_bytes = mgr.handle_main_command(raw_cmd.SerializeToString())
    resp = MainCommandResponse.FromString(resp_bytes)
    assert resp.WhichOneof("response") == "get_secure"

    bad_cmd = MainCommand(add_songs=AddSongsRequest(songs=[Song()]))
    err_resp_bytes = mgr.handle_main_command(bad_cmd.SerializeToString())
    err_resp = MainCommandResponse.FromString(err_resp_bytes)
    assert err_resp.WhichOneof("response") == "error"
    assert "Song cannot be empty" in err_resp.error.message


def test_send_command_provider_scopes_and_login_assertions():
    from core.types.protos.extensions_pb2 import (
        PerformAccountLoginRequest,
        RequestedPlaylistsRequest,
    )

    class MockPlugin:
        def call(self, _fn, _data):
            return ExtensionCommandResponse().SerializeToString()

    moo = Moounit.__new__(Moounit)
    moo.package_name = "test.ext"
    moo.plugin = MockPlugin()
    moo._host_exception = None
    moo.manifest = ExtensionManifest(
        scopes=[
            ScopePermission(
                scope=ExtensionProviderScope.SEARCH, justification="Search catalog"
            )
        ]
    )
    moo.manager = ExpectationManager(moounit=moo)

    with pytest.raises(
        AssertionError,
        match="extension does not have required scope 'PLAYLISTS'",
    ):
        moo.send_command(
            ExtensionCommand(requested_playlists=RequestedPlaylistsRequest())
        )

    with pytest.raises(
        AssertionError, match="extension does not have required scope 'ACCOUNTS'"
    ):
        moo.send_command(
            ExtensionCommand(
                perform_account_login=PerformAccountLoginRequest(login_status=True)
            )
        )

    moo.manifest.scopes.append(
        ScopePermission(
            scope=ExtensionProviderScope.ACCOUNTS, justification="Account login"
        )
    )

    with pytest.raises(AssertionError, match="no account exists"):
        moo.send_command(
            ExtensionCommand(
                perform_account_login=PerformAccountLoginRequest(login_status=True)
            )
        )

    moo.manager.accounts["acc1"] = ExtensionAccountDetail(id="acc1")
    with pytest.raises(AssertionError, match="account 'nonexistent' does not exist"):
        moo.send_command(
            ExtensionCommand(
                perform_account_login=PerformAccountLoginRequest(
                    account_id="nonexistent", login_status=True
                )
            )
        )

    resp = moo.send_command(
        ExtensionCommand(
            perform_account_login=PerformAccountLoginRequest(
                account_id="acc1", login_status=True
            )
        )
    )
    assert resp is not None


def test_process_and_player_defaults():
    spawn_cmd = MainCommand(spawn_process=SpawnProcessRequest(path="test.sh"))
    res = default_main_command_response(spawn_cmd)
    assert res.spawn_process.process_id == 1
    assert res.spawn_process.pid == 1234

    write_cmd = MainCommand(
        write_process_stdin=WriteProcessStdinRequest(process_id=1, data=b"hi")
    )
    res = default_main_command_response(write_cmd)
    assert res.write_process_stdin.bytes_written == 2

    read_cmd = MainCommand(read_process_stdout=ReadProcessStdoutRequest(process_id=1))
    res = default_main_command_response(read_cmd)
    assert res.read_process_stdout.data == b""

    kill_cmd = MainCommand(kill_process=KillProcessRequest(process_id=1))
    res = default_main_command_response(kill_cmd)
    assert res.kill_process.success is True

    status_cmd = MainCommand(get_process_status=GetProcessStatusRequest(process_id=1))
    res = default_main_command_response(status_cmd)
    assert res.get_process_status.is_running is True

    notify_cmd = MainCommand(notify_player_event=NotifyPlayerEventRequest())
    res = default_main_command_response(notify_cmd)
    assert res.WhichOneof("response") == "notify_player_event"


def test_player_provider_scope_enforcement():
    class MockPlugin:
        def call(self, _fn, _data):
            return ExtensionCommandResponse().SerializeToString()

    moo = Moounit.__new__(Moounit)
    moo.package_name = "test.player_scope"
    moo.plugin = MockPlugin()
    moo._host_exception = None
    moo.manifest = ExtensionManifest(scopes=[])
    moo.manager = ExpectationManager(moounit=moo)

    with pytest.raises(
        AssertionError, match="extension does not have required scope 'PLAYER_PROVIDER'"
    ):
        moo.can_play(CanPlayRequest(src="spotify:track:123"))

    moo.manifest.scopes.append(
        ScopePermission(
            scope=ExtensionProviderScope.PLAYER_PROVIDER,
            justification="Custom playback",
        )
    )
    res = moo.can_play(CanPlayRequest(src="spotify:track:123"))
    assert res is not None


def test_player_methods_warning_when_methods_missing():
    class MockPlugin:
        def call(self, _fn, _data):
            return ExtensionCommandResponse().SerializeToString()

    moo = Moounit.__new__(Moounit)
    moo.package_name = "test.player_warning"
    moo.plugin = MockPlugin()
    moo._host_exception = None
    moo.manifest = ExtensionManifest(
        scopes=[
            ScopePermission(
                scope=ExtensionProviderScope.PLAYER_PROVIDER,
                justification="Custom playback",
            )
        ]
    )
    moo.manager = ExpectationManager(moounit=moo)

    moo.can_play(CanPlayRequest(src="spotify:track:123"))

    with pytest.warns(
        UserWarning,
        match=r"\[Moosync Extension Warning\] Not all player methods are registered or called\. Missing: player_play",
    ):
        moo.close()


def test_process_manager_binary_hash_validation(tmp_path):
    from moounit.passthrough import RealProcessManager

    allowed_dir = tmp_path / "bin"
    allowed_dir.mkdir()
    script_path = allowed_dir / "helper.sh"
    script_bytes = b"#!/bin/sh\necho ok\n"
    script_path.write_bytes(script_bytes)

    sha256_hex = hashlib.sha256(script_bytes).hexdigest()
    sha512_hex = hashlib.sha512(script_bytes).hexdigest()
    md5_hex = hashlib.md5(script_bytes).hexdigest()

    manager = RealProcessManager(
        allowed_binaries=[
            BinaryPermission(
                name="/guest/bin/helper.sh",
                hashes={"sha256": sha256_hex, "sha512": sha512_hex, "md5": md5_hex},
                justification="Run test helper",
            )
        ]
    )
    manager.mapped_paths = {"/guest/bin": str(allowed_dir)}

    resp = manager.spawn_process(SpawnProcessRequest(path="/guest/bin/helper.sh"))
    assert resp.process_id == 1
    assert resp.pid > 0
    manager.kill_process(KillProcessRequest(process_id=resp.process_id))

    with pytest.raises(PermissionError, match="not permitted by manifest"):
        manager.spawn_process(SpawnProcessRequest(path="/guest/bin/other.sh"))

    outside_bin = tmp_path / "outside.sh"
    outside_bin.write_bytes(script_bytes)
    with pytest.raises(PermissionError, match="not inside any allowed_paths"):
        manager.spawn_process(SpawnProcessRequest(path=str(outside_bin)))

    bad_hash_manager = RealProcessManager(
        allowed_binaries=[
            BinaryPermission(
                name="/guest/bin/helper.sh",
                hashes={"sha256": "0" * 64},
                justification="Run test helper",
            )
        ]
    )
    bad_hash_manager.mapped_paths = {"/guest/bin": str(allowed_dir)}
    with pytest.raises(PermissionError, match="hash mismatch"):
        bad_hash_manager.spawn_process(SpawnProcessRequest(path="/guest/bin/helper.sh"))

    empty_hash_manager = RealProcessManager(
        allowed_binaries=[
            BinaryPermission(
                name="/guest/bin/helper.sh",
                hashes={},
                justification="Run test helper",
            )
        ]
    )
    empty_hash_manager.mapped_paths = {"/guest/bin": str(allowed_dir)}
    with pytest.raises(PermissionError, match="no hashes declared"):
        empty_hash_manager.spawn_process(
            SpawnProcessRequest(path="/guest/bin/helper.sh")
        )


def test_real_websocket_manager_pushes_events():
    import base64
    import socket
    import threading
    from core.types.protos.extensions_pb2 import WsConnectRequest, WsCloseRequest
    from moounit.passthrough import RealWebSocketManager

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def handle_client():
        conn, _ = server.accept()
        req = conn.recv(4096).decode("utf-8", errors="ignore")
        key = ""
        for line in req.splitlines():
            if line.lower().startswith("sec-websocket-key:"):
                key = line.split(":", 1)[1].strip()
        accept = base64.b64encode(
            hashlib.sha1(
                (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
            ).digest()
        ).decode()
        conn.sendall(
            (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode()
        )
        # Send text frame "pong"
        payload = b"pong"
        conn.sendall(bytes([0x81, len(payload)]) + payload)
        # Send binary frame b"\x01\x02"
        bin_payload = b"\x01\x02"
        conn.sendall(bytes([0x82, len(bin_payload)]) + bin_payload)
        # Send close frame
        conn.sendall(bytes([0x88, 0x00]))
        conn.close()
        server.close()

    t = threading.Thread(target=handle_client, daemon=True)
    t.start()

    events = []
    done = threading.Event()

    def on_event(ev):
        events.append(ev)
        if ev.WhichOneof("event") == "closed":
            done.set()

    manager = RealWebSocketManager(["127.0.0.1"], event_callback=on_event)
    resp = manager.ws_connect(WsConnectRequest(url=f"ws://127.0.0.1:{port}/ws"))
    assert resp.connection_id == 1
    assert done.wait(timeout=3.0)
    manager.ws_close(WsCloseRequest(connection_id=resp.connection_id))

    assert len(events) == 3
    assert events[0].WhichOneof("event") == "text"
    assert events[0].text == "pong"
    assert events[1].WhichOneof("event") == "binary"
    assert events[1].binary == b"\x01\x02"
    assert events[2].WhichOneof("event") == "closed"


def test_real_process_manager_pushes_events(tmp_path):
    import threading
    from moounit.passthrough import RealProcessManager

    script = tmp_path / "emit.sh"
    script.write_text("#!/bin/sh\necho out_msg\necho err_msg >&2\nexit 7\n")
    script.chmod(0o755)
    raw = script.read_bytes()
    perm = BinaryPermission(
        name="emit.sh",
        hashes={"sha256": hashlib.sha256(raw).hexdigest()},
        justification="test",
    )

    events = []
    done = threading.Event()

    def on_event(ev):
        events.append(ev)
        if ev.WhichOneof("event") == "exited":
            done.set()

    manager = RealProcessManager(allowed_binaries=[perm], event_callback=on_event)
    manager.mapped_paths = {"/guest/bin": str(tmp_path)}
    resp = manager.spawn_process(SpawnProcessRequest(path="/guest/bin/emit.sh"))
    assert resp.process_id == 1
    assert done.wait(timeout=3.0)
    manager.close_all()

    stdout = b"".join(
        e.output.stdout for e in events if e.WhichOneof("event") == "output"
    )
    stderr = b"".join(
        e.output.stderr for e in events if e.WhichOneof("event") == "output"
    )
    exits = [e.exited for e in events if e.WhichOneof("event") == "exited"]
    assert stdout == b"out_msg\n"
    assert stderr == b"err_msg\n"
    assert exits == [7]


def _make_stub_manifest(webview_keys):
    from types import SimpleNamespace

    return SimpleNamespace(
        package_name="app.test.webview",
        display_name="WebView Test",
        permissions=SimpleNamespace(webview_keys=webview_keys),
    )


def _make_stub_webview_config(keys=None, completion_url_prefix=None):
    from types import SimpleNamespace

    return SimpleNamespace(
        keys=keys or [],
        completion_url_prefix=completion_url_prefix,
    )


def test_webview_login_record_and_replay_roundtrip(tmp_path):
    from types import SimpleNamespace

    manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="cookie",
                origin="https://music.example.com",
                key="session",
                database=None,
                store=None,
                justification="Session cookie",
            ),
            SimpleNamespace(
                storage="local_storage",
                origin="https://music.example.com",
                key="token",
                database=None,
                store=None,
                justification="Auth token",
            ),
            SimpleNamespace(
                storage="indexed_db",
                origin="https://music.example.com",
                key="k1",
                database="auth_db",
                store="sessions",
                justification="Session record",
            ),
        ]
    )
    config = _make_stub_webview_config()
    expectations_path = tmp_path / "webview_expectations.json"

    recorder = Recorder(record_mode=True, expectations_file=str(expectations_path))
    recorder.set_current_test("test_webview_login")
    manager = ExpectationManager(recorder=recorder)
    token = current_scope.set(Scope.LOCAL)
    try:
        manager.expect_webview_login(
            cookies={"session": "tok123", "undeclared_cookie": "drop_me"},
            local_storage={"token": "ls_val"},
            indexed_db=[
                {
                    "database": "auth_db",
                    "store": "sessions",
                    "key": "k1",
                    "value": "v1",
                }
            ],
            final_url="https://music.example.com/done",
        )
        recorded = manager.resolve_webview_login(
            "https://music.example.com/login", config, manifest
        )
        assert recorded["final_url"] == "https://music.example.com/done"
        assert recorded["captured_keys"] == [
            {
                "storage": "cookie",
                "origin": "https://music.example.com",
                "key": "session",
                "value": "tok123",
            },
            {
                "storage": "local_storage",
                "origin": "https://music.example.com",
                "key": "token",
                "value": "ls_val",
            },
            {
                "storage": "indexed_db",
                "origin": "https://music.example.com",
                "key": "k1",
                "database": "auth_db",
                "store": "sessions",
                "value": "v1",
            },
        ]
    finally:
        current_scope.reset(token)
        recorder.clear_current_test()
    recorder.save_recorded_expectations()

    replay_recorder = Recorder(
        record_mode=False, expectations_file=str(expectations_path)
    )
    replay_recorder.set_current_test("test_webview_login")
    replay_manager = ExpectationManager(recorder=replay_recorder)
    token = current_scope.set(Scope.LOCAL)
    try:
        replayed = replay_manager.resolve_webview_login(
            "https://music.example.com/login", config, manifest
        )
        assert replayed == recorded
    finally:
        current_scope.reset(token)
        replay_recorder.clear_current_test()


def test_webview_login_record_mode_requires_manual_expectation():
    from types import SimpleNamespace

    manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="cookie",
                origin="https://music.example.com",
                key="session",
                database=None,
                store=None,
                justification="Session cookie",
            )
        ]
    )
    recorder = Recorder(record_mode=True)
    recorder.set_current_test("test_missing_expectation")
    manager = ExpectationManager(recorder=recorder)
    token = current_scope.set(Scope.LOCAL)
    try:
        with pytest.raises(AssertionError, match="expect_webview_login"):
            manager.resolve_webview_login(
                "https://music.example.com/login",
                _make_stub_webview_config(),
                manifest,
            )
    finally:
        current_scope.reset(token)
        recorder.clear_current_test()


def test_webview_login_validates_manifest_and_selectors():
    from types import SimpleNamespace
    from moounit.webview import build_captured_entries, resolve_allowed_webview_rules

    base_manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="cookie",
                origin="https://a.example.com",
                key="sid",
                database=None,
                store=None,
                justification="Site A",
            ),
            SimpleNamespace(
                storage="cookie",
                origin="https://b.example.com",
                key="sid",
                database=None,
                store=None,
                justification="Site B",
            ),
        ]
    )

    with pytest.raises(ValueError, match="not declared"):
        resolve_allowed_webview_rules(
            base_manifest,
            "https://a.example.com/login",
            _make_stub_webview_config(
                keys=[
                    SimpleNamespace(
                        storage="cookie",
                        origin="https://a.example.com",
                        key="missing",
                        database=None,
                        store=None,
                    )
                ]
            ),
        )

    no_justification_manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="cookie",
                origin="https://a.example.com",
                key="sid",
                database=None,
                store=None,
                justification="   ",
            )
        ]
    )
    with pytest.raises(ValueError, match="justification"):
        resolve_allowed_webview_rules(
            no_justification_manifest,
            "https://a.example.com/login",
            _make_stub_webview_config(),
        )

    for bad_origin in ("https://*.example.com", "http://example.com"):
        bad_manifest = _make_stub_manifest(
            [
                SimpleNamespace(
                    storage="cookie",
                    origin=bad_origin,
                    key="sid",
                    database=None,
                    store=None,
                    justification="Auth",
                )
            ]
        )
        with pytest.raises(ValueError):
            resolve_allowed_webview_rules(
                bad_manifest,
                "https://a.example.com/login",
                _make_stub_webview_config(),
            )

    bad_idb_manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="indexed_db",
                origin="https://a.example.com",
                key="k",
                database="db",
                store="",
                justification="Auth",
            )
        ]
    )
    with pytest.raises(ValueError, match="database.*store"):
        resolve_allowed_webview_rules(
            bad_idb_manifest,
            "https://a.example.com/login",
            _make_stub_webview_config(),
        )

    allowed = resolve_allowed_webview_rules(
        base_manifest, "https://a.example.com/login", _make_stub_webview_config()
    )
    with pytest.raises(ValueError, match="Ambiguous"):
        build_captured_entries(allowed, cookies={"sid": "val"})

    disambiguated = build_captured_entries(
        allowed, cookies={("https://b.example.com", "sid"): "val_b"}
    )
    assert disambiguated == [
        {
            "storage": "cookie",
            "origin": "https://b.example.com",
            "key": "sid",
            "value": "val_b",
        }
    ]


def test_webview_login_unused_expectation_verified_in_replay_only():
    replay_manager = ExpectationManager(recorder=Recorder(record_mode=False))
    token = current_scope.set(Scope.LOCAL)
    try:
        replay_manager.expect_webview_login(cookies={"session": "tok"})
        with pytest.raises(AssertionError, match="Unused WebView login expectations"):
            replay_manager.verify_and_clear_local_expectations()
    finally:
        current_scope.reset(token)

    record_manager = ExpectationManager(recorder=Recorder(record_mode=True))
    token = current_scope.set(Scope.LOCAL)
    try:
        record_manager.expect_webview_login(cookies={"session": "tok"})
        record_manager.verify_and_clear_local_expectations()
    finally:
        current_scope.reset(token)


def test_complete_webview_login_forwards_to_oauth_callback():
    from types import SimpleNamespace

    manifest = _make_stub_manifest(
        [
            SimpleNamespace(
                storage="cookie",
                origin="https://music.example.com",
                key="session",
                database=None,
                store=None,
                justification="Session cookie",
            )
        ]
    )
    recorder = Recorder(record_mode=True)
    recorder.set_current_test("test_complete_webview_login")
    instance = object.__new__(Moounit)
    instance.manifest = manifest
    instance.recorder = recorder
    instance.manager = ExpectationManager(recorder=recorder, moounit=instance)
    captured_requests = []
    instance.oauth_callback = lambda req: (captured_requests.append(req) or "ok")

    login_response = SimpleNamespace(
        url="https://music.example.com/login",
        webview=_make_stub_webview_config(
            completion_url_prefix="https://music.example.com/callback"
        ),
    )

    token = current_scope.set(Scope.LOCAL)
    try:
        instance.expect_webview_login(
            cookies={"session": "abc", "ignored": "xyz"},
            final_url="https://music.example.com/callback?ok=1",
        )
        result = instance.complete_webview_login(login_response)
    finally:
        current_scope.reset(token)
        recorder.clear_current_test()

    assert result == "ok"
    assert len(captured_requests) == 1
    assert (
        captured_requests[0].callback_uri == "https://music.example.com/callback?ok=1"
    )
    recorded_calls = recorder.recorded_test_calls["test_complete_webview_login"]
    assert len(recorded_calls) == 1
    assert recorded_calls[0]["type"] == "webview_login"
    assert recorded_calls[0]["response"]["captured_keys"] == [
        {
            "storage": "cookie",
            "origin": "https://music.example.com",
            "key": "session",
            "value": "abc",
        }
    ]


def test_default_get_network_status_is_online():
    cmd = MainCommand(get_network_status=GetNetworkStatusRequest())
    res = default_main_command_response(cmd)

    assert res.WhichOneof("response") == "get_network_status"
    assert res.get_network_status.is_online is True


def test_get_network_status_falls_back_to_online_in_replay_mode():
    recorder = Recorder(record_mode=False)
    recorder.set_current_test("test_net_fallback")
    queued_cmd = {
        "type": "send_main_command",
        "request": {"get_cache": {"key": "existing"}},
        "response": {"get_cache": {}},
    }
    recorder.replay_test_calls["test_net_fallback"] = [queued_cmd]
    manager = ExpectationManager(recorder=recorder)
    token = current_scope.set(Scope.LOCAL)
    try:
        empty_manager = ExpectationManager(recorder=Recorder(record_mode=False))
        empty_res = MainCommandResponse.FromString(
            empty_manager.handle_main_command(
                MainCommand(
                    get_network_status=GetNetworkStatusRequest()
                ).SerializeToString()
            )
        )
        queued_res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(
                    get_network_status=GetNetworkStatusRequest()
                ).SerializeToString()
            )
        )
    finally:
        current_scope.reset(token)
        recorder.clear_current_test()

    assert empty_res.get_network_status.is_online is True
    assert queued_res.get_network_status.is_online is True
    assert recorder.replay_test_calls["test_net_fallback"] == [queued_cmd]


def test_get_network_status_explicit_offline_expectation_overrides_default():
    manager = ExpectationManager(recorder=Recorder(record_mode=False))
    token = current_scope.set(Scope.LOCAL)
    try:
        manager.expect_command(
            MainCommand(get_network_status=GetNetworkStatusRequest()),
            MainCommandResponse(
                get_network_status=GetNetworkStatusResponse(is_online=False)
            ),
            times=1,
        )
        res = MainCommandResponse.FromString(
            manager.handle_main_command(
                MainCommand(
                    get_network_status=GetNetworkStatusRequest()
                ).SerializeToString()
            )
        )
        manager.verify_and_clear_local_expectations()
    finally:
        current_scope.reset(token)

    assert res.get_network_status.is_online is False


def test_partial_match_rejects_different_oneof_with_ignored_fields():
    actual = MainCommand(get_network_status=GetNetworkStatusRequest())

    reg_matched, _ = partial_match(
        MainCommand(register_user_preference=RegisterUserPreferenceRequest()),
        actual,
        ignored_fields=["register_user_preference.prefs"],
    )
    sec_matched, _ = partial_match(
        MainCommand(set_secure=SetSecureRequest(data=PreferenceData(key="k"))),
        actual,
        ignored_fields=["set_cache.data"],
    )
    http_matched, _ = partial_match(
        MainCommand(batch_http_request=BatchHttpRequest()),
        actual,
        ignored_fields=["requests"],
    )

    assert reg_matched is False
    assert sec_matched is False
    assert http_matched is False


def test_recorder_gzip_expectations_roundtrip(tmp_path):
    expectations_path = str(tmp_path / "expectations.json.gz")
    recorder = Recorder(record_mode=True, expectations_file=expectations_path)
    cmd = MainCommand(get_network_status=GetNetworkStatusRequest())
    resp = MainCommandResponse(
        get_network_status=GetNetworkStatusResponse(is_online=False)
    )

    recorder.set_current_test("test_gz_roundtrip")
    recorder.record_call("send_main_command", cmd, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    with gzip.open(expectations_path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    replay_recorder = Recorder(record_mode=False, expectations_file=expectations_path)
    replay_recorder.set_current_test("test_gz_roundtrip")
    replayed, err = replay_recorder.match_and_consume_replay(
        "send_main_command", cmd, Scope.LOCAL
    )

    assert "test_gz_roundtrip" in data["tests"]
    assert err is None
    assert isinstance(replayed, MainCommandResponse)
    assert replayed.get_network_status.is_online is False


def test_recorder_gzip_expectations_filtered_merge(tmp_path):
    expectations_path = str(tmp_path / "expectations.json.gz")
    with gzip.open(expectations_path, "wt", encoding="utf-8") as f:
        json.dump({"tests": {"test_existing": []}}, f)
    recorder = Recorder(
        record_mode=True,
        expectations_file=expectations_path,
        test_filter="test_new",
    )
    cmd = MainCommand(get_network_status=GetNetworkStatusRequest())
    resp = MainCommandResponse(
        get_network_status=GetNetworkStatusResponse(is_online=True)
    )

    recorder.set_current_test("test_new")
    recorder.record_call("send_main_command", cmd, resp, Scope.LOCAL)
    recorder.clear_current_test()
    recorder.save_recorded_expectations()

    with gzip.open(expectations_path, "rt", encoding="utf-8") as f:
        data = json.load(f)

    assert "test_existing" in data["tests"]
    assert "test_new" in data["tests"]
    assert len(data["tests"]["test_new"]) == 1


def test_sanitize_extension_command_caps_recommendation_exclusions():
    ids = [f"ext:{i}" for i in range(MAX_RECOMMENDATION_EXCLUSIONS + 25)]
    keys = [f"title {i}|artist {i}" for i in range(MAX_RECOMMENDATION_EXCLUSIONS + 10)]
    cmd = ExtensionCommand(
        requested_recommendations=RequestedRecommendationsRequest(
            exclude_song_ids=ids,
            exclude_titles_artists=keys,
        )
    )

    sanitize_extension_command(cmd, "app.moosync.test")

    req = cmd.requested_recommendations
    assert cmd.package_name == "app.moosync.test"
    assert list(req.exclude_song_ids) == ids[:MAX_RECOMMENDATION_EXCLUSIONS]
    assert list(req.exclude_titles_artists) == keys[:MAX_RECOMMENDATION_EXCLUSIONS]


def test_sanitize_extension_command_preserves_short_recommendation_exclusions():
    ids = ["ext:a", "other:b", "local:c"]
    keys = ["song a|artist a", "song b|artist b"]
    cmd = ExtensionCommand(
        requested_recommendations=RequestedRecommendationsRequest(
            exclude_song_ids=ids,
            exclude_titles_artists=keys,
        )
    )

    sanitize_extension_command(cmd, "app.moosync.test")

    req = cmd.requested_recommendations
    assert list(req.exclude_song_ids) == ids
    assert list(req.exclude_titles_artists) == keys
