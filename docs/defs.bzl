"""Rules for building the aggregated Astro Starlight + API documentation site."""

def _wasi_platform_transition_impl(settings, attr):
    return {"//command_line_option:platforms": "@rules_rust//rust/platform:wasi"}

_wasi_platform_transition = transition(
    implementation = _wasi_platform_transition_impl,
    inputs = [],
    outputs = ["//command_line_option:platforms"],
)

def _docs_site_impl(ctx):
    out_dir = ctx.actions.declare_directory(ctx.label.name)

    astro_dist = ctx.file.astro_dist
    rust_doc = ctx.files.rust_doc[0]
    go_doc = ctx.file.go_doc
    js_doc = ctx.file.js_doc
    py_doc = ctx.file.py_doc

    link_code_types = ctx.executable._link_code_types

    script = """#!/usr/bin/env bash
set -euo pipefail

mkdir -p "{out_dir}"
cp -rL "{astro_dist}/." "{out_dir}/"

mkdir -p "{out_dir}/rust" "{out_dir}/go" "{out_dir}/js" "{out_dir}/py"
cp -rL "{rust_doc}/." "{out_dir}/rust/"
cp -rL "{go_doc}" "{out_dir}/go/index.html"
cp -rL "{js_doc}/." "{out_dir}/js/"
cp -rL "{py_doc}/." "{out_dir}/py/"
chmod -R u+w "{out_dir}"
"{link_code_types}" --site-dir "{out_dir}"
""".format(
        out_dir = out_dir.path,
        astro_dist = astro_dist.path,
        rust_doc = rust_doc.path,
        go_doc = go_doc.path,
        js_doc = js_doc.path,
        py_doc = py_doc.path,
        link_code_types = link_code_types.path,
    )

    ctx.actions.run_shell(
        inputs = [astro_dist, rust_doc, go_doc, js_doc, py_doc],
        tools = [link_code_types],
        outputs = [out_dir],
        command = script,
        mnemonic = "DocsSite",
    )

    return [DefaultInfo(files = depset([out_dir]))]

docs_site = rule(
    implementation = _docs_site_impl,
    attrs = {
        "astro_dist": attr.label(allow_single_file = True, mandatory = True),
        "rust_doc": attr.label(
            allow_files = True,
            mandatory = True,
            cfg = _wasi_platform_transition,
        ),
        "go_doc": attr.label(allow_single_file = True, mandatory = True),
        "js_doc": attr.label(allow_single_file = True, mandatory = True),
        "py_doc": attr.label(allow_single_file = True, mandatory = True),
        "_link_code_types": attr.label(
            default = Label("//docs:link_code_types"),
            executable = True,
            cfg = "exec",
        ),
        "_allowlist_function_transition": attr.label(
            default = "@bazel_tools//tools/allowlists/function_transition_allowlist",
        ),
    },
)
