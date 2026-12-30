load("@aspect_rules_py//py:defs.bzl", "py_library", "py_test")
load("//tools/sdk_generator:defs.bzl", "generate_extension_sdk")
load(":pdoc.bzl", "pdoc_dir")

generate_extension_sdk(
    name = "gen_py_sdk",
    lang = "python",
    out_api = "moosync_edk/generated_api.py",
    out_dispatcher = "moosync_edk/generated_dispatcher.py",
    proto = "//protos:extension_service_proto",
)

py_library(
    name = "moosync_edk",
    srcs = glob(["moosync_edk/**/*.py"]) + [
        "extism.py",
    ],
    imports = ["."],
    visibility = ["//visibility:public"],
    deps = [
        "@com_google_protobuf//:protobuf_python",
        "//protos:extension_service_py_proto",
        "//protos:extensions_py_proto",
        "//protos:moosync_python_root",
        "//protos:player_py_proto",
        "//protos:preferences_py_proto",
        "//protos:songs_py_proto",
        "//protos:themes_py_proto",
        "//protos:ui_py_proto",
    ],
)

py_test(
    name = "parse_lrc_test",
    srcs = ["tests/test_parse_lrc.py"],
    main = "tests/test_parse_lrc.py",
    deps = [
        ":moosync_edk",
    ],
)

py_test(
    name = "websocket_test",
    srcs = ["tests/test_websocket.py"],
    main = "tests/test_websocket.py",
    deps = [
        ":moosync_edk",
    ],
)

py_test(
    name = "process_test",
    srcs = ["tests/test_process.py"],
    main = "tests/test_process.py",
    deps = [
        ":moosync_edk",
    ],
)

pdoc_dir(
    name = "doc",
    srcs = glob(["moosync_edk/**/*.py"]) + [
        "extism.py",
        "//protos:extensions_py_proto",
        "//protos:player_py_proto",
        "//protos:preferences_py_proto",
        "//protos:songs_py_proto",
        "//protos:themes_py_proto",
        "//protos:ui_py_proto",
    ],
    templates = glob(["pdoc_templates/*"]),
    visibility = ["//docs:__pkg__"],
)
