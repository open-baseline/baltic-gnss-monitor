#!/usr/bin/env python3
"""
Direct, zero-middleman publisher from GitHub Actions to X (API v2) or Bluesky (ATProto).
Defaults to --dry-run. Never reads or stores credentials in repository files — only env vars.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POST_TXT = ROOT / "docs" / "latest_post.txt"
CARD_PNG = ROOT / "docs" / "latest_card.png"


def ssl_ctx() -> ssl.SSLContext:
    paths = ssl.get_default_verify_paths()
    if paths.cafile or paths.capath:
        return ssl.create_default_context()
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def post_bluesky(text: str, image_path: Path | None) -> None:
    handle = os.environ["BSKY_HANDLE"]
    app_pw = os.environ["BSKY_APP_PASSWORD"]
    ctx = ssl_ctx()

    # 1. Create session
    sess_req = urllib.request.Request(
        "https://bsky.social/xrpc/com.atproto.server.createSession",
        data=json.dumps({"identifier": handle, "password": app_pw}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(sess_req, timeout=30, context=ctx) as resp:
        sess = json.loads(resp.read().decode("utf-8"))
    jwt = sess["accessJwt"]
    did = sess["did"]

    embed = None
    if image_path and image_path.exists():
        img_req = urllib.request.Request(
            "https://bsky.social/xrpc/com.atproto.repo.uploadBlob",
            data=image_path.read_bytes(),
            headers={"Authorization": f"Bearer {jwt}", "Content-Type": "image/png"},
        )
        with urllib.request.urlopen(img_req, timeout=30, context=ctx) as resp:
            blob = json.loads(resp.read().decode("utf-8"))["blob"]
        embed = {
            "$type": "app.bsky.embed.images",
            "images": [{"alt": "Baltic GNSS Monitor summary chart", "image": blob}],
        }

    record = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if embed:
        record["embed"] = embed

    post_req = urllib.request.Request(
        "https://bsky.social/xrpc/com.atproto.repo.createRecord",
        data=json.dumps({"repo": did, "collection": "app.bsky.feed.post", "record": record}).encode("utf-8"),
        headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(post_req, timeout=30, context=ctx) as resp:
        out = json.loads(resp.read().decode("utf-8"))
    print("Published to Bluesky:", out.get("uri"))


def _oauth1_header(method: str, url: str, extra_params: dict | None = None) -> str:
    consumer_key = os.environ["X_API_KEY"]
    consumer_secret = os.environ["X_API_SECRET"]
    token = os.environ["X_ACCESS_TOKEN"]
    token_secret = os.environ["X_ACCESS_SECRET"]

    oauth_params = {
        "oauth_consumer_key": consumer_key,
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": token,
        "oauth_version": "1.0",
    }
    all_params = {**oauth_params, **(extra_params or {})}
    encoded = sorted(
        (urllib.parse.quote(str(k), safe=""), urllib.parse.quote(str(v), safe=""))
        for k, v in all_params.items()
    )
    param_str = "&".join(f"{k}={v}" for k, v in encoded)
    base_str = "&".join([
        method.upper(),
        urllib.parse.quote(url, safe=""),
        urllib.parse.quote(param_str, safe=""),
    ])
    signing_key = f"{urllib.parse.quote(consumer_secret, safe='')}&{urllib.parse.quote(token_secret, safe='')}"
    sig = base64.b64encode(
        hmac.new(signing_key.encode("utf-8"), base_str.encode("utf-8"), hashlib.sha1).digest()
    ).decode("utf-8")
    oauth_params["oauth_signature"] = sig
    return "OAuth " + ", ".join(
        f'{urllib.parse.quote(k, safe="")}="{urllib.parse.quote(v, safe="")}"'
        for k, v in sorted(oauth_params.items())
    )


def post_x(text: str, image_path: Path | None) -> None:
    ctx = ssl_ctx()
    media_id = None

    if image_path and image_path.exists():
        upload_url = "https://upload.twitter.com/1.1/media/upload.json"
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        form_params = {"media_data": b64}
        body = urllib.parse.urlencode(form_params).encode("utf-8")
        req = urllib.request.Request(
            upload_url,
            data=body,
            headers={
                "Authorization": _oauth1_header("POST", upload_url, form_params),
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            media_id = json.loads(resp.read().decode("utf-8"))["media_id_string"]

    tweet_url = "https://api.x.com/2/tweets"
    payload: dict = {"text": text}
    if media_id:
        payload["media"] = {"media_ids": [media_id]}

    req = urllib.request.Request(
        tweet_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": _oauth1_header("POST", tweet_url),
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
        out = json.loads(resp.read().decode("utf-8"))
    print("Published to X:", out.get("data", {}).get("id"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish latest_post.txt + latest_card.png")
    parser.add_argument("--platform", choices=["x", "bluesky"], required=True)
    parser.add_argument("--live", action="store_true", help="Actually publish (otherwise dry-run)")
    args = parser.parse_args()

    text = POST_TXT.read_text(encoding="utf-8").strip()
    img = CARD_PNG if CARD_PNG.exists() else None

    if not args.live:
        print(f"[DRY RUN · {args.platform}] ({len(text)} chars, image={img.name if img else 'none'})")
        print("-" * 50)
        print(text)
        print("-" * 50)
        return 0

    if args.platform == "bluesky":
        post_bluesky(text, img)
    elif args.platform == "x":
        post_x(text, img)
    return 0


if __name__ == "__main__":
    sys.exit(main())
