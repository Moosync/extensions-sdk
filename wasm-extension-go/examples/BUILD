# ANCHOR: build_rule
load("@extensions_sdk//:defs.bzl", "PROVIDER_SCOPES", "go_extension")

package(default_visibility = ["//visibility:public"])

go_extension(
    name = "go_sample",
    srcs = ["main.go"],
    # Reverse-domain identifier (at least 3 lowercase segments)
    package_name = "app.moosync.sample_go",
    display_name = "Sample Extension (Go)",
    version = "0.1.0",
    # Declare which Moosync events this extension handles
    scopes = {
        PROVIDER_SCOPES.SEARCH: "Search tracks from the example provider API",
        PROVIDER_SCOPES.SCROBBLE: "Inspect the active track when scrobbling fires",
    },
    # Whitelist external domains for HTTP requests
    allowed_hosts = {
        "api.example.com": "Query track search and playlist endpoints",
    },
)
# ANCHOR_END: build_rule

exports_files(["BUILD"])
