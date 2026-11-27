"""
Wasm extension rules for Rust.
"""

load("@rules_rust//rust:defs.bzl", "rust_binary")
load("//:manifest_pb.bzl", "generate_manifest_pb")
load("//:package_extension.bzl", "package_extension")
load("//tools:optimize_wasm.bzl", "optimize_wasm")

def rust_extension(
        name,
        srcs,
        deps = [],
        data = [],
        bundle_files = [],
        edition = "2024",
        display_name = None,
        package_name = None,
        version = None,
        icon = None,
        allowed_hosts = None,
        allowed_paths = None,
        binaries = None,
        scopes = None,
        opt = True,
        signing_key = None,
        **kwargs):
    """
    Builds a Wasm extension from Rust sources.

        srcs: Source files.
        deps: Dependencies.
        data: Data dependencies.
        edition: Rust edition. Defaults to "2024".
        display_name: Display name of the extension.
        package_name: Package name of the extension.
        version: Version of the extension.
        icon: Icon of the extension. Can be file path or label.
        allowed_hosts: List of allowed hosts.
        allowed_paths: Dict of allowed paths.
        scopes: List of provider scopes.
        **kwargs: Additional arguments to pass to rust_binary.
    """

    manifest_pb_targets = generate_manifest_pb(
        name = name,
        display_name = display_name,
        package_name = package_name,
        version = version,
        icon = icon,
        allowed_hosts = allowed_hosts,
        allowed_paths = allowed_paths,
        binaries = binaries,
        scopes = scopes,
        data = data + bundle_files,
        visibility = kwargs.get("visibility"),
        wasm_target = ":" + name + "_wasm",
    )

    rust_binary(
        name = name + "_wasm_bin",
        srcs = srcs,
        deps = deps + [Label("//wasm-extension-rs:wasm_extension_rs")],
        data = data,
        platform = "@rules_rust//rust/platform:wasi",
        edition = edition,
        visibility = ["//visibility:private"],
        **kwargs
    )

    native.genrule(
        name = name + "_raw_wasm",
        srcs = [":" + name + "_wasm_bin"],
        outs = [name + ".raw.wasm"],
        cmd = "cp $< $@",
        visibility = ["//visibility:private"],
    )

    optimize_wasm(
        name = name + "_wasm",
        src = ":" + name + "_raw_wasm",
        out_name = name + ".wasm",
        opt = opt,
        visibility = ["//visibility:private"],
    )

    native.filegroup(
        name = name + "_unpacked",
        srcs = [":" + name + "_wasm"] + manifest_pb_targets + bundle_files,
        visibility = kwargs.get("visibility"),
    )

    package_extension(
        name = name,
        extension_target = ":" + name + "_unpacked",
        package_name = package_name,
        signing_key = signing_key,
        visibility = kwargs.get("visibility"),
    )

    native.filegroup(
        name = name,
        srcs = [
            ":" + name + "_unpacked",
            ":" + name + "_msxt",
        ],
        **kwargs
    )
