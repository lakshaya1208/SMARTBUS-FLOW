// Bundles the React app with esbuild and compiles Tailwind CSS. Output: dist/
import * as esbuild from "esbuild";
import { compile } from "tailwindcss";
import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const watch = process.argv.includes("--watch");

async function walk(dir) {
  const entries = await fs.readdir(dir, { withFileTypes: true });
  return (await Promise.all(entries.map((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? walk(p) : [p];
  }))).flat();
}

async function buildCss() {
  const compiler = await compile(await fs.readFile("src/assets/styles.css", "utf8"), {
    loadStylesheet: async (id) => {
      const file = require.resolve(id === "tailwindcss" ? "tailwindcss/index.css" : id);
      return { path: file, base: path.dirname(file), content: await fs.readFile(file, "utf8") };
    },
  });
  const candidates = new Set();
  for (const f of await walk("src")) {
    if (!/\.jsx?$/.test(f)) continue;
    for (const token of (await fs.readFile(f, "utf8")).split(/[\s"'`{}]+/)) candidates.add(token);
  }
  await fs.writeFile("dist/app.css", compiler.build([...candidates]));
}

await fs.mkdir("dist", { recursive: true });
await fs.copyFile("index.html", "dist/index.html");
await fs.copyFile("track.html", "dist/track.html");
const options = {
  entryPoints: ["src/main.jsx"], bundle: true, outfile: "dist/app.js", jsx: "automatic", format: "iife",
  minify: !watch, define: { "process.env.NODE_ENV": watch ? '"development"' : '"production"' }, logLevel: "info",
  plugins: [{ name: "tailwind", setup: (b) => b.onEnd(buildCss) }],
};
if (watch) await (await esbuild.context(options)).watch();
else await esbuild.build(options);
