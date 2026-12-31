import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from job_catalog.greenhouse import normalize_response, serialize_batch


def main() -> None:
    request = json.load(sys.stdin)
    batch = normalize_response(
        request["payload"].encode("utf-8"), request["organization"], request["deadline"]
    )
    print(serialize_batch(batch))


if __name__ == "__main__":
    main()
