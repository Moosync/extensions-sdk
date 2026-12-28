---
title: Prerequisites
description: Install the build tools required to compile, test, and package Moosync extensions.
---

Moosync extensions are built and packaged hermetically using Bazel, which downloads pinned compilers and SDK toolchains automatically. Because Bazel manages Rust, Go, Python, Node.js, and WebAssembly optimizers inside its own cache, you only need to install Bazelisk on your machine before writing an extension in any supported language.

## Install Bazel (via Bazelisk)

Bazelisk is the official launcher for Bazel. When you run `bazel` inside an extension workspace, Bazelisk reads `.bazelversion`, downloads the exact Bazel release the project expects, and forwards your command to it.

Follow the official installation guide for your operating system:

- [Bazelisk installation guide (recommended)](https://bazel.build/install/bazelisk)
- [Bazel overview and platform requirements](https://bazel.build/install)

Verify that `bazel` is on your `PATH`:

```bash title="Terminal"
# Prints the pinned Bazel version for the current directory
bazel --version
```

## Optional: Install GnuPG for Package Signing

You do not need GnuPG (`gpg`) for local development, testing, or contributing pull requests to `moosync-exts`. Install `gpg` only if you plan to host and sign your own custom extension repository so users can verify packages published from your releases.

```bash title="Terminal"
# Optional: check that GnuPG is available before generating signing keys
gpg --version
```

:::note
Your very first `bazel build` downloads the hermetic language toolchain and WebAssembly target libraries for your chosen SDK. Subsequent builds reuse Bazel's local cache and finish in a few seconds.
:::
