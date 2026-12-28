"""Starlark rule for generating multi-page pdoc HTML documentation into a directory."""

def _pdoc_dir_impl(ctx):
    out_dir = ctx.actions.declare_directory(ctx.label.name)
    script = """#!/usr/bin/env bash
set -euo pipefail

BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "$BUILD_DIR"' EXIT

mkdir -p "$BUILD_DIR/proto_root/core/types/protos"
cp -rL wasm-extension-py/moosync_edk "$BUILD_DIR/"
cp -f wasm-extension-py/extism.py "$BUILD_DIR/extism.py"

for f in $(find -L . -name "*_pb2.py"); do
    cp -f --no-preserve=mode "$f" "$BUILD_DIR/proto_root/core/types/protos/" 2>/dev/null || true
done
chmod -R u+w "$BUILD_DIR"

export PYTHONPATH="$BUILD_DIR:$BUILD_DIR/proto_root:${{PYTHONPATH:-}}"
"{pdoc}" --output-dir "{out_dir}" moosync_edk

if [ ! -f "{out_dir}/index.html" ] && [ -f "{out_dir}/moosync_edk.html" ]; then
    cp "{out_dir}/moosync_edk.html" "{out_dir}/index.html"
fi
""".format(
        pdoc = ctx.executable._pdoc.path,
        out_dir = out_dir.path,
    )

    ctx.actions.run_shell(
        inputs = ctx.files.srcs,
        tools = [ctx.executable._pdoc],
        outputs = [out_dir],
        command = script,
        mnemonic = "PdocHtml",
    )

    return [DefaultInfo(files = depset([out_dir]))]

pdoc_dir = rule(
    implementation = _pdoc_dir_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = True, mandatory = True),
        "_pdoc": attr.label(
            default = Label("//tools:pdoc"),
            executable = True,
            cfg = "exec",
        ),
    },
)
