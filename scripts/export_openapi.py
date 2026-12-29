import argparse
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = ROOT / "apps" / "backend" / "src"
DEFAULT_OUTPUT = ROOT / "packages" / "contracts" / "openapi.json"
SYNTHETIC_SETTINGS = {
    "DATABASE_HOST": "openapi.invalid",
    "DATABASE_PORT": "5432",
    "DATABASE_NAME": "openapi",
    "DATABASE_USER": "openapi",
    "DATABASE_PASSWORD": "synthetic-openapi-only",
    "OIDC_TRANSACTION_ENCRYPTION_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    "AUTH_RATE_LIMIT_HMAC_KEY": "synthetic-openapi-only-rate-limit-key",
}


def generate_document() -> str:
    sys.path.insert(0, str(BACKEND_SRC))
    with patch.dict(os.environ, SYNTHETIC_SETTINGS):
        from main import app

        return json.dumps(app.openapi(), ensure_ascii=True, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify the FastAPI OpenAPI contract.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the generated OpenAPI document")
    mode.add_argument("--check", action="store_true", help="fail if the document is stale")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="output path (defaults to packages/contracts/openapi.json)",
    )
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    generated = generate_document()

    if args.write:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(generated, encoding="utf-8", newline="\n")
        print(f"Wrote {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")
        return 0

    try:
        current = output.read_text(encoding="utf-8")
    except FileNotFoundError:
        current = ""
    if current != generated:
        print(f"OpenAPI contract is stale: {output}", file=sys.stderr)
        print("Run `pnpm api:generate` to regenerate it.", file=sys.stderr)
        return 1

    print(f"OpenAPI contract is current: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
