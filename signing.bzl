"""
Module extension for configuring a repository-wide OpenPGP signing key for Moosync extensions.
"""

def _signing_config_repo_impl(ctx):
    if ctx.attr.key:
        ctx.symlink(ctx.attr.key, "signing_key.asc")
        ctx.file("BUILD.bazel", """
filegroup(
    name = "key",
    srcs = ["signing_key.asc"],
    visibility = ["//visibility:public"],
)
""")
    else:
        ctx.file("BUILD.bazel", """
filegroup(
    name = "key",
    srcs = [],
    visibility = ["//visibility:public"],
)
""")

_signing_config_repo = repository_rule(
    implementation = _signing_config_repo_impl,
    attrs = {
        "key": attr.label(allow_single_file = True),
    },
)

def _signing_impl(ctx):
    configured_key = None
    for mod in ctx.modules:
        for cfg in mod.tags.configure:
            if cfg.key:
                configured_key = cfg.key
    _signing_config_repo(
        name = "signing_config",
        key = configured_key,
    )

_configure_tag = tag_class(
    attrs = {
        "key": attr.label(allow_single_file = True, doc = "OpenPGP private key file for signing extensions."),
    },
)

signing = module_extension(
    implementation = _signing_impl,
    tag_classes = {
        "configure": _configure_tag,
    },
)
