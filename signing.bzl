"""
Module extension for configuring a repository-wide OpenPGP signing key for Moosync extensions.
"""

def _signing_config_repo_impl(ctx):
    has_key = False
    if ctx.attr.key:
        ctx.symlink(ctx.attr.key, "signing_key.asc")
        has_key = True
    else:
        env_key = ctx.os.environ.get("MOOSYNC_EXT_SIGNING_KEY", "").strip()
        if env_key:
            if "-----BEGIN PGP" in env_key:
                ctx.file("signing_key.asc", env_key + "\n")
            else:
                ctx.symlink(env_key, "signing_key.asc")
            has_key = True

    if has_key:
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
    environ = ["MOOSYNC_EXT_SIGNING_KEY"],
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
