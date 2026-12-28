"""Starlark rule for generating multi-page Go HTML documentation into a directory."""

def _godoc_dir_impl(ctx):
    out_dir = ctx.actions.declare_directory(ctx.label.name)
    args = [
        "-src_dir",
        ctx.attr.src_dir,
        "-out_dir",
        out_dir.path,
        "-import_path",
        ctx.attr.import_path,
    ]
    inputs = list(ctx.files.srcs)
    extra_lines = []
    for name, target in ctx.attr.extra_protos.items():
        import_path = ctx.attr.extra_import_paths[name]
        pb_files = [f for f in target.files.to_list() if f.basename.endswith(".pb.go")]
        if not pb_files and OutputGroupInfo in target and hasattr(target[OutputGroupInfo], "go_generated_srcs"):
            pb_files = [
                f
                for f in target[OutputGroupInfo].go_generated_srcs.to_list()
                if f.basename.endswith(".pb.go")
            ]
        if not pb_files:
            fail("Target {} produced no .pb.go files for godoc_dir".format(target.label))
        inputs.extend(pb_files)
        extra_lines.append((name, import_path, pb_files[0].path))

    for name, import_path, pb_path in extra_lines:
        args.extend(["-extra_pkg", "{}={}={}".format(name, import_path, pb_path)])

    ctx.actions.run(
        executable = ctx.executable._gen_godoc,
        arguments = args,
        inputs = inputs,
        outputs = [out_dir],
        mnemonic = "GoDocHtml",
    )

    return [DefaultInfo(files = depset([out_dir]))]

godoc_dir = rule(
    implementation = _godoc_dir_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = True, mandatory = True),
        "src_dir": attr.string(mandatory = True),
        "import_path": attr.string(mandatory = True),
        "extra_protos": attr.string_keyed_label_dict(default = {}),
        "extra_import_paths": attr.string_dict(default = {}),
        "_gen_godoc": attr.label(
            default = Label("//tools/gen_godoc"),
            executable = True,
            cfg = "exec",
        ),
    },
)
