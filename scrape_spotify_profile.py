"""
Scrape a public Spotify profile with a headless browser. No API key needed.

Saves to ./output/<user_id>/:
  profile.json   name, stats, public playlists (with descriptions), recently played artists
  *.jpg          profile photo, playlist covers, artist images

Setup (once):
    pip install playwright
    python -m playwright install chromium

Usage:
    python scrape_spotify_profile.py https://open.spotify.com/user/<USER_ID>
"""

import json
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

STAT_RE = re.compile(
    r"(\d+\s*(Public Playlists|Follower|Following|Takipçi|Takip Edilen|Herkese Açık)[^\n]*)",
    re.IGNORECASE,
)


def meta(page, prop: str):
    loc = page.locator(f'meta[property="{prop}"], meta[name="{prop}"]')
    return loc.first.get_attribute("content") if loc.count() else None


def download(url: str, path: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as r, open(path, "wb") as f:
        f.write(r.read())


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)

    profile_url = sys.argv[1].split("?")[0].rstrip("/")
    m = re.search(r"/user/([A-Za-z0-9]+)", profile_url)
    if not m:
        raise SystemExit("Not a Spotify user URL.")
    user_id = m.group(1)
    out_dir = os.path.join("output", user_id)
    os.makedirs(out_dir, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(profile_url, wait_until="networkidle")
        # Profile content loads late; wait for it, then scroll so lazy sections render
        try:
            page.wait_for_selector('a[href*="/playlist/"], a[href*="/artist/"]', timeout=20000)
        except Exception:
            pass
        for _ in range(6):
            page.mouse.wheel(0, 1500)
            page.wait_for_timeout(700)
        page.wait_for_timeout(1500)

        # Everything visible on the profile page in one pass
        data = page.evaluate("""() => {
            const img = e => (e.querySelector('img') || {}).src || null;
            const h1 = [...document.querySelectorAll('h1')].map(h => h.textContent.trim());
            const body = document.body.innerText;
            // Artist image sits in the card wrapper, next to the link, not inside it
            const artists = [...document.querySelectorAll('a[href*="/artist/"]')]
                .map(a => {
                    const card = a.closest('[data-encore-id="card"]') || a.parentElement;
                    const pic = card.querySelector('img[data-testid="card-image"]');
                    return {url: a.href.split('?')[0], name: a.textContent.trim(), image: pic ? pic.src : null};
                })
                .filter(a => a.name);
            const playlists = [...document.querySelectorAll('a[href*="/playlist/"]')]
                .map(a => ({url: a.href.split('?')[0], label: a.textContent.trim(), image: img(a)}));
            const avatar = [...document.querySelectorAll('img')].map(i => i.src)
                .find(s => s.includes('ab6775'));
            return {h1, body, artists, playlists, avatar};
        }""")

        stats = [m.group(1).strip() for m in STAT_RE.finditer(data["body"])]

        # Dedupe artists and playlists, drop Spotify-owned editorial playlists (37i9dQZF...)
        seen = set()
        artists = []
        for a in data["artists"]:
            if a["url"] in seen:
                continue
            seen.add(a["url"])
            artists.append(a)

        seen = set()
        playlist_urls = []
        for pl in data["playlists"]:
            if "/playlist/37i9dQZF" in pl["url"] or pl["url"] in seen:
                continue
            seen.add(pl["url"])
            playlist_urls.append(pl["url"])

        profile = {
            "user_id": user_id,
            "profile_url": profile_url,
            "name": (data["h1"][-1] if data["h1"] else None) or meta(page, "og:title"),
            "stats": stats,
            "image_url": data["avatar"] or meta(page, "og:image"),
            "playlists": [],
            "recently_played_artists": artists,
        }
        if profile["image_url"]:
            download(profile["image_url"], os.path.join(out_dir, "profile.jpg"))

        for i, a in enumerate(artists):
            if a["image"]:
                a["image_file"] = f"artist_{i:02d}.jpg"
                download(a["image"], os.path.join(out_dir, a["image_file"]))
            a.pop("image", None)

        for i, url in enumerate(playlist_urls):
            page.goto(url, wait_until="networkidle")
            page.wait_for_timeout(800)
            cover = meta(page, "og:image")
            cover_file = None
            if cover:
                cover_file = f"cover_{i:03d}.jpg"
                download(cover, os.path.join(out_dir, cover_file))
            profile["playlists"].append({
                "url": url,
                "name": meta(page, "og:title"),
                "description": meta(page, "og:description"),
                "cover_file": cover_file,
            })
            print(f"[playlist {i + 1}/{len(playlist_urls)}] {meta(page, 'og:title')}")

        browser.close()

    with open(os.path.join(out_dir, "profile.json"), "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)
    print(f"Saved: {os.path.abspath(out_dir)}")


if __name__ == "__main__":
    main()
