#!/usr/bin/env python3
import io
import math
import os
import re
import secrets
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlparse

import requests
from flask import Flask, jsonify, request, send_from_directory
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_DIR = Path(__file__).resolve().parent
FONT_PATH = BASE_DIR / "fonts" / "MPLUSRounded1c-Regular.ttf"
OUTPUT_DIR = BASE_DIR / "generated"
OUTPUT_DIR.mkdir(exist_ok=True)

WIDTH, HEIGHT = 1200, 630
AVATAR_W = 520
CONTENT_X, CONTENT_W, CONTENT_H = 650, 430, 520
MEDIA_W, MEDIA_H, MEDIA_GAP = 390, 155, 8
BLOCK_TOP_MIN = 40

WHITE = (255, 255, 255)
GRAY = (165, 165, 165)
WATERMARK = "https://miq.noely.f5.si"
IMAGE_HOSTS = {"pbs.twimg.com", "pbs.x.com", "abs.twimg.com"}

HANGING = set("、。，．,.")
NO_LINE_START = set("!?！？…‥」』）)】〕〉》・ーぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ")
USER_RE = re.compile(r"[A-Za-z0-9_]{1,15}")
ID_RE = re.compile(r"[0-9]{1,20}")
TOKEN_RE = re.compile(r"[A-Za-z0-9%$#@_'\-/:+&]+(?:[.,][0-9A-Za-z]+)*|.")

app = Flask(__name__)
session = requests.Session()
session.headers["User-Agent"] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/150 Safari/537.36"
)

PAGE = r"""<!doctype html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>noelel - TwitterMiQ</title>
<style>
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#f5f7fa;color:#111;font-family:system-ui,-apple-system,"Segoe UI","Noto Sans JP",sans-serif}
main{width:min(720px,100% - 28px);margin:auto;padding:48px 0}
header{display:flex;align-items:center;gap:14px;margin-bottom:24px}
.logo{width:48px;height:48px;border-radius:14px;background:#111;color:#fff;display:grid;place-items:center;font-size:24px}
h1,h2,p{margin:0}
h1{font-size:32px;letter-spacing:-.04em}
header p,small,#handle{color:#667085}
section{background:#fff;border:1px solid #e4e7ec;border-radius:20px;padding:22px;margin-top:14px;box-shadow:0 8px 25px #1018280a}
h2{margin-bottom:16px}
label{font-weight:700;display:block;margin-bottom:9px}
.row{display:flex;gap:9px}
input[type=url]{width:100%;min-width:0;padding:13px 14px;border:1px solid #d0d5dd;border-radius:12px;font:inherit}
input[type=url]:focus{outline:none;border-color:#1d9bf0;box-shadow:0 0 0 4px #1d9bf01a}
button,.button{border:0;border-radius:12px;padding:13px 16px;font:inherit;font-weight:700;cursor:pointer;background:#111;color:#fff;text-decoration:none}
button:disabled{opacity:.55;cursor:wait}
small{display:block;margin-top:8px}
.tweet{border:1px solid #e4e7ec;border-radius:16px;padding:17px}
.user{display:flex;align-items:center;gap:10px}
#avatar{width:46px;height:46px;border-radius:50%;object-fit:cover;background:#eee}
#text{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65;margin:15px 0 12px}
a{color:#1677b8;font-size:14px}
.check{display:flex;align-items:center;gap:8px;margin:16px 0}
#color{width:18px;height:18px}
#generate{width:100%}
#result-img{display:block;width:100%;border-radius:12px}
.actions{margin-top:14px}
.actions>*{flex:1;text-align:center;background:#eef0f3;color:#344054}
#message{margin-top:14px;padding:13px 15px;border-radius:13px;background:#fef3f2;color:#b42318;white-space:pre-wrap}
#loading{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#111;color:#fff;padding:11px 16px;border-radius:99px}
footer{margin-top:14px}
@media(max-width:600px){main{padding:28px 0}.row{flex-direction:column}}
</style>
</head>
<body>
<main>
  <header>
    <div class="logo">✦</div>
    <div><h1>TwitterMiQ</h1><p>Twitterの投稿をMake It A Quoteするサイトです。</p></div>
  </header>

  <section>
    <blockquote class="twitter-tweet"><p lang="ja" dir="ltr">【Make it a quoteのサービス終了のお知らせ】<br>日ごろからMake it A Quoteサービスをご利用いただきありがとうございます。<br>早速ですが、Make it A Quoteサービスは2026年12月31日をもちましてサービスを終了します。<br>理由は以下の二つです。<br>・サーバーリソースの圧迫<br>・アクセス数減少<br>リプ欄に続く</p>&mdash; noelelのホームラボメンテナンス情報 (@kaakyp8z) <a href="https://x.com/kaakyp8z/status/2109752220766089713?ref_src=twsrc%5Etfw">October 12, 2026</a></blockquote>
    <script async src="https://platform.x.com/widgets.js" charset="utf-8"></script>
    <label for="url">投稿URL</label>
    <div class="row">
      <input id="url" type="url" placeholder="https://x.com/user/status/1234567890">
      <button id="load">取得</button>
    </div>
    <small>x.com / twitter.com / fxtwitter.com / vxtwitter.com</small>
  </section>

  <section id="preview" hidden>
    <h2>プレビュー</h2>
    <div class="tweet">
      <div class="user">
        <img id="avatar" alt="">
        <div><b id="name"></b><div id="handle"></div></div>
      </div>
      <div id="text"></div>
      <a id="source" target="_blank" rel="noopener">元の投稿を開く ↗</a>
    </div>
    <label class="check"><input id="color" type="checkbox" checked>カラーで生成</label>
    <button id="generate">Make it a Quote</button>
  </section>

  <section id="result" hidden>
    <h2>完成</h2>
    <img id="result-img" alt="Quote image">
    <div class="row actions">
      <a id="open" class="button" target="_blank" rel="noopener">画像を開く</a>
      <button id="copy">画像URLをコピー</button>
    </div>
  </section>

  <div id="message" hidden></div>
  <div id="loading" hidden></div>
  <footer><a href="https://x.com/kakyu0630pi" target="_blank" rel="noopener">作者Twitter</a></footer>
</main>

<script>
"use strict";

const HOSTS = ["x.com", "twitter.com", "mobile.twitter.com", "fxtwitter.com", "vxtwitter.com"];
const $ = (id) => document.getElementById(id);
let target = null;

function parseTweetUrl(value) {
  let url;
  try {
    url = new URL(value.trim());
  } catch {
    throw new Error("URLが正しくありません。");
  }
  if (!HOSTS.includes(url.hostname.replace(/^www\./, ""))) {
    throw new Error("X / TwitterのURLを入力してください。");
  }
  const match = url.pathname.match(/^\/(?:.*\/)?([^/]+)\/status\/(\d+)(?:\/|$)/i);
  if (!match) throw new Error("投稿IDを取得できませんでした。");
  return { user: match[1], id: match[2] };
}

async function fetchJson(path, options) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => {
    throw new Error(`サーバーの応答が不正です (HTTP ${response.status})`);
  });
  if (!response.ok || !data.success) {
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return data;
}

async function run(label, task) {
  $("message").hidden = true;
  $("loading").textContent = label;
  $("loading").hidden = false;
  $("load").disabled = $("generate").disabled = true;
  try {
    await task();
  } catch (error) {
    $("message").textContent = error.message;
    $("message").hidden = false;
  } finally {
    $("loading").hidden = true;
    $("load").disabled = $("generate").disabled = false;
  }
}

function loadTweet() {
  if ($("load").disabled) return;
  target = null;
  $("preview").hidden = $("result").hidden = true;

  run("投稿を取得しています…", async () => {
    const parsed = parseTweetUrl($("url").value);
    const query = new URLSearchParams(parsed);
    const { status } = await fetchJson(`/api/tweet?${query}`, { cache: "no-store" });
    const author = status.author || {};

    target = parsed;
    $("avatar").src = author.avatar_url || "";
    $("name").textContent = author.name || "";
    $("handle").textContent = author.screen_name ? `@${author.screen_name}` : "";
    $("text").textContent = status.text || "";
    $("source").href = status.url || $("url").value;
    $("preview").hidden = false;
  });
}

function generateQuote() {
  $("result").hidden = true;

  run("MIQ画像を生成しています…", async () => {
    const { url } = await fetchJson("/api/quote", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...target, color: $("color").checked }),
    });
    $("result-img").src = $("open").href = url;
    $("result").hidden = false;
    $("result").scrollIntoView({ behavior: "smooth", block: "center" });
  });
}

async function copyUrl() {
  try {
    await navigator.clipboard.writeText($("open").href);
    $("copy").textContent = "コピーしました ✓";
    setTimeout(() => ($("copy").textContent = "画像URLをコピー"), 1500);
  } catch {
    $("message").textContent = "URLをコピーできませんでした。";
    $("message").hidden = false;
  }
}

$("load").addEventListener("click", loadTweet);
$("generate").addEventListener("click", generateQuote);
$("copy").addEventListener("click", copyUrl);
$("url").addEventListener("keydown", (event) => {
  if (event.key === "Enter") loadTweet();
});
</script>
</body>
</html>
"""


@lru_cache(maxsize=None)
def font(size):
    if not FONT_PATH.is_file():
        raise RuntimeError(f"フォントがありません: {FONT_PATH}")
    return ImageFont.truetype(str(FONT_PATH), size)


def text_width(text, size):
    left, _, right, _ = font(size).getbbox(text)
    return right - left


def wrap_text(text, size, max_width):
    def fits(s):
        return text_width(s, size) <= max_width

    lines = []
    for paragraph in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        current = []
        for token in TOKEN_RE.findall(paragraph):
            line = "".join(current)
            if current and fits(line + token):
                current.append(token)
                continue

            if current:
                if token in HANGING:
                    lines.append(line + token)
                    current = []
                    continue
                if token in NO_LINE_START and len(current) >= 2:
                    last = current.pop()
                    lines.append("".join(current))
                    current = [last, token]
                    continue
                lines.append(line)

            if not fits(token):
                chunk = ""
                for char in token:
                    if chunk and not fits(chunk + char):
                        lines.append(chunk)
                        chunk = ""
                    chunk += char
                token = chunk
            current = [token]

        if current or not paragraph:
            lines.append("".join(current))
    return lines


def fit_text(text, max_width, max_height, start_size, min_size=16):
    if not text:
        return start_size, round(start_size * 1.33), []

    for size in range(start_size, min_size - 1, -1):
        line_height = round(size * 1.33)
        lines = wrap_text(text, size, max_width)
        if len(lines) * line_height <= max_height:
            return size, line_height, lines

    lines = lines[: max(1, max_height // line_height)]
    last = lines[-1]
    while last and text_width(last + "…", size) > max_width:
        last = last[:-1]
    lines[-1] = last + "…"
    return size, line_height, lines


def download_image(url, color):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in IMAGE_HOSTS:
        raise ValueError(f"許可されていない画像URLです: {url}")

    response = session.get(url, timeout=60, allow_redirects=False)
    if response.status_code != 200:
        raise RuntimeError(f"画像取得HTTPエラー: {response.status_code}")

    image = Image.open(io.BytesIO(response.content)).convert("RGB")
    return image if color else ImageOps.grayscale(image).convert("RGB")


def paste_image(canvas, url, color, box, fit):
    x, y, w, h = box
    try:
        image = fit(download_image(url, color), (w, h), Image.Resampling.LANCZOS)
    except (requests.RequestException, OSError, ValueError, RuntimeError) as e:
        app.logger.warning("画像を読み込めません: %s", e)
        return
    canvas.paste(image, (x + (w - image.width) // 2, y + (h - image.height) // 2))


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


@lru_cache(maxsize=1)
def gradient():
    start_x, width, top_bias, edge_fade = 140, 520, 0.4, 240
    alpha = []
    for y in range(HEIGHT):
        bias = top_bias * (1 - y / (HEIGHT - 1))
        for x in range(WIDTH):
            base = smoothstep((x - start_x) / width + bias)
            edge = smoothstep((x - (AVATAR_W - edge_fade)) / edge_fade)
            alpha.append(round(255 * (1 - (1 - base) * (1 - edge))))

    overlay = Image.new("RGBA", (WIDTH, HEIGHT))
    mask = Image.new("L", (WIDTH, HEIGHT))
    mask.putdata(alpha)
    overlay.putalpha(mask)
    return overlay


def italic_text(text, size):
    left, top, right, bottom = font(size).getbbox(text)
    shear = math.tan(math.radians(-12))
    pad = math.ceil(abs((bottom - top) * shear)) + 4
    width, height = right - left + 8, bottom - top + 16

    upright = Image.new("RGB", (width, height))
    ImageDraw.Draw(upright).text((4 - left, 8 - top), text, font=font(size), fill=WHITE)

    slanted = upright.transform(
        (width + pad * 2, height),
        Image.Transform.AFFINE,
        (1, -shear, shear * height / 2 - pad, 0, 1, 0),
        resample=Image.Resampling.BICUBIC,
    )
    return slanted, 8 - top


def media_urls(tweet):
    media = tweet.get("media") or {}
    urls = [
        item.get("url")
        for item in media.get("all") or []
        if str(item.get("type", "")).lower() in ("photo", "image")
    ]
    urls = [u for u in urls if u] or [
        item["url"] for item in media.get("photos") or [] if item.get("url")
    ]
    return list(dict.fromkeys(urls))[:4]


def generate_miq(tweet, color=True):
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), "black")
    author = tweet.get("author") or {}

    if avatar_url := author.get("avatar_url"):
        paste_image(canvas, avatar_url, color, (0, 0, AVATAR_W, HEIGHT), ImageOps.fit)
    canvas.alpha_composite(gradient())
    draw = ImageDraw.Draw(canvas)

    text = str(tweet.get("text") or "").strip()
    start_size = next(
        (size for limit, size in ((60, 44), (100, 38), (160, 33)) if len(text) <= limit),
        28,
    )
    urls = media_urls(tweet)
    below_text = 93 + MEDIA_H if urls else 77
    size, line_height, lines = fit_text(text, CONTENT_W, CONTENT_H - below_text, start_size)
    text_height = len(lines) * line_height
    top = max(BLOCK_TOP_MIN, int((HEIGHT - text_height - below_text) / 2) - 5)
    center_x = CONTENT_X + CONTENT_W // 2

    for i, line in enumerate(lines):
        x = CONTENT_X + (CONTENT_W - text_width(line, size)) // 2
        y = top + round(line_height * 0.88) + i * line_height
        draw.text((x, y), line, font=font(size), fill=WHITE, anchor="ls")

    author_y = top + text_height + 40

    if name := author.get("name"):
        for name_size in range(22, 11, -1):
            name_image, baseline = italic_text(f"- {name}", name_size)
            if name_image.width <= CONTENT_W:
                break
        canvas.paste(name_image, (center_x - name_image.width // 2, author_y - baseline))

    if screen_name := author.get("screen_name"):
        handle = f"@{screen_name}"
        handle_size = 18
        while handle_size > 11 and text_width(handle, handle_size) > CONTENT_W:
            handle_size -= 1
        x = CONTENT_X + (CONTENT_W - text_width(handle, handle_size)) // 2
        draw.text((x, author_y + 31), handle, font=font(handle_size), fill=GRAY, anchor="la")

    media_x = CONTENT_X + (CONTENT_W - MEDIA_W) // 2
    media_y = author_y + 53
    if len(urls) == 1:
        cell_w, cell_h = MEDIA_W, MEDIA_H
    else:
        cell_w, cell_h = (MEDIA_W - MEDIA_GAP) // 2, (MEDIA_H - MEDIA_GAP) // 2
    for i, url in enumerate(urls):
        row, col = divmod(i, 2)
        x = media_x + col * (cell_w + MEDIA_GAP)
        y = media_y + row * (cell_h + MEDIA_GAP)
        paste_image(canvas, url, color, (x, y, cell_w, cell_h), ImageOps.contain)

    draw.text(
        (WIDTH - 18 - text_width(WATERMARK, 17), HEIGHT - 17),
        WATERMARK, font=font(17), fill=GRAY, anchor="ls",
    )

    prefix = "miq_" if color else "miq_mono_"
    filename = f"{prefix}{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(5)}.jpg"
    canvas.convert("RGB").save(OUTPUT_DIR / filename, quality=92, optimize=True)
    return filename


def fetch_tweet(user, tweet_id):
    response = session.get(
        f"https://api.fxtwitter.com/{quote(user, safe='')}/status/{tweet_id}",
        headers={"Accept": "application/json"},
        timeout=30,
    )
    if not response.ok:
        raise RuntimeError(f"FxTwitter HTTP {response.status_code}")

    data = response.json()
    tweet = data.get("tweet") or data.get("status")
    if not isinstance(tweet, dict):
        raise RuntimeError("FxTwitterの応答に投稿がありません")
    return tweet


def error(message, status):
    return jsonify(success=False, error=message), status


@app.get("/")
def index():
    return PAGE


def valid_target(user, tweet_id):
    return (
        isinstance(user, str)
        and isinstance(tweet_id, str)
        and USER_RE.fullmatch(user)
        and ID_RE.fullmatch(tweet_id)
    )


@app.get("/api/tweet")
def api_tweet():
    user = request.args.get("user", "")
    tweet_id = request.args.get("id", "")
    if not valid_target(user, tweet_id):
        return error("user または id が不正です", 400)

    try:
        return jsonify(success=True, status=fetch_tweet(user, tweet_id))
    except (requests.RequestException, ValueError, RuntimeError) as e:
        return error(str(e), 502)


@app.post("/api/quote")
def api_quote():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("リクエストが不正です", 400)

    user, tweet_id = data.get("user"), data.get("id")
    if not valid_target(user, tweet_id):
        return error("user または id が不正です", 400)

    try:
        tweet = fetch_tweet(user, tweet_id)
    except (requests.RequestException, ValueError, RuntimeError) as e:
        return error(str(e), 502)

    color = data.get("color") is not False
    try:
        filename = generate_miq(tweet, color)
    except Exception as e:
        app.logger.exception("画像生成に失敗しました")
        return error(str(e), 500)

    url = f"{request.host_url}generated/{filename}"
    return jsonify(success=True, url=url, color=color)


@app.get("/generated/<path:filename>")
def generated(filename):
    return send_from_directory(OUTPUT_DIR, filename)


if __name__ == "__main__":
    app.run(
        host=os.environ.get("MIQ_HOST", "0.0.0.0"),
        port=int(os.environ.get("MIQ_PORT", "5000")),
        threaded=True,
    )
