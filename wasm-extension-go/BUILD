load("@gazelle//:def.bzl", "gazelle")

# gazelle:prefix github.com/Moosync/extensions-sdk/wasm-extension-go
gazelle(name = "gazelle")

genrule(
    name = "doc",
    srcs = [
        "//wasm-extension-go/pkg/api:api.go",
        "//wasm-extension-go/pkg/api:cache.go",
        "//wasm-extension-go/pkg/api:generated_api.go",
        "//wasm-extension-go/pkg/api:generated_exports.go",
        "//wasm-extension-go/pkg/api:platform.go",
        "//wasm-extension-go/pkg/api:process.go",
        "//wasm-extension-go/pkg/api:socket.go",
        "//wasm-extension-go/pkg/api:websocket.go",
    ],
    outs = ["index.html"],
    cmd = "$(location //tools/gen_godoc) -src_dir wasm-extension-go/pkg/api -out_dir $(@D) -import_path github.com/Moosync/extensions-sdk/wasm-extension-go/pkg/api",
    tools = ["//tools/gen_godoc"],
    visibility = ["//docs:__pkg__"],
)
