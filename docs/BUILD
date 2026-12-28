load("@aspect_rules_js//js:defs.bzl", "js_run_binary")
load("@aspect_rules_py//py:defs.bzl", "py_binary", "py_library", "py_test")
load("@docs_npm//:defs.bzl", "npm_link_all_packages")
load("@docs_npm//docs:astro/package_json.bzl", astro_bin = "bin")
load("@rules_shell//shell:sh_binary.bzl", "sh_binary")
load("//docs:defs.bzl", "docs_site")

package(default_visibility = ["//visibility:public"])

py_library(
    name = "link_code_types_lib",
    srcs = ["link_code_types.py"],
    imports = [".."],
)

py_binary(
    name = "link_code_types",
    srcs = ["link_code_types.py"],
    main = "link_code_types.py",
)

py_test(
    name = "link_code_types_test",
    srcs = ["link_code_types_test.py"],
    main = "link_code_types_test.py",
    deps = [":link_code_types_lib"],
)

exports_files([
    "astro.config.mjs",
    "package.json",
    "pnpm-lock.yaml",
    "tsconfig.json",
])

npm_link_all_packages(name = "node_modules")

genrule(
    name = "stage_examples",
    srcs = [
        "//wasm-extension-go/examples:BUILD",
        "//wasm-extension-go/examples:main.go",
        "//wasm-extension-js/examples:BUILD",
        "//wasm-extension-js/examples:src/index.ts",
        "//wasm-extension-py/examples:BUILD",
        "//wasm-extension-py/examples:main.py",
        "//wasm-extension-rs/examples:BUILD",
        "//wasm-extension-rs/examples:src/lib.rs",
    ],
    outs = [
        "src/examples/go/BUILD",
        "src/examples/go/main.go",
        "src/examples/js/BUILD",
        "src/examples/js/index.ts",
        "src/examples/py/BUILD",
        "src/examples/py/main.py",
        "src/examples/rs/BUILD",
        "src/examples/rs/lib.rs",
    ],
    cmd = """
        mkdir -p $(@D)/src/examples/go $(@D)/src/examples/js $(@D)/src/examples/py $(@D)/src/examples/rs
        cp $(location //wasm-extension-go/examples:BUILD) $(location src/examples/go/BUILD)
        cp $(location //wasm-extension-go/examples:main.go) $(location src/examples/go/main.go)
        cp $(location //wasm-extension-js/examples:BUILD) $(location src/examples/js/BUILD)
        cp $(location //wasm-extension-js/examples:src/index.ts) $(location src/examples/js/index.ts)
        cp $(location //wasm-extension-py/examples:BUILD) $(location src/examples/py/BUILD)
        cp $(location //wasm-extension-py/examples:main.py) $(location src/examples/py/main.py)
        cp $(location //wasm-extension-rs/examples:BUILD) $(location src/examples/rs/BUILD)
        cp $(location //wasm-extension-rs/examples:src/lib.rs) $(location src/examples/rs/lib.rs)
    """,
)

astro_bin.astro_binary(
    name = "astro_tool",
    visibility = ["//visibility:private"],
)

js_run_binary(
    name = "astro_build",
    srcs = glob([
        "src/**/*",
    ]) + glob(
        ["public/**/*"],
        allow_empty = True,
    ) + [
        "astro.config.mjs",
        "package.json",
        "tsconfig.json",
        ":node_modules",
        ":stage_examples",
    ],
    args = [
        "build",
        "--outDir",
        "dist",
    ],
    chdir = package_name(),
    env = {
        "ASTRO_CACHE_DIR": "/tmp/moosync-astro-cache",
        "ASTRO_TELEMETRY_DISABLED": "1",
    },
    out_dirs = ["dist"],
    tool = ":astro_tool",
    use_default_shell_env = True,
)

docs_site(
    name = "site",
    astro_dist = ":astro_build",
    go_doc = "//wasm-extension-go:doc",
    js_doc = "//wasm-extension-js:doc",
    py_doc = "//wasm-extension-py:doc",
    rust_doc = "//wasm-extension-rs:doc",
)

alias(
    name = "serve",
    actual = "//tools:serve",
)

genrule(
    name = "gen_pnpm_runner",
    outs = ["run_pnpm.sh"],
    cmd = """cat << 'EOF' > $@
#!/usr/bin/env bash
set -euo pipefail

PNPM_PATH="$$1"
shift

export BAZEL_BINDIR="."
cd "$${BUILD_WORKSPACE_DIRECTORY}/docs"
exec "$${RUNFILES_DIR:-$$0.runfiles}/$$PNPM_PATH" "$$@"
EOF
""",
    visibility = ["//visibility:private"],
)

sh_binary(
    name = "pnpm",
    srcs = [":run_pnpm.sh"],
    args = ["$(rlocationpath @pnpm)"],
    data = ["@pnpm"],
)
