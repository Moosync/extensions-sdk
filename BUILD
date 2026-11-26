exports_files([
    "index.html",
    "defs.bzl",
])

filegroup(
    name = "no_signing_key",
    srcs = [],
    visibility = ["//visibility:public"],
)

label_flag(
    name = "signing_key",
    build_setting_default = "@signing_config//:key",
    visibility = ["//visibility:public"],
)
