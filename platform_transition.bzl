"""
Shared Bazel platform transition and multi-platform packaging helpers for Moosync extensions.
"""

load("//:manifest_pb.bzl", "generate_manifest_pb")
load("//:package_extension.bzl", "package_extension")

_VALID_OS = ["linux", "windows", "macos", "android", "ios", "freebsd", "universal"]
_VALID_ARCH = ["x86_64", "aarch64", "x86", "arm", "universal"]

_MOOSYNC_PLATFORM_MAP = {
    ("linux", "x86_64"): "@moosync//:linux_x86_64",
    ("macos", "x86_64"): "@moosync//:macos_x86_64",
    ("windows", "x86_64"): "@moosync//:windows_x86_64_gnu",
    ("android", "x86_64"): "@moosync//:android_x86_64",
    ("android", "aarch64"): "@moosync//:android_arm64",
}

def _platform_transition_impl(settings, attr):
    if not attr.target_platform:
        return {"//command_line_option:platforms": settings["//command_line_option:platforms"]}
    return {"//command_line_option:platforms": [attr.target_platform]}

_platform_transition = transition(
    implementation = _platform_transition_impl,
    inputs = ["//command_line_option:platforms"],
    outputs = ["//command_line_option:platforms"],
)

def _platform_bundle_files_impl(ctx):
    return [DefaultInfo(files = depset(ctx.files.srcs))]

platform_bundle_files = rule(
    implementation = _platform_bundle_files_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = True, cfg = _platform_transition),
        "target_platform": attr.string(default = ""),
    },
)

def parse_platform_key(key):
    """Parses a platform key like 'linux/x86_64' or 'universal' into (os, arch)."""
    parts = key.split("/")
    if len(parts) == 1:
        os_val = parts[0]
        arch_val = "universal"
    elif len(parts) == 2:
        os_val, arch_val = parts[0], parts[1]
    else:
        fail("Invalid platform key '{}': expected 'os/arch' or 'os'".format(key))

    if os_val not in _VALID_OS:
        fail("Invalid OS '{}' in platform key '{}'. Allowed: {}".format(os_val, key, _VALID_OS))
    if arch_val not in _VALID_ARCH:
        fail("Invalid arch '{}' in platform key '{}'. Allowed: {}".format(arch_val, key, _VALID_ARCH))
    return os_val, arch_val

def validate_platform_mutual_exclusion(platforms, top_level_attrs):
    """Ensures attributes are set either at top-level or inside platforms, never both."""
    for attr_name, top_val in top_level_attrs.items():
        if not top_val:
            continue
        for plat_key, plat_cfg in platforms.items():
            if attr_name in plat_cfg and plat_cfg[attr_name]:
                fail("'{}' cannot be set both at top-level and inside platforms['{}']".format(
                    attr_name,
                    plat_key,
                ))

def _resolve_platform_target(plat_os, plat_arch, plat_cfg):
    if "platform" in plat_cfg and plat_cfg["platform"]:
        return plat_cfg["platform"]
    return _MOOSYNC_PLATFORM_MAP.get((plat_os, plat_arch), "")

def _package_single_variant(
        variant_name,
        wasm_target,
        package_name,
        display_name,
        version,
        icon,
        allowed_hosts,
        allowed_paths,
        binaries,
        scopes,
        data,
        bundle_files,
        signing_key,
        visibility,
        os_val = None,
        arch_val = None,
        webview_keys = None):
    manifest_pb_targets = generate_manifest_pb(
        name = variant_name,
        display_name = display_name,
        package_name = package_name,
        version = version,
        icon = icon,
        allowed_hosts = allowed_hosts,
        allowed_paths = allowed_paths,
        binaries = binaries,
        scopes = scopes,
        data = data + bundle_files,
        visibility = visibility,
        wasm_target = wasm_target,
        os = os_val,
        arch = arch_val,
        webview_keys = webview_keys,
    )

    unpacked_name = variant_name + "_unpacked"
    native.filegroup(
        name = unpacked_name,
        srcs = [wasm_target] + manifest_pb_targets + bundle_files,
        visibility = visibility,
    )

    package_extension(
        name = variant_name,
        extension_target = ":" + unpacked_name,
        package_name = package_name,
        signing_key = signing_key,
        visibility = visibility,
        os = os_val,
        arch = arch_val,
    )
    return ":" + unpacked_name, ":" + variant_name + "_msxt"

def build_extension_packages(
        name,
        compile_wasm_fn,
        srcs = None,
        platforms = None,
        data = [],
        bundle_files = [],
        display_name = None,
        package_name = None,
        version = None,
        icon = None,
        allowed_hosts = None,
        allowed_paths = None,
        binaries = None,
        scopes = None,
        signing_key = None,
        visibility = None,
        os = None,
        arch = None,
        webview_keys = None):
    """Builds universal or multi-platform .msxt packages for an extension."""
    if not platforms:
        wasm_target = compile_wasm_fn(name, srcs)
        unpacked, msxt = _package_single_variant(
            variant_name = name,
            wasm_target = wasm_target,
            package_name = package_name,
            display_name = display_name,
            version = version,
            icon = icon,
            allowed_hosts = allowed_hosts,
            allowed_paths = allowed_paths,
            binaries = binaries,
            scopes = scopes,
            data = data,
            bundle_files = bundle_files,
            signing_key = signing_key,
            visibility = visibility,
            os_val = os,
            arch_val = arch,
            webview_keys = webview_keys,
        )
        native.filegroup(
            name = name,
            srcs = [unpacked, msxt],
            visibility = visibility,
        )
        return

    validate_platform_mutual_exclusion(platforms, {
        "srcs": srcs,
        "bundle_files": bundle_files,
        "binaries": binaries,
        "allowed_paths": allowed_paths,
        "allowed_hosts": allowed_hosts,
        "webview_keys": webview_keys,
    })

    shared_wasm = compile_wasm_fn(name, srcs) if srcs else None
    all_outputs = []

    for plat_key, plat_cfg in platforms.items():
        plat_os, plat_arch = parse_platform_key(plat_key)
        plat_slug = plat_key.replace("/", "_")
        variant_name = name + "_" + plat_slug

        plat_srcs = plat_cfg.get("srcs")
        if not shared_wasm and not plat_srcs:
            fail("'srcs' must be specified either at top-level or in platforms['{}']".format(plat_key))
        wasm_target = shared_wasm if shared_wasm else compile_wasm_fn(variant_name, plat_srcs)

        raw_bundle = plat_cfg.get("bundle_files", bundle_files)
        target_platform = _resolve_platform_target(plat_os, plat_arch, plat_cfg)
        if raw_bundle and target_platform:
            bundle_target = variant_name + "_bundle"
            platform_bundle_files(
                name = bundle_target,
                srcs = raw_bundle,
                target_platform = target_platform,
                visibility = ["//visibility:private"],
            )
            effective_bundle = [":" + bundle_target]
        else:
            effective_bundle = raw_bundle

        _, msxt = _package_single_variant(
            variant_name = variant_name,
            wasm_target = wasm_target,
            package_name = package_name,
            display_name = display_name,
            version = version,
            icon = icon,
            allowed_hosts = plat_cfg.get("allowed_hosts", allowed_hosts),
            allowed_paths = plat_cfg.get("allowed_paths", allowed_paths),
            binaries = plat_cfg.get("binaries", binaries),
            scopes = scopes,
            data = data,
            bundle_files = effective_bundle,
            signing_key = signing_key,
            visibility = visibility,
            os_val = plat_os,
            arch_val = plat_arch,
            webview_keys = plat_cfg.get("webview_keys", webview_keys),
        )
        all_outputs.append(msxt)

    native.filegroup(
        name = name,
        srcs = all_outputs,
        visibility = visibility,
    )
