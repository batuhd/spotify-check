# spotify-check

Public Spotify profile scraper. Saves name, photo, stats, public playlists and recently played artists.

## Setup

```powershell
pip install playwright
python -m playwright install chromium
```

## Usage

```powershell
python scrape_spotify_profile.py https://open.spotify.com/user/<USER_ID>
```

Output goes to `output/<USER_ID>/` (`profile.json` + images). `output/` is git-ignored.

## Notes

- Scrapes the public web page. No API key needed.
- Not affiliated with Spotify. Spotify's terms may restrict scraping.
- `spotify_profile.py` is an older Web API version that needs `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`.
