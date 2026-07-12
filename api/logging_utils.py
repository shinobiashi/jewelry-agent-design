import json
import sys


def log_event(event: dict) -> None:
    """Emit one structured JSON line to stdout.

    Cloud Run parses stdout JSON into Cloud Logging's jsonPayload
    automatically and promotes the "severity" key to the log entry's
    severity field, so no dedicated logging client is needed.
    """
    event.setdefault("severity", "INFO")
    print(json.dumps(event, ensure_ascii=False, default=str), file=sys.stdout, flush=True)
