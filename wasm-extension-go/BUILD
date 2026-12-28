load("@gazelle//:def.bzl", "gazelle")
load(":godoc.bzl", "godoc_dir")

# gazelle:prefix github.com/Moosync/extensions-sdk/wasm-extension-go
gazelle(name = "gazelle")

godoc_dir(
    name = "doc",
    srcs = [
        "//wasm-extension-go/pkg/api:api.go",
        "//wasm-extension-go/pkg/api:cache.go",
        "//wasm-extension-go/pkg/api:generated_api.go",
        "//wasm-extension-go/pkg/api:generated_exports.go",
        "//wasm-extension-go/pkg/api:http.go",
        "//wasm-extension-go/pkg/api:lrc.go",
        "//wasm-extension-go/pkg/api:platform.go",
        "//wasm-extension-go/pkg/api:preferences.go",
        "//wasm-extension-go/pkg/api:process.go",
        "//wasm-extension-go/pkg/api:socket.go",
        "//wasm-extension-go/pkg/api:websocket.go",
    ],
    extra_import_paths = {
        "extensions": "github.com/moosync/moosync/types/extensions",
        "preferences": "github.com/moosync/moosync/types/preferences",
        "songs": "github.com/moosync/moosync/types/songs",
        "themes": "github.com/moosync/moosync/types/themes",
        "ui": "github.com/moosync/moosync/types/ui",
    },
    extra_protos = {
        "extensions": "//protos:extensions_go_proto",
        "preferences": "//protos:preferences_go_proto",
        "songs": "//protos:songs_go_proto",
        "themes": "//protos:themes_go_proto",
        "ui": "//protos:ui_go_proto",
    },
    import_path = "github.com/Moosync/extensions-sdk/wasm-extension-go/pkg/api",
    src_dir = "wasm-extension-go/pkg/api",
    visibility = ["//docs:__pkg__"],
)
