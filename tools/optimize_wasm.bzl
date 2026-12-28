"""
Bazel rule for optimizing and stripping WebAssembly modules using binaryen's wasm-opt.
Runs wasm-opt only when opt = True and -c opt (--compilation_mode=opt) is active.
"""

def _optimize_wasm_impl(ctx):
    out = ctx.actions.declare_file(ctx.attr.out_name)

    should_opt = ctx.attr.opt and ctx.var.get("COMPILATION_MODE") == "opt"
    if not should_opt:
        ctx.actions.symlink(output = out, target_file = ctx.file.src)
        return [DefaultInfo(files = depset([out]))]

    wasm_opt = None
    for f in ctx.files._binaryen:
        if f.basename == "wasm-opt":
            wasm_opt = f
            break

    if not wasm_opt:
        fail("Could not find wasm-opt in @binaryen_tool//:bin_files")

    ctx.actions.run(
        executable = wasm_opt,
        inputs = [ctx.file.src] + ctx.files._binaryen,
        outputs = [out],
        arguments = [
            "-Oz",
            "--strip-debug",
            "--strip-dwarf",
            "--strip-producers",
            "--all-features",
            ctx.file.src.path,
            "-o",
            out.path,
        ],
        mnemonic = "WasmOpt",
        progress_message = "Optimizing and stripping %s" % ctx.file.src.short_path,
    )

    return [DefaultInfo(files = depset([out]))]

optimize_wasm = rule(
    implementation = _optimize_wasm_impl,
    attrs = {
        "src": attr.label(allow_single_file = [".wasm"], mandatory = True),
        "out_name": attr.string(mandatory = True),
        "opt": attr.bool(default = True),
        "_binaryen": attr.label(
            default = Label("@binaryen_tool//:bin_files"),
        ),
    },
)
