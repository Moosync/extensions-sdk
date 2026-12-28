# Moosync TypeScript / JavaScript SDK (`wasm-extension-js`)

This package provides the TypeScript and JavaScript SDK for Moosync extensions running in the QuickJS WebAssembly sandbox via Extism.

## Entrypoint Exports

Every extension must re-export `handle_extension_command` from `wasm-extension-js` and export an `entry()` function:

```ts
import { getApi, handle_extension_command } from "wasm-extension-js";
export { handle_extension_command };

export function entry(): number {
  const api = getApi();
  api.on("getProviderScopes", () => ({ scopes: [] }));
  return 0;
}
```

## Runtime Notes

- QuickJS runs single-threaded without OS threads or background event loops. Await all async work before returning from a handler.
- The SDK polyfills `globalThis.fetch` (via host `batchFetch`) and `globalThis.process.platform` / `globalThis.process.arch` (from host config).
- Node built-ins (`fs`, `net`, native addons) and `Intl` are not available.
- Declare external domains in `allowed_hosts`, local paths in `allowed_paths`, and executables in `binaries` inside your `BUILD` rule.
