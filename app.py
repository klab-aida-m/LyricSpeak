"""LyricSpeak: a loopback-only, dependency-free ACE Music frontend."""
import argparse
import json
import os
import random
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
ACE_URL = os.environ.get("ACE_MUSIC_URL", "http://127.0.0.1:23765").rstrip("/")
OPENER = build_opener(ProxyHandler({}))
STYLES = {
    "auto": {"label": "おまかせ", "bpm": None, "description": "10スタイルからランダムに選択", "caption": ""},
    "boombap": {"label": "Boom bap", "bpm": 92, "description": "王道のドラムと温かいベース", "caption": "Japanese boom bap hip hop, punchy drums, warm vinyl bass, rhythmic spoken rap vocals, clear Japanese diction"},
    "trap": {"label": "Trap", "bpm": 140, "description": "重低音と細かなハイハット", "caption": "Japanese trap hip hop, deep 808 bass, crisp hi hats, rhythmic Japanese rap vocals, energetic flow"},
    "lofi": {"label": "Lo-fi", "bpm": 80, "description": "ゆったりしたピアノとビート", "caption": "Japanese lo-fi hip hop, mellow piano, laid back drums, intimate Japanese spoken rap vocals"},
    "party": {"label": "Party rap · ノリノリ", "bpm": 128, "description": "跳ねるビートと掛け声で盛り上がる", "caption": "Japanese party rap, high energy dance floor anthem, bouncy four on the floor drums, catchy brass stabs, crowd chants, playful rhythmic Japanese rap vocals"},
    "funk": {"label": "Funk rap · ごきげん", "bpm": 115, "description": "弾むベースとカッティングギター", "caption": "Japanese funk rap, upbeat groovy slap bass, syncopated drums, rhythmic guitar chops, bright brass, playful Japanese rap vocals"},
    "jersey": {"label": "Jersey club · 跳ねる", "bpm": 145, "description": "跳ねるキックで踊れるクラブラップ", "caption": "Japanese Jersey club rap, energetic bouncing triplet kick patterns, chopped vocal percussion, heavy sub bass, dance battle energy, rhythmic Japanese rap vocals"},
    "drill": {"label": "Drill · 攻める", "bpm": 145, "description": "滑る808ベースと鋭いフロウ", "caption": "Japanese drill rap, dark cinematic synths, sliding 808 bass, syncopated hard drums, rapid hi hats, intense confident Japanese rap flow"},
    "eurobeat": {"label": "Eurobeat rap · 疾走", "bpm": 160, "description": "明るいシンセと疾走感のあるビート", "caption": "Japanese eurobeat rap crossover, fast driving four on the floor beat, bright supersaw synth riffs, energetic octave bass, uplifting arcade racing atmosphere, rapid Japanese rap vocals"},
    "dnb": {"label": "Drum & bass · 高速", "bpm": 174, "description": "高速ブレイクビーツにラップを乗せる", "caption": "Japanese drum and bass rap, fast rolling breakbeats, powerful reese bass, energetic rave synths, tight rapid Japanese rap flow, high intensity"},
    "speedrap": {"label": "Speed rap · 超高速", "bpm": 190, "description": "畳みかける早口ラップと強いビート", "caption": "Japanese speed rap, relentless fast articulated rap vocals, rapid fire syllables, double time flow, hard punchy drums, driving bass, explosive high energy"},
}

VOICES = {
    "auto": "",
    "male": "male lead rap vocals, masculine vocal timbre",
    "female": "female lead rap vocals, feminine vocal timbre",
    "neutral": "androgynous lead rap vocals, gender-neutral vocal timbre",
}

# Each pair ends in words with matching Japanese vowel sounds.
# Select from the conversation's topic, while retaining the original words.
RHYME_PAIRS = (
    (("仕事", "会社", "残業", "疲れ", "働", "学校", "勉強"),
     ("言葉ににじむ感情", "ビートに刻む残響")),
    (("休", "ひと息", "のんびり", "景色", "夕焼け", "空"),
     ("ひと息ついて休憩", "言葉で描く風景")),
    (("明日", "夢", "目標", "挑戦", "頑張", "予定"),
     ("胸にふくらむ期待", "ここからつくる未来")),
    (("友", "仲間", "一緒", "みんな", "会おう"),
     ("言葉を交わす仲間", "このひとときが宝")),
)
DEFAULT_RHYME = ("声に乗せるこの展開", "言葉は越えるその限界")


def rhyme_couplet(lines):
    topic = " ".join(lines)
    endings = next((pair for keywords, pair in RHYME_PAIRS
                    if any(word in topic for word in keywords)), DEFAULT_RHYME)
    second = lines[1] if len(lines) > 1 else "その言葉をビートに乗せて"
    return [f"{lines[0]}　{endings[0]}", f"{second}　{endings[1]}"]


def draft_lyrics(conversation):
    """Start with Yo!Yo! and add topic-based rhyming couplets."""
    if not isinstance(conversation, str) or not conversation.strip():
        raise ValueError("会話を入力してください。")
    if len(conversation) > 8000:
        raise ValueError("会話は8,000文字以内にしてください。")
    lines = []
    for line in conversation.strip().splitlines():
        line = re.sub(r"^\s*[^：:]{1,24}[：:]\s*", "", line).strip()
        for part in re.split(r"[。！？!?]+", line):
            part = re.sub(r"\[[^\]]*\]", "", part).strip()
            if part:
                lines.extend(part[i:i + 28] for i in range(0, len(part), 28))
    if not lines:
        raise ValueError("歌詞にできる会話を入力してください。")
    bars = []
    for start in range(0, len(lines), 2):
        bars.extend(rhyme_couplet(lines[start:start + 2]))
    sections = []
    for start in range(0, len(bars), 8):
        sections.append("[Verse]\n" + "\n".join(bars[start:start + 8]))
    hook = "[Chorus]\nこの会話から生まれる期待\n次の一歩でひらく未来\n声を重ねて変わる展開\nビートに乗って越える限界"
    sections.insert(1, hook)
    lyrics = "Yo!Yo!\n\n" + "\n\n".join(sections)
    if len(lyrics) > 12000:
        raise ValueError("韻を加えると歌詞が長くなりすぎます。会話を短くして再試行してください。")
    return lyrics


def generation_payload(data, *, selection=None):
    lyrics = data.get("lyrics")
    if not isinstance(lyrics, str) or not lyrics.strip() or len(lyrics) > 12000:
        raise ValueError("歌詞を1〜12,000文字で入力してください。")
    style = data.get("style", "auto")
    if not isinstance(style, str) or style not in STYLES:
        raise ValueError("スタイルを選び直してください。")
    if style == "auto":
        style = random.choice(tuple(key for key in STYLES if key != "auto"))
    voice = data.get("voice", "auto")
    if not isinstance(voice, str) or voice not in VOICES:
        raise ValueError("voice は auto・male・female・neutral のいずれかを指定してください。")
    bpm = data.get("bpm", STYLES[style]["bpm"])
    duration = data.get("duration", 30)
    if type(bpm) is not int or type(duration) is not int:
        raise ValueError("BPMと長さは整数で指定してください。")
    if not 60 <= bpm <= 200 or not 15 <= duration <= 120:
        raise ValueError("BPMは60〜200、長さは15〜120秒で指定してください。")
    voice_prompt = f", {VOICES[voice]}" if VOICES[voice] else ""
    if selection is not None:
        selection.update(selected_style=style, selected_bpm=bpm)
    return {"caption": f"{STYLES[style]['caption']}{voice_prompt}, {bpm} BPM. Rap the supplied lyrics in Japanese.",
            "lyrics": lyrics.strip(), "duration": duration, "max_duration": duration,
            "bpm": bpm, "streaming": False}


def rap_payload(data, *, selection=None):
    if ("conversation" in data) == ("lyrics" in data):
        raise ValueError("conversation または lyrics のどちらか一方を指定してください。")
    if "conversation" in data:
        data = {**data, "lyrics": draft_lyrics(data["conversation"])}
    return generation_payload(data, selection=selection)


def ace_request(path, data=None, timeout=20):
    body = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = Request(ACE_URL + path, data=body, headers={"Content-Type": "application/json"})
    return OPENER.open(request, timeout=timeout)


class Handler(BaseHTTPRequestHandler):
    def upstream_error(self, error):
        status = error.code if error.code in (400, 404, 409, 429, 503) else 502
        with error:
            detail = error.read(2000).decode("utf-8", "replace")
        self.respond(status, {"error": f"ACE Music がエラーを返しました ({error.code}): {detail}",
                              "upstream_status": error.code})

    def respond(self, status, body, kind="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path in ("/", "/app.js", "/style.css", "/openapi.json"):
                name, kind = {"/": ("index.html", "text/html; charset=utf-8"),
                              "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                              "/style.css": ("style.css", "text/css; charset=utf-8"),
                              "/openapi.json": ("openapi.json", "application/json; charset=utf-8")}[path]
                self.respond(200, (ROOT / "static" / name).read_bytes(), kind)
            elif path == "/api/styles":
                self.respond(200, {"styles": [{"id": key, "label": preset["label"],
                    "default_bpm": preset["bpm"], "description": preset["description"]}
                    for key, preset in STYLES.items()], "bpm_min": 60, "bpm_max": 200})
            elif path == "/api/health":
                try:
                    with ace_request("/api/identity", timeout=3) as result:
                        if json.load(result).get("service") != "acemusic":
                            raise ValueError("接続先が ACE Music ではありません。")
                    with ace_request("/api/info", timeout=3) as result:
                        self.respond(200, {"connected": True, "info": json.load(result)})
                except (OSError, ValueError):
                    self.respond(200, {"connected": False, "message": "ACE Music を起動してください。"})
            elif re.fullmatch(r"/api/sessions/[a-zA-Z0-9_-]+(?:/(?:flac|events))?", path):
                target = self.path if path.endswith("/events") else path
                with ace_request(target, timeout=120) as result:
                    if path.endswith("/flac"):
                        self.send_response(200)
                        self.send_header("Content-Type", "audio/flac")
                        self.send_header("Content-Disposition", 'inline; filename="lyricspeak.flac"')
                        self.end_headers()
                        while chunk := result.read(65536):
                            self.wfile.write(chunk)
                    else:
                        self.respond(200, result.read())
            else:
                self.respond(404, {"error": "見つかりません。"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except HTTPError as error:
            self.upstream_error(error)
        except (OSError, ValueError) as error:
            self.respond(502, {"error": f"ACE Musicとの通信に失敗しました: {error}"})

    def do_POST(self):
        # Reject cross-origin writes; bind the server to loopback as well.
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            self.respond(403, {"error": "別のサイトからは操作できません。"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 64000:
                raise ValueError("入力サイズが不正です。")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("JSONオブジェクトを指定してください。")
            if self.path == "/api/lyrics":
                self.respond(200, {"lyrics": draft_lyrics(data.get("conversation")), "method": "template"})
            elif self.path == "/api/rap":
                selection = {}
                payload = rap_payload(data, selection=selection)
                with ace_request("/api/sessions", payload) as result:
                    song = json.load(result)
                session_id = song.get("id")
                if not isinstance(session_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", session_id):
                    self.respond(502, {"error": "ACE Music から生成IDが返されませんでした。"})
                    return
                base = f"/api/sessions/{session_id}"
                self.respond(202, {"id": session_id, "status": song.get("status", "queued"),
                                   "lyrics": payload["lyrics"], "status_url": base,
                                   "events_url": base + "/events", "audio_url": base + "/flac",
                                   "stop_url": base + "/stop", **selection})
            elif self.path == "/api/generate":
                selection = {}
                payload = generation_payload(data, selection=selection)
                with ace_request("/api/sessions", payload) as result:
                    self.respond(200, {**json.load(result), **selection})
            elif re.fullmatch(r"/api/sessions/[a-zA-Z0-9_-]+/stop", self.path):
                with ace_request(self.path, {}) as result:
                    self.respond(200, result.read())
            else:
                self.respond(404, {"error": "見つかりません。"})
        except (ValueError, UnicodeDecodeError) as error:
            self.respond(400, {"error": str(error)})
        except HTTPError as error:
            self.upstream_error(error)
        except OSError as error:
            self.respond(502, {"error": f"ACE Music に接続できません。起動状態を確認してください: {error}"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    print(f"LyricSpeak: http://localhost:{args.port}", flush=True)
    print(f"ACE Music: {ACE_URL}", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
