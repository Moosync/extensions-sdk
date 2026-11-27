"""
Bazel rule for packaging and optionally GPG-signing Moosync extension archives (.msxt).
"""

def _package_extension_impl(ctx):
    out_msxt = ctx.outputs.out
    args = ctx.actions.args()
    args.add("--out", out_msxt.path)

    inputs = list(ctx.files.srcs)
    key_files = ctx.files.signing_key
    if len(key_files) > 1:
        fail("signing_key must provide at most one key file, got: {}".format(len(key_files)))
    if len(key_files) == 1:
        args.add("--signing-key", key_files[0].path)
        inputs.append(key_files[0])

    for f in ctx.files.srcs:
        args.add(f.path)

    ctx.actions.run(
        executable = ctx.executable._sign_extension,
        inputs = inputs,
        outputs = [out_msxt],
        arguments = [args],
        use_default_shell_env = True,
        mnemonic = "PackageMoosyncExtension",
        progress_message = "Packaging %s" % out_msxt.short_path,
    )

    return [DefaultInfo(files = depset([out_msxt]))]

_package_extension_rule = rule(
    implementation = _package_extension_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = True, mandatory = True),
        "out": attr.output(mandatory = True),
        "signing_key": attr.label(allow_files = True),
        "_sign_extension": attr.label(
            default = Label("//tools:sign_extension"),
            executable = True,
            cfg = "exec",
        ),
    },
)

def msxt_filename(package_name, os = None, arch = None):
    os_val = os if os and os != "universal" else None
    arch_val = arch if arch and arch != "universal" else None
    if os_val and arch_val:
        return "{}-{}-{}.msxt".format(package_name, os_val, arch_val)
    if os_val:
        return "{}-{}-universal.msxt".format(package_name, os_val)
    if arch_val:
        return "{}-universal-{}.msxt".format(package_name, arch_val)
    return "{}-universal.msxt".format(package_name)

def package_extension(
        name,
        extension_target,
        package_name,
        signing_key = None,
        visibility = None,
        os = None,
        arch = None):
    if not package_name:
        fail("package_name is required for package_extension")

    key_label = Label("//:signing_key") if signing_key == None else signing_key

    _package_extension_rule(
        name = name + "_msxt",
        srcs = [extension_target],
        out = msxt_filename(package_name, os = os, arch = arch),
        signing_key = key_label,
        visibility = visibility,
    )
