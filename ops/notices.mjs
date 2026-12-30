// Preserve the locked frontend packages' notices alongside the served JavaScript.
import { readFileSync, readdirSync, writeFileSync } from "node:fs";

const { packages } = JSON.parse(readFileSync("package-lock.json", "utf8"));
const notices = [];
for (const [directory, entry] of Object.entries(packages)) {
  if (!directory || entry.dev) continue;
  const name = directory.split("node_modules/").at(-1);
  // The compiler runtime ships Meta's MIT header and references the React root license.
  const source = name === "react-compiler-runtime" ? "node_modules/react" : directory;
  const files = readdirSync(source).filter((f) => /^(licen[cs]e|copying|ofl|notice)(\.|$)/i.test(f));
  if (!files.length) throw new Error("Missing notice for " + name);
  notices.push(name + " " + entry.version + " · " + entry.license);
  for (const file of files.sort()) notices.push(readFileSync(source + "/" + file, "utf8"));
}
writeFileSync("dist/assets/THIRD-PARTY.txt", notices.join("\n\n"));
