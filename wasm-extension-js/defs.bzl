"""
Wasm extension rules for TypeScript/JavaScript.
"""

load("@aspect_rules_rollup//rollup:defs.bzl", "rollup")
load("@aspect_rules_ts//ts:defs.bzl", "ts_project")
load("@rules_shell//shell:sh_binary.bzl", "sh_binary")
load("//:platform_transition.bzl", "build_extension_packages")
load("//tools:optimize_wasm.bzl", "optimize_wasm")

def js_wasm_extension(
        name,
        srcs = None,
        deps = [],
        data = [],
        node_modules = None,
        pnpm_target = Label("@pnpm"),
        tsconfig = Label("//wasm-extension-js:tsconfig.json"),
        rollup_config = Label("//wasm-extension-js:rollup.config.mjs"),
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
        arch = None):
    """
    Builds a Wasm extension from TypeScript sources.
    """

    if node_modules == None:
        node_modules = Label("//wasm-extension-js:node_modules")

    pnpm_runner_script = name + "_run_pnpm.sh"
    pkg_dir = native.package_name()

    native.genrule(
        name = name + "_gen_pnpm_runner",
        outs = [pnpm_runner_script],
        cmd = """cat << 'EOF' > $@
#!/usr/bin/env bash
set -euo pipefail

PNPM_PATH="$$1"
shift

export BAZEL_BINDIR="."
cd "$${BUILD_WORKSPACE_DIRECTORY}/""" + pkg_dir + """"
exec "$${RUNFILES_DIR:-$$0.runfiles}/$$PNPM_PATH" "$$@"
EOF
""",
        visibility = ["//visibility:private"],
    )

    sh_binary(
        name = name + "_pnpm",
        srcs = [":" + pnpm_runner_script],
        args = ["$(rlocationpath {})".format(pnpm_target)],
        data = [pnpm_target],
        visibility = visibility,
    )

    if not native.existing_rule("pnpm"):
        native.alias(
            name = "pnpm",
            actual = ":" + name + "_pnpm",
            visibility = visibility,
        )

    def _compile_wasm(variant_name, variant_srcs):
        ts_lib_name = variant_name + "_ts"
        bundle_name = variant_name + "_bundle"
        out_dir = variant_name + "_lib"

        tsconfig_local = variant_name + "_tsconfig.json"
        native.genrule(
            name = variant_name + "_copy_tsconfig",
            srcs = [tsconfig],
            outs = [tsconfig_local],
            cmd = 'sed \'s#"outDir": "./lib"#"outDir": "./{out_dir}"#g\' $< > $@'.format(out_dir = out_dir),
            visibility = ["//visibility:private"],
        )

        rollup_config_local = variant_name + "_rollup.config.mjs"
        native.genrule(
            name = variant_name + "_copy_rollup_config",
            srcs = [rollup_config],
            outs = [rollup_config_local],
            cmd = "cp $< $@",
            visibility = ["//visibility:private"],
        )

        ts_project(
            name = ts_lib_name,
            srcs = variant_srcs,
            declaration = True,
            declaration_map = True,
            out_dir = out_dir,
            tsconfig = ":" + tsconfig_local,
            deps = deps + [
                node_modules,
                Label("//wasm-extension-js:node_modules/@extism/js-pdk"),
                Label("//wasm-extension-js:wasm_extension_js_lib"),
            ],
            visibility = ["//visibility:private"],
        )

        rollup(
            name = bundle_name,
            entry_point = out_dir + "/src/index.js",
            format = "cjs",
            node_modules = Label("//wasm-extension-js:node_modules"),
            sourcemap = "false",
            config_file = ":" + rollup_config_local,
            deps = [
                ":" + ts_lib_name,
                node_modules,
                Label("//wasm-extension-js:node_modules/@rollup/plugin-alias"),
                Label("//wasm-extension-js:node_modules/@rollup/plugin-commonjs"),
                Label("//wasm-extension-js:node_modules/@rollup/plugin-json"),
                Label("//wasm-extension-js:node_modules/@rollup/plugin-node-resolve"),
                Label("//wasm-extension-js:wasm_extension_js_lib"),
                Label("//wasm-extension-js:node_modules/@extism/js-pdk"),
            ] + deps,
            visibility = ["//visibility:private"],
        )

        extism_js_opt_flag = select({
            Label("//tools:compilation_mode_opt"): "" if opt else " --skip-opt",
            "//conditions:default": " --skip-opt",
        })

        native.genrule(
            name = variant_name + "_raw_wasm",
            srcs = [
                bundle_name + ".js",
                Label("//wasm-extension-js:src/plugin.d.ts"),
                Label("@binaryen_tool//:bin_files"),
            ],
            outs = [variant_name + ".raw.wasm"],
            cmd = """
            BINS="$(locations {})"
            FIRST_BIN=$${{BINS%% *}}
            BIN_DIR=$$(dirname $$FIRST_BIN)
            export PATH=$$PATH:$$BIN_DIR
            $(location {})""".format(
                Label("@binaryen_tool//:bin_files"),
                Label("//wasm-extension-js:extism_js_cli"),
            ) + extism_js_opt_flag + """ $(location {bundle}.js) -i $(location {}) -o $@
        """.format(
                Label("//wasm-extension-js:src/plugin.d.ts"),
                bundle = bundle_name,
            ),
            tools = [Label("//wasm-extension-js:extism_js_cli")],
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
