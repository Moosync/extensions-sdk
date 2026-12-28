import { defineConfig, passthroughImageService } from "astro/config";
import starlight from "@astrojs/starlight";

const base = process.env.ASTRO_BASE || "/";
const cacheDir = process.env.ASTRO_CACHE_DIR || "./.astro-cache";

function rehypeHighlightProviderScopes() {
  function walk(node) {
    if (
      node &&
      node.type === "element" &&
      node.tagName === "code" &&
      Array.isArray(node.children) &&
      node.children.length === 1 &&
      node.children[0].type === "text" &&
      /^PROVIDER_SCOPES\.[A-Z_]+$/.test(node.children[0].value.trim())
    ) {
      node.properties = node.properties || {};
      const existing = node.properties.className || [];
      node.properties.className = Array.isArray(existing)
        ? [...existing, "provider-scope-inline"]
        : [existing, "provider-scope-inline"];
    }
    if (node && Array.isArray(node.children)) {
      for (const child of node.children) {
        walk(child);
      }
    }
  }
  return (tree) => walk(tree);
}

export default defineConfig({
  base,
  cacheDir,
  markdown: {
    rehypePlugins: [rehypeHighlightProviderScopes],
  },
  vite: {
    cacheDir: process.env.VITE_CACHE_DIR || "/tmp/moosync-vite-cache",
  },
  image: {
    service: passthroughImageService(),
  },
  integrations: [
    starlight({
      title: "Moosync Extensions SDK",
      description:
        "Build, test, sign, and distribute sandboxed WebAssembly extensions for Moosync.",
      social: [
        {
          icon: "github",
          label: "GitHub",
          href: "https://github.com/Moosync/extensions-sdk",
        },
      ],
      expressiveCode: {
        shiki: {
          langAlias: {
            starlark: "python",
            bzl: "python",
          },
        },
      },
      customCss: ["./src/styles/custom.css"],
      sidebar: [
        {
          label: "Get Started",
          items: [
            { slug: "get-started/prerequisites" },
            { slug: "get-started/ide-setup" },
            { slug: "get-started/workspace-and-scaffolding" },
            { slug: "get-started/manifest-and-permissions" },
          ],
        },
        {
          label: "Tutorials",
          items: [
            { slug: "tutorials/first-extension" },
            { slug: "tutorials/handling-events-and-host-apis" },
            { slug: "tutorials/accounts-and-oauth" },
            { slug: "tutorials/networking-and-http" },
            { slug: "tutorials/testing-with-moounit" },
            { slug: "tutorials/full-example" },
          ],
        },
        {
          label: "How-To Guides",
          items: [
            { slug: "how-to/extension-repository" },
            { slug: "how-to/binaries-and-hashes" },
            { slug: "how-to/multi-platform" },
          ],
        },
        {
          label: "Reference",
          items: [
            { slug: "reference/provider-scopes" },
            { slug: "reference/api-docs" },
          ],
        },
        {
          label: "Explanation & Best Practices",
          items: [
            { slug: "explanation/runtime-and-quirks" },
            { slug: "explanation/general-rules" },
          ],
        },
      ],
    }),
  ],
});
