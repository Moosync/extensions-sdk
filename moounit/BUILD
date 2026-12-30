load("@aspect_rules_py//py:defs.bzl", "py_binary", "py_library")
load("@pypi_moounit//:requirements.bzl", "requirement")
load("@rules_python//python:pip.bzl", "compile_pip_requirements")
load("//tools:defs.bzl", "pytest_test")
load("//wasm-extension-py:defs.bzl", "expose_pyi")

compile_pip_requirements(
    name = "requirements",
    src = "requirements.txt",
    generate_hashes = False,
    requirements_txt = "requirements_lock.txt",
)

py_library(
    name = "moounit",
    srcs = [
        "__init__.py",
        "core.py",
        "defaults.py",
        "expectations.py",
        "generated.py",
        "matcher.py",
        "models.py",
        "passthrough.py",
        "pytest_plugin.py",
        "recorder.py",
        "sanitize.py",
        "webview.py",
    ],
    imports = ["moounit"],
    visibility = ["//visibility:public"],
    deps = [
        requirement("extism"),
        requirement("pytest"),
        requirement("websocket-client"),
        "//protos:extensions_py_proto",
        "//protos:moosync_python_root",
        "//protos:player_py_proto",
        "//protos:songs_py_proto",
        "//protos:ui_py_proto",
        "@com_google_protobuf//:protobuf_python",
    ],
)

py_binary(
    name = "moounit_runner",
    srcs = ["test_moounit.py"],
    main = "test_moounit.py",
    visibility = ["//visibility:public"],
    deps = [
        ":moounit",
        requirement("pytest"),
        requirement("websocket-client"),
    ],
)

expose_pyi(
    name = "moounit_pyi",
    visibility = ["//visibility:public"],
    deps = [
        "//protos:extensions_py_proto",
        "//protos:player_py_proto",
        "//protos:songs_py_proto",
        "//protos:themes_py_proto",
        "//protos:ui_py_proto",
    ],
)

pytest_test(
    name = "moounit_unit_test",
    srcs = ["test_moounit.py"],
    deps = [
        ":moounit",
    ],
)
