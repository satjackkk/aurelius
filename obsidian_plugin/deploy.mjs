// Copy the built plugin into the vault's plugin folder. Vault path: AURELIUS_VAULT, else the default below.
import { copyFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const vault = process.env.AURELIUS_VAULT ?? "C:/Users/Admin/Documents/Obsidian Vault";
const dest = join(vault, ".obsidian", "plugins", "aurelius-quiz");
mkdirSync(dest, { recursive: true });
for (const f of ["main.js", "manifest.json", "styles.css"]) copyFileSync(f, join(dest, f));
console.log(`Deployed to ${dest}. In Obsidian: reload the plugin (or restart) to pick it up.`);
