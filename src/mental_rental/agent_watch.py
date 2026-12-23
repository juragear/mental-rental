"""Export a portable agent replay or follow a table on a trusted local computer."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .agent_replay import episode
from .agent_table import recording
from .model import Data
from .upkeep import with_tracking

BASE = Path(__file__).resolve().parents[2]
UI = BASE / "notebooks" / "agent_watch"
ART = BASE / "outputs" / "cards" / "open" / "icons.svg"


def render(data: Data, watch: bool = False) -> str:
    if (
        not watch
        and data.get("edition")
        in ("icon-1", "social7-1", "weeks-1", "weeks20-1", "initiative-1")
        and data.get("track", True)
    ):
        data = with_tracking(data)
    template = (UI / "index.html").read_text()
    styles = ("table.css", "motion.css", "recipes.css", "track.css", "score.css")
    scripts = ("table.js", "motion.js", "track.js", "score.js", "watch.js")
    assets = {
        "icons": ART.read_text() + (UI.parent / "agent_rooms.svg").read_text(),
        "style": "\n".join((UI / name).read_text() for name in styles),
        "script": "\n".join((UI / name).read_text() for name in scripts),
        "watch": json.dumps(watch),
        "episode": json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"),
    }
    for key, asset in assets.items():
        template = template.replace("{{" + key + "}}", asset)
    if template.count("</script>") != 2:
        raise ValueError("Broken replay script")
    return template


def read(path: Path) -> Data:
    return episode(json.loads(path.read_text()))


class Stream:
    """One verified recording. Never serve a raw table, seed in play or sealed bids."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = Lock()
        self.stamp: tuple[int, int] | None = None
        self.latest: Data = {}

    def get(self) -> Data:
        with self.lock:
            stat = self.path.stat()
            stamp = (stat.st_mtime_ns, stat.st_ino)
            if stamp != self.stamp:
                data = read(self.path)
                if data["frames"][-1]["state"]["status"] == "running":
                    data["seed"] = None
                self.latest = data
                self.stamp = stamp
            return self.latest


def routes(stream: Stream) -> type[BaseHTTPRequestHandler]:
    class Watch(BaseHTTPRequestHandler):
        server: ThreadingHTTPServer

        def do_GET(self) -> None:
            if self.headers.get("Host") not in (
                f"127.0.0.1:{self.server.server_port}",
                f"localhost:{self.server.server_port}",
            ):
                self.send_error(403)
                return
            try:
                data = stream.get()
                tag = f'"{len(data["frames"])}"'
                if self.path == "/":
                    body = render(data, True).encode()
                    mime = "text/html"
                elif self.path == "/frames":
                    if self.headers.get("If-None-Match") == tag:
                        self.send_response(304)
                        self.end_headers()
                        return
                    body = json.dumps(data).encode()
                    mime = "application/json"
                else:
                    self.send_error(404)
                    return
            except (OSError, ValueError):
                self.send_error(503, "Recording unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("ETag", tag)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return Watch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default="live")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8784)
    opt = parser.parse_args()
    try:
        path = recording(opt.game)
        stream = Stream(path)
        data = stream.get()
        output = path.with_name(
            "Watch.html" if opt.game == "live" else opt.game + ".html"
        )
        output.write_text(render(data), encoding="utf-8")
        print(output.resolve(), flush=True)
        if opt.serve:
            if not 0 <= opt.port <= 65535:
                raise ValueError("Invalid port")
            with ThreadingHTTPServer(("127.0.0.1", opt.port), routes(stream)) as server:
                print(f"http://127.0.0.1:{server.server_port}/", flush=True)
                server.serve_forever()
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
