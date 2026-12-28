---
title: Creating Your Own Extension Repository
description: Deploy a standalone Moosync extension registry, sign .msxt packages and manifests with OpenPGP, and automate releases with GitHub Actions.
---

An extension repository (also called a registry) is a Bazel workspace that builds one or more `.msxt` extension packages and publishes a single Protobuf index file named `manifest.pb` (`ExtensionRegistryManifest`) alongside them. [`moosync-exts`](https://github.com/Moosync/moosync-exts) is Moosync's official extension repository where first-party and community extensions are hosted by default. If you prefer not to publish through `moosync-exts` and want to deploy your own independent registry, read below to understand how to structure, sign, and release one.

## Initialize the Workspace and Layout

Start a new Git repository with a root `MODULE.bazel` that pulls `extensions_sdk` and `moosync`, plus a root `BUILD` file that groups your extension targets and generates the registry `manifest.pb`.

```text title="Repository layout"
my-moosync-registry/
├── MODULE.bazel
├── BUILD
├── dependencies.MODULE.bazel
├── <lang>.MODULE.bazel
├── my_extension/
│   ├── BUILD
│   └── ...
└── tools/
    ├── registry_manifest.bzl
    └── gen_manifest.py
```

Copy `tools/gen_manifest.py`, `tools/registry_manifest.bzl`, and `tools/dev_registry/` from [`moosync-exts/tools`](https://github.com/Moosync/moosync-exts/tree/main/tools), then create your root `MODULE.bazel` and `BUILD`:

```starlark title="MODULE.bazel"
# MODULE.bazel: declare your workspace and pull Moosync's SDK and core protos
module(
    name = "my_moosync_registry",
    version = "0.1.0",
)

bazel_dep(name = "extensions_sdk", version = "1.0.0")
git_override(
    module_name = "extensions_sdk",
    branch = "main",
    remote = "https://github.com/Moosync/extensions-sdk",
)

bazel_dep(name = "moosync")
git_override(
    module_name = "moosync",
    branch = "main",
    remote = "https://github.com/Moosync/Moosync",
)
```

```starlark title="BUILD"
# Root BUILD: collect all extension targets, build manifest.pb, and expose a local dev server
load("//tools/dev_registry:dev_registry.bzl", "dev_registry")
load("//tools:registry_manifest.bzl", "registry_manifest")

filegroup(
    name = "all",
    # Add each extension package in your repository here
    srcs = [
        "//my_extension",
    ],
)

registry_manifest(
    name = "manifest",
    srcs = [":all"],
    out = "manifest.pb",
)

dev_registry(
    name = "dev_registry",
    extensions = [
        "//my_extension",
    ],
)
```

While developing locally, run `bazel run //:dev_registry` to serve `manifest.pb` and your `.msxt` archives over localhost so you can test installs inside Moosync before creating a public release.

## How the Registry `manifest.pb` Works

When `gen_manifest.py` runs over your built `.msxt` files, it inspects each package's inner `manifest.pb` and assembles one `ExtensionRegistryManifest`:

- Multi-platform variants sharing the same `package_name` (such as `linux/x86_64` and `android/aarch64`) merge into a single catalog entry keyed by `(os, arch)`.
- Every build variant records its download `url` and the SHA-256 digest of the `.msxt` archive so Moosync can verify downloads before extraction.
- Bundled raster icons (`.png`, `.webp`, `.jpg`, `.jpeg`) are extracted next to the manifest as `<package_name>-icon.<ext>` so Moosync can display icons in the catalog before an extension is installed.
- Relative `url` and `icon` paths resolve automatically against the base directory hosting `manifest.pb`.

## Signing Extensions and Repositories

Signing proves that every `.msxt` package distributed by your registry was built by you and has not been modified in transit. During packaging, `extensions_sdk` creates deterministic `.msxt` zip archives (sorted entries with fixed `2020-01-01 00:00:00` timestamps) and signs the inner `manifest.pb` with a detached ASCII-armored OpenPGP signature (`manifest.pb.asc`).

### Generate an OpenPGP Keypair

Use GnuPG (`gpg`) to generate an Ed25519 signing key and export both the private and public armored keys:

```bash title="Terminal"
# 1. Generate a non-expiring Ed25519 signing key
gpg --quick-generate-key "My Moosync Registry <you@example.com>" ed25519 sign 0

# 2. Export the private key for local signing or GitHub Actions secrets
gpg --armor --export-secret-keys "you@example.com" > signing_key.asc

# 3. Export the public key to embed in your registry manifest
gpg --armor --export "you@example.com" > public_key.asc
```

:::danger
Never commit `signing_key.asc` to Git. Add private key files (`*signing_key*.asc`) to `.gitignore` and store the armored private key inside your CI provider's encrypted secrets.
:::

### Supply the Signing Key to Bazel

You can configure the private signing key in three ways depending on your workflow:

| Workflow | Best For | How to Configure |
| :--- | :--- | :--- |
| `MODULE.bazel` extension | Local builds | Configure `signing = use_extension("@extensions_sdk//:signing.bzl", "signing")` with `signing.configure(key = "//:signing_key.asc")`. |
| Environment variable | CI pipelines | Set `MOOSYNC_EXT_SIGNING_KEY` to either a key file path or the raw ASCII-armored private key block. |
| CLI flag or rule attr | Per-target overrides | Pass `--@extensions_sdk//:signing_key=//:my_key.asc` on the command line or `signing_key = ...` on the extension rule. |

If your private key is protected by a passphrase, export `MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE` and forward it into Bazel's action environment:

```bash title="Terminal"
# Forward the key passphrase when building signed .msxt packages
bazel build --action_env=MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE //my_extension:my_extension
```

To explicitly build an unsigned archive when a workspace key is configured, pass `--@extensions_sdk//:signing_key=@extensions_sdk//:no_signing_key`.

### Embed the Public Key and Understand TOFU Pinning

When `tools/gen_manifest.py` generates your registry's `manifest.pb`, it reads `--public-key`, `--signing-key`, or `MOOSYNC_EXT_SIGNING_KEY` and embeds the corresponding ASCII-armored public key inside `ExtensionRegistryManifest.public_key`.

Moosync verifies packages and registries using **Trust On First Use (TOFU)** key pinning:

1. When a user adds your registry URL for the first time, Moosync caches your registry's OpenPGP public key fingerprint.
2. On install, Moosync verifies every bundled file against `build.file_hashes` and verifies `manifest.pb.asc` against cached registry keys (`Verified` when matched, `Unsigned` for local sideloaded packages without a trusted signature).
3. On future manifest refreshes, Moosync checks that your registry's public key fingerprint has not changed. If the key changes unexpectedly, Moosync refuses downloads from that registry until the user removes and re-adds the registry URL in settings.

## Automate Releases with GitHub Actions

In production, you only want CI to rebuild and upload extensions whose `version` or manifest metadata changed since the previous GitHub Release. Store your armored private key in `secrets.MOOSYNC_EXT_SIGNING_KEY` (and optional passphrase in `secrets.MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE`), then add `.github/workflows/release.yml`:

```yaml title=".github/workflows/release.yml"
name: Build and Release Extensions

on:
  workflow_dispatch:
  push:
    branches:
      - main

jobs:
  publish-extensions:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Bazel
        uses: bazel-contrib/setup-bazel@0.16.0
        with:
          bazelisk-cache: true
          disk-cache: true
          repository-cache: true

      - name: Build changed extensions and update registry manifest
        id: build
        env:
          # Armored OpenPGP private key used to sign .msxt archives and export public_key
          MOOSYNC_EXT_SIGNING_KEY: ${{ secrets.MOOSYNC_EXT_SIGNING_KEY }}
          MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE: ${{ secrets.MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE }}
        run: |
          # Compare workspace targets against the latest published manifest.pb
          BASE_MANIFEST="https://github.com/${{ github.repository }}/releases/latest/download/manifest.pb"
          RELEASE_URL="https://github.com/${{ github.repository }}/releases/download/release-${{ github.sha }}"

          CHANGED_TARGETS=$(bazel run //tools:gen_manifest -- \
            --detect-changed \
            --workspace "$PWD" \
            --base-manifest "$BASE_MANIFEST")

          if [ -z "$CHANGED_TARGETS" ]; then
            echo "No extension versions changed; skipping release."
            echo "has_changes=false" >> "$GITHUB_OUTPUT"
            exit 0
          fi

          # Build and GPG-sign only the changed extension targets
          bazel build --action_env=MOOSYNC_EXT_SIGNING_KEY_PASSPHRASE $CHANGED_TARGETS

          # Merge new .msxt builds with unchanged entries from BASE_MANIFEST
          mkdir -p dist
          bazel run //tools:gen_manifest -- \
            --out "$PWD/dist/manifest.pb" \
            --base-manifest "$BASE_MANIFEST" \
            --release-url "$RELEASE_URL" \
            --changed-dir "$PWD/dist" \
            --skip-if-unchanged \
            "$PWD"/bazel-bin/*/*.msxt

          if [ -f dist/manifest.pb ]; then
            echo "has_changes=true" >> "$GITHUB_OUTPUT"
          else
            echo "has_changes=false" >> "$GITHUB_OUTPUT"
          fi

      - name: Publish GitHub Release
        if: steps.build.outputs.has_changes == 'true'
        uses: actions/github-script@v7
        with:
          github-token: ${{ secrets.GITHUB_TOKEN }}
          script: |
            const fs = require("fs").promises;
            const { owner, repo } = context.repo;
            const sha = context.sha;

            // Create a tagged release matching RELEASE_URL above
            const release = await github.rest.repos.createRelease({
              owner,
              repo,
              tag_name: `release-${sha}`,
              name: `Extensions release (${new Date().toISOString().slice(0, 10)})`,
              draft: false,
              target_commitish: sha,
            });

            // Upload manifest.pb, changed .msxt archives, and extracted raster icons
            const allowed = [".msxt", ".pb", ".png", ".webp", ".jpg", ".jpeg"];
            for (const file of await fs.readdir("./dist")) {
              if (allowed.some((ext) => file.toLowerCase().endsWith(ext))) {
                await github.rest.repos.uploadReleaseAsset({
                  owner,
                  repo,
                  release_id: release.data.id,
                  name: file,
                  data: await fs.readFile(`./dist/${file}`),
                });
              }
            }
```

:::caution
Always pass the stable `https://github.com/<owner>/<repo>/releases/download/<tag>` URL to `--release-url`. Never write temporary signed redirect hosts (`release-assets.githubusercontent.com` or `objects.githubusercontent.com`) into `manifest.pb`, because those tokens expire quickly.
:::

## Add Your Repository in Moosync

Once your first GitHub Release finishes publishing `manifest.pb`:

1. Open Moosync and go to **Settings -> Extensions**.
2. Paste `https://github.com/<owner>/<repo>/releases/latest/download/manifest.pb` into the custom registry URL field.
3. Refresh the catalog. Moosync downloads `manifest.pb`, pins your OpenPGP public key fingerprint, and lists every extension build compatible with the user's operating system and CPU architecture.
