"""
Wasm extension rules for Go.
"""

load("@rules_go//go:def.bzl", "go_binary")
load("//:platform_transition.bzl", "build_extension_packages")
load("//tools:optimize_wasm.bzl", "optimize_wasm")

def go_extension(
        name,
        srcs = None,
        deps = [],
        data = [],
        bundle_files = [],
        visibility = None,
        display_name = None,
        package_name = None,
        version = None,
        icon = None,
        allowed_hosts = None,
        allowed_paths = None,
        binaries = None,
        webview_keys = None,
        scopes = None,
        opt = True,
        signing_key = None,
        platforms = None,
        os = None,
        arch = None,
        **kwargs):
    """
    Builds a Wasm extension from Go sources.
    """

    def _compile_wasm(variant_name, variant_srcs):
        go_binary(
            name = variant_name + "_wasm_bin",
            srcs = variant_srcs,
            deps = deps + [
                Label("//wasm-extension-go/pkg/api"),
                Label("@com_github_extism_go_pdk//:go_default_library"),
                Label("//protos:extensions_go_proto"),
                Label("//protos:preferences_go_proto"),
                Label("//protos:songs_go_proto"),
                Label("//protos:ui_go_proto"),
            ],
            data = data,
            goos = "wasip1",
            goarch = "wasm",
            out = variant_name + ".wasm",
            linkmode = "c-shared",
            cgo = True,
            pure = "on",
            visibility = ["//visibility:private"],
            **kwargs
        )

        native.genrule(
            name = variant_name + "_raw_wasm",
            srcs = [":" + variant_name + "_wasm_bin"],
            outs = [variant_name + ".raw.wasm"],
            cmd = "cp $< $@",
            visibility = ["//visibility:private"],
        )

        optimize_wasm(
            name = variant_name + "_wasm",
            src = ":" + variant_name + "_raw_wasm",
            out_name = variant_name + ".wasm",
            opt = opt,
            visibility = ["//visibility:private"],
        )
        return ":" + variant_name + "_wasm"

    build_extension_packages(
        name = name,
        compile_wasm_fn = _compile_wasm,
        srcs = srcs,
        platforms = platforms,
        data = data,
        bundle_files = bundle_files,
        display_name = display_name,
        package_name = package_name,
        version = version,
        icon = icon,
        allowed_hosts = allowed_hosts,
        allowed_paths = allowed_paths,
        binaries = binaries,
        webview_keys = webview_keys,
        scopes = scopes,
        signing_key = signing_key,
        visibility = visibility,
        os = os,
        arch = arch,
    )
