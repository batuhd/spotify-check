"""
Spotify public profile fetcher.

Pulls a user's profile (name, photo), public playlists (name, description,
cover image, track count, link) and saves everything to ./output/<user_id>/.

Usage:
    set SPOTIFY_CLIENT_ID=...
    set SPOTIFY_CLIENT_SECRET=...
    python spotify_profile.py https://open.spotify.com/user/<USER_ID>

Only uses the standard library. Credentials come from a Spotify developer app
(https://developer.spotify.com/dashboard) and are read from env vars only.
"""

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"


def parse_user_id(value: str) -> str:
    # Accepts a profile URL, a spotify:user:ID URI, or a bare ID.
    m = re.search(r"open\.spotify\.com/user/([A-Za-z0-9]+)", value)
    if m:
        return m.group(1)
    m = re.search(r"spotify:user:([A-Za-z0-9]+)", value)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9]+", value.strip()):
        return value.strip()
    raise SystemExit(f"Could not read a user id from: {value}")


def get_token(client_id: str, client_secret: str) -> str:
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=data, headers={"Authorization": f"Basic {basic}"}
    )
    with urllib.request.urlopen(req) as r:
        return json.load(r)["access_token"]


def api_get(token: str, url: str):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"GET {url} -> HTTP {e.code}: {e.read().decode(errors='replace')}")


def download(url: str, path: str) -> None:
    with urllib.request.urlopen(url) as r, open(path, "wb") as f:
        f.write(r.read())


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)

    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise SystemExit("Set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET first.")

    user_id = parse_user_id(sys.argv[1])
    token = get_token(client_id, client_secret)

    out_dir = os.path.join("output", user_id)
    os.makedirs(out_dir, exist_ok=True)

    # Profile
    profile = api_get(token, f"{API}/users/{user_id}")
    images = profile.get("images") or []
    if images:
        download(images[0]["url"], os.path.join(out_dir, "profile.jpg"))

    # Playlists (paginated)
    playlists = []
    url = f"{API}/users/{user_id}/playlists?limit=50"
    while url:
        page = api_get(token, url)
        playlists.extend(page.get("items", []))
        url = page.get("next")

    cleaned = []
    for i, pl in enumerate(playlists):
        if not pl:
            continue
        cover = (pl.get("images") or [{}])[0].get("url")
        cover_file = None
        if cover:
            cover_file = f"cover_{i:03d}.jpg"
            download(cover, os.path.join(out_dir, cover_file))
        cleaned.append({
            "name": pl.get("name"),
            "description": pl.get("description"),
            "public": pl.get("public"),
            "track_count": (pl.get("tracks") or {}).get("total"),
            "url": (pl.get("external_urls") or {}).get("spotify"),
            "id": pl.get("id"),
            "cover_file": cover_file,
        })

    result = {
        "id": profile.get("id"),
        "display_name": profile.get("display_name"),
        "profile_url": (profile.get("external_urls") or {}).get("spotify"),
        "followers": (profile.get("followers") or {}).get("total"),
        "profile_image_url": images[0]["url"] if images else None,
        "playlist_count": len(cleaned),
        "playlists": cleaned,
    }
    with open(os.path.join(out_dir, "profile.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"Name: {result['display_name']}")
    print(f"Playlists: {len(cleaned)}")
    print(f"Saved to: {os.path.abspath(out_dir)}")


if __name__ == "__main__":
    main()
