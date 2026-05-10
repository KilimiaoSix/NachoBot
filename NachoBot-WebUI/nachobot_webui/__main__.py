from __future__ import annotations

import argparse
import os
import threading
import time
import webbrowser

import uvicorn

from .app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the NachoBot local WebUI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--repo-root", default=os.environ.get("NACHOBOT_REPO_ROOT", ""))
    parser.add_argument("--open", action="store_true", help="Open the WebUI in the default browser.")
    args = parser.parse_args()

    if args.repo_root:
        os.environ["NACHOBOT_REPO_ROOT"] = args.repo_root

    if args.open:
        threading.Thread(target=_open_browser, args=(args.host, args.port), daemon=True).start()

    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="info")


def _open_browser(host: str, port: int) -> None:
    time.sleep(1.0)
    webbrowser.open(f"http://{host}:{port}")


if __name__ == "__main__":
    main()
