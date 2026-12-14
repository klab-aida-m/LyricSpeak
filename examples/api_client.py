"""Send a conversation to LyricSpeak and save the completed rap (stdlib only)."""
import argparse
import json
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conversation_file", type=Path, help="UTF-8 conversation text file")
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, default=Path("rap.flac"))
    parser.add_argument("--style", default="auto", help="Style ID from GET /api/styles (default: auto)")
    parser.add_argument("--bpm", type=int, help="60-200; omit to use the style's recommended tempo")
    parser.add_argument("--voice", choices=("auto", "male", "female", "neutral"), default="auto", help="Preferred vocal type")
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=900, help="Maximum wait in seconds")
    parser.add_argument("--lyrics-only", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    opener = build_opener(ProxyHandler({}))

    def call(path, data=None):
        body = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
        req = Request(base + path, body, headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=30) as response:
            return json.load(response)

    try:
        text = args.conversation_file.read_text(encoding="utf-8-sig")
        if args.lyrics_only:
            print(call("/api/lyrics", {"conversation": text})["lyrics"])
            return
        payload = {"conversation": text, "style": args.style, "voice": args.voice, "duration": args.duration}
        if args.bpm is not None:
            payload["bpm"] = args.bpm
        song = call("/api/rap", payload)
        print(f"Generation ID: {song['id']}", flush=True)
        print(f"Style: {song['selected_style']} / {song['selected_bpm']} BPM", flush=True)
        deadline = time.monotonic() + args.timeout
        previous = None
        while time.monotonic() < deadline:
            state = call(song["status_url"])["status"]
            if state != previous:
                print(f"Status: {state}", flush=True)
                previous = state
            if state == "complete":
                with opener.open(base + song["audio_url"], timeout=120) as audio:
                    with args.output.open("wb") as target:
                        while chunk := audio.read(65536):
                            target.write(chunk)
                print(f"Saved: {args.output}")
                return
            if state in ("failed", "stopped", "paused"):
                raise RuntimeError(f"Generation ended: {state}; inspect {base}{song['events_url']}")
            time.sleep(2)
        raise RuntimeError(f"Timed out. Generation continues; check {base}{song['status_url']} or POST {song['stop_url']}.")
    except HTTPError as error:
        with error:
            detail = error.read().decode("utf-8", "replace")
        parser.exit(1, f"HTTP {error.code}: {detail}\n")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
