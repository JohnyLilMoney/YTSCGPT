import os
from typing import NamedTuple, Optional

import requests
from dotenv import load_dotenv

from db import addChannel, addVideo

load_dotenv()
API_KEY = os.getenv("YT_API_KEY")

PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
PAGE_SIZE = 50

DEFAULT_PLAYLIST_PREFIXES = ("UUPS", "UUSH")


def get_playlist_prefixes() -> tuple:
    raw = os.getenv("YT_SHORTS_PLAYLIST_PREFIXES")
    if raw:
        return tuple(p.strip() for p in raw.split(",") if p.strip())
    return DEFAULT_PLAYLIST_PREFIXES


def shorts_playlist_id(channel_id: str, prefix: str) -> str:
    if not channel_id.startswith("UC"):
        raise ValueError(f"Not a channel id (expected UC...): {channel_id}")
    return prefix + channel_id[2:]


class ChannelResult(NamedTuple):
    fetched: int
    added: int
    prefix: Optional[str]


def _list_playlist(playlist_id: str, batches: int) -> list:
    items, token = [], None
    for _ in range(batches):
        resp = requests.get(
            PLAYLIST_ITEMS_URL,
            params={
                "part": "snippet",
                "playlistId": playlist_id,
                "maxResults": PAGE_SIZE,
                "pageToken": token,
                "key": API_KEY,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()

        for entry in data.get("items", []):
            snip = entry.get("snippet", {})
            video_id = snip.get("resourceId", {}).get("videoId")
            title = snip.get("title", "")
            if not video_id or title in ("Private video", "Deleted video"):
                continue
            items.append({
                "id": video_id,
                "title": title,
                "description": snip.get("description", ""),
                "channel_name": snip.get("videoOwnerChannelTitle", ""),
            })

        token = data.get("nextPageToken")
        if not token:
            break
    return items


def fetch_channel_shorts(channel_id: str, batches: int = 1, prefixes: Optional[tuple] = None):
    for prefix in (prefixes or get_playlist_prefixes()):
        try:
            items = _list_playlist(shorts_playlist_id(channel_id, prefix), batches)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                continue
            raise
        if items:
            return items, prefix
    return [], None

def queryChannelShorts(
    channel_id: str,
    batches: int = 1,
    channel_name: Optional[str] = None,
) -> ChannelResult:
    if batches < 1:
        raise ValueError("batches must be >= 1")

    items, prefix = fetch_channel_shorts(channel_id, batches)

    name = (
        channel_name
        or next((i["channel_name"] for i in items if i["channel_name"]), None)
        or channel_id
    )
    addChannel(channel_id, name)

    added = 0
    for item in items:
        result = addVideo(item["id"], item["title"], item["description"], channel_id)
        if result.endswith("added successfully."):  # matches db.addVideo's return text
            added += 1

    return ChannelResult(fetched=len(items), added=added, prefix=prefix)

if __name__ == "__main__":
    import sys
    from db import DB_PATH, init_db

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if not os.path.exists(DB_PATH):
        init_db()

    channel = sys.argv[1] if len(sys.argv) > 1 else "UCX6OQ3DkcsbYNE6H8uQQuVA"
    n_batches = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    print(queryChannelShorts(channel, batches=n_batches))
