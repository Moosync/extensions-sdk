"""
Wasm extension rules for Rust.
"""

load("@rules_rust//rust:defs.bzl", "rust_binary")
load("//:platform_transition.bzl", "build_extension_packages")
load("//tools:optimize_wasm.bzl", "optimize_wasm")

_SERDE_FLAG = "//wasm-extension-rs:serde_dep"
_SERDE_JSON_FLAG = "//wasm-extension-rs:serde_json_dep"

def _find_crate_dep(deps, crate_name):
    if type(deps) != "list":
        return None
    prefix = crate_name + "-"
    for dep in deps:
        if type(dep) == "string":
            if dep.endswith(":" + crate_name) or dep.endswith("/" + crate_name):
                return dep
            pkg = dep.split("//")[-1].split(":")[0]
            if pkg.startswith(prefix):
                return dep
        elif dep.name == crate_name or dep.name.startswith(prefix) or dep.package.startswith(prefix):
            return dep
    return None

def _serde_transition_impl(settings, attr):
    return {
        _SERDE_FLAG: str(attr.serde_dep) if attr.serde_dep else settings[_SERDE_FLAG],
        _SERDE_JSON_FLAG: str(attr.serde_json_dep) if attr.serde_json_dep else settings[_SERDE_JSON_FLAG],
    }

_serde_transition = transition(
    implementation = _serde_transition_impl,
    inputs = [_SERDE_FLAG, _SERDE_JSON_FLAG],
    outputs = [_SERDE_FLAG, _SERDE_JSON_FLAG],
)

def _raw_wasm_impl(ctx):
    out = ctx.outputs.out
    ctx.actions.symlink(output = out, target_file = ctx.file.src)
    return [DefaultInfo(files = depset([out]))]

_raw_wasm = rule(
    implementation = _raw_wasm_impl,
    attrs = {
        "src": attr.label(mandatory = True, allow_single_file = True, cfg = _serde_transition),
        "out": attr.output(mandatory = True),
        "serde_dep": attr.label(),
        "serde_json_dep": attr.label(),
    },
)

def rust_extension(
        name,
        srcs = None,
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
        webview_keys = None,
        scopes = None,
        opt = True,
        signing_key = None,
        platforms = None,
        os = None,
        arch = None,
        serde_dep = None,
        serde_json_dep = None,
        **kwargs):
    """
    Builds a Wasm extension from Rust sources.
    """
    resolved_serde = serde_dep if serde_dep != None else _find_crate_dep(deps, "serde")
    resolved_serde_json = serde_json_dep if serde_json_dep != None else _find_crate_dep(deps, "serde_json")

    def _compile_wasm(variant_name, variant_srcs):
        rust_binary(
            name = variant_name + "_wasm_bin",
            srcs = variant_srcs,
            deps = deps + [Label("//wasm-extension-rs:wasm_extension_rs")],
            data = data,
            platform = "@rules_rust//rust/platform:wasi",
            edition = edition,
            visibility = ["//visibility:private"],
            **kwargs
        )

        _raw_wasm(
            name = variant_name + "_raw_wasm",
            src = ":" + variant_name + "_wasm_bin",
            out = variant_name + ".raw.wasm",
            serde_dep = resolved_serde,
            serde_json_dep = resolved_serde_json,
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
        visibility = kwargs.get("visibility"),
        os = os,
        arch = arch,
    )
