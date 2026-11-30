// node vertrice-build.mjs VERSION OUT, in packages/cli of a patched release
// whose packages are installed: upstream's Node bundle (script/build-node.ts
// --bundle-only) for openbsd-x64, without Bun. vertrice-opencode-setup puts
// the native parts (OpenTUI, node-pty) where upstream's asset collection
// finds them. The web UI is not built: its build runs on Bun.
import { registerHooks } from "node:module"
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises"
import path from "node:path"

// Bun resolves extensionless relative imports of TypeScript files; Node does not.
registerHooks({
  resolve(specifier, context, next) {
    try {
      return next(specifier, context)
    } catch (error) {
      if (error.code !== "ERR_MODULE_NOT_FOUND" || !/^\.\.?\//.test(specifier)) throw error
      for (const suffix of [".ts", ".tsx", "/index.ts"]) {
        try {
          return next(specifier + suffix, context)
        } catch {}
      }
      throw error
    }
  },
})

const [version, out] = process.argv.slice(2)
if (!version || !out) throw new Error("usage: vertrice-build.mjs VERSION OUT")
const { build } = await import("vite")
const { appArchiveAsset, mainConfig } = await import("./vite.node.config.ts")
const { nodeTarget } = await import("./src/node/target.ts")
const { AppArchive } = await import("./src/app-archive.ts")
const { collectNodeAssets, copyNodeAssets, hashNodeAssets } = await import("./script/node-assets.ts")
const { verifyArtifact } = await import("./script/verify-artifact.ts")

const target = nodeTarget(process.platform, process.arch)
const assets = await collectNodeAssets(target)
await rm("dist-node", { recursive: true, force: true })
await copyNodeAssets(assets)
await writeFile(path.join("dist-node", "assets", appArchiveAsset), AppArchive.encode([]))
const config = mainConfig({ version, channel: "latest", assetHash: await hashNodeAssets(assets), target })
// FFF's package says it does not run on OpenBSD, so it is not installed. OpenCode
// imports it lazily and goes without it when the import fails, as it will.
config.plugins.unshift({
  name: "vertrice:no-fff",
  enforce: "pre",
  resolveId: (id) => (id === "@ff-labs/fff-node" ? { id, external: true } : undefined),
})
await build(config)
const bundle = await readFile("dist-node/opencode.mjs", "utf8")
// build-node.ts's check: text imports are inlined, not asset URLs.
if (!bundle.includes('"zhipuai"') || bundle.includes("/assets/snapshot") || bundle.includes('="/assets/'))
  throw new Error("text imports are not inlined in the bundle")
await verifyArtifact("dist-node/opencode.mjs")
await mkdir(path.dirname(path.resolve(out)), { recursive: true })
await rm(out, { recursive: true, force: true })
await rename("dist-node", out)
