import { readFile, mkdir, writeFile } from "node:fs/promises";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const specPath = resolve(root, "packages/contracts/openapi.json");
const defaultOutput = resolve(root, "packages/api-client/src/generated.ts");
const args = process.argv.slice(2);
const mode = args[0];
const outputOption = args.indexOf("--output");

if (!["--write", "--check"].includes(mode) || (outputOption !== -1 && !args[outputOption + 1])) {
  console.error(
    "Usage: node scripts/generate_api_types.mjs (--write|--check) [--output <path>]",
  );
  process.exit(2);
}

const outputArg = outputOption === -1 ? defaultOutput : args[outputOption + 1];
const outputPath = isAbsolute(outputArg) ? outputArg : resolve(root, outputArg);

try {
  const schema = JSON.parse(await readFile(specPath, "utf8"));
  const ast = await openapiTS(schema);
  const generated = `${astToString(ast).replace(/\s*$/, "")}\n`;

  if (mode === "--write") {
    await mkdir(dirname(outputPath), { recursive: true });
    await writeFile(outputPath, generated, "utf8");
    console.log(`Wrote ${relative(root, outputPath)}`);
  } else {
    let current;
    try {
      current = await readFile(outputPath, "utf8");
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      current = "";
    }
    if (current !== generated) {
      console.error(`Generated TypeScript contract is stale: ${outputPath}`);
      console.error("Run `pnpm api:generate` to regenerate it.");
      process.exitCode = 1;
    } else {
      console.log(`Generated TypeScript contract is current: ${relative(root, outputPath)}`);
    }
  }
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
