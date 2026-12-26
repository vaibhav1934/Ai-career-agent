import { existsSync, readFileSync } from "node:fs";

const required = [
  ".python-version",
  ".venv",
  "pyproject.toml",
  "uv.lock",
  "pnpm-workspace.yaml",
  "pnpm-lock.yaml",
];

const missing = required.filter((path) => !existsSync(path));
if (missing.length > 0) {
  throw new Error(`Missing F01 files: ${missing.join(", ")}`);
}

const pythonVersion = readFileSync(".python-version", "utf8").trim();
if (pythonVersion !== "3.13") {
  throw new Error(`Expected Python 3.13, found ${pythonVersion}`);
}

const packageJson = JSON.parse(readFileSync("package.json", "utf8"));
if (packageJson.packageManager !== "pnpm@12.31.0") {
  throw new Error("packageManager must pin pnpm@12.31.0");
}

console.log("M01-F01 project metadata verified");
