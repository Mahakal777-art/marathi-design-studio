#!/usr/bin/env python3
"""Small local Cloudflare Pages-like static server with clean .html URL resolution."""
from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


def resolve_clean_html_path(root: Path, request_path: str) -> Path:
    """Resolve /page to page.html before treating same-named directories as folders."""
    root = root.resolve()
    decoded = unquote(urlsplit(request_path).path)
    if decoded == "/":
        index = root / "index.html"
        return index if index.is_file() else root
    parts = [part for part in PurePosixPath(decoded).parts if part not in ("/", "", ".")]
    if any(part == ".." for part in parts):
        return root / "__invalid_path__"
    candidate = root.joinpath(*parts).resolve()
    if candidate != root and root not in candidate.parents:
        return root / "__invalid_path__"
    if not candidate.suffix:
        html_candidate = candidate.with_name(candidate.name + ".html")
        if html_candidate.is_file():
            return html_candidate
    return candidate


class PagesCleanURLHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        return str(resolve_clean_html_path(Path(self.directory or "."), path))

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        """Stand in for the Worker event counter, which the static preview lacks."""
        if urlsplit(self.path).path != "/api/events":
            self.send_error(501, "Unsupported method ('POST')")
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(min(length, 4096)) if length else b""
        import json

        try:
            payload = json.loads(raw.decode("utf-8")) if raw else None
        except (UnicodeDecodeError, ValueError):
            payload = None
        allowed = {"studio_open", "export_success", "share_click"}
        if not isinstance(payload, dict) or payload.get("name") not in allowed:
            self.send_response(400)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(b'{"error":"Unsupported event name."}')
            return
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()


class PagesPreviewServer(ThreadingHTTPServer):
    # Page loads and service-worker precaching open many sockets at once. The
    # default accept backlog of 5 overflows under that burst and the OS refuses
    # the extra connections (ERR_CONNECTION_REFUSED), which breaks module loads.
    request_queue_size = 128
    daemon_threads = True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", default="dist-full")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--bind", default="127.0.0.1")
    args = parser.parse_args()
    directory = Path(args.directory).resolve()
    if not directory.is_dir():
        raise SystemExit("Static Pages directory does not exist: " + str(directory))
    server = PagesPreviewServer((args.bind, args.port), partial(PagesCleanURLHandler, directory=str(directory)))
    print(f"Static Pages preview serving {directory} on http://{args.bind}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
