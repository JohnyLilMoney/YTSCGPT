import os
from functools import partial
from typing import Callable, Dict, Iterable, Optional

import requests
from dotenv import load_dotenv

from db import getKnownChannelIds
from queryvideos import queryChannelShorts

load_dotenv()
API_KEY = os.getenv("YT_API_KEY")

VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"

Discovered = Dict[str, Optional[str]]
Source = Callable[[], Discovered]

DEFAULT_CATEGORIES = (None, 1, 10, 15, 17, 20, 22, 23, 24)

def discover_from_charts(
    regions: Iterable[str] = ("US",),
    category_ids: Iterable[Optional[int]] = DEFAULT_CATEGORIES,
    pages: int = 2,
) -> Discovered:
    """Channels behind the mostPopular charts. 1 quota unit per page."""
    found: Discovered = {}
    for region in regions:
        for category in category_ids:
            token = None
            for _ in range(pages):
                resp = requests.get(
                    VIDEOS_URL,
                    params={
                        "part": "snippet",
                        "chart": "mostPopular",
                        "regionCode": region,
                        "videoCategoryId": category,  # None is dropped
                        "maxResults": 50,
                        "pageToken": token,
                        "key": API_KEY,
                    },
                    timeout=15,
                )
                if resp.status_code in (400, 404):
                    break
                resp.raise_for_status()
                data = resp.json()
                for item in data.get("items", []):
                    snip = item.get("snippet", {})
                    if snip.get("channelId"):
                        found[snip["channelId"]] = snip.get("channelTitle")
                token = data.get("nextPageToken")
                if not token:
                    break
    return found


def discover_from_ids(channel_ids: Iterable[str]) -> Discovered:
    """Seed list of channel ids you already know about. Costs 0 units."""
    return {cid: None for cid in channel_ids}

def _is_quota_error(e: requests.HTTPError) -> bool:
    return e.response is not None and e.response.status_code == 403

def scrape(
    sources: Optional[Iterable[Source]] = None,
    batches: int = 1,
    max_channels: int = 50,
) -> int:
    sources = list(sources) if sources else [discover_from_charts]
    known = getKnownChannelIds()

    candidates: Discovered = {}
    for source in sources:
        name = getattr(source, "__name__", None) or getattr(getattr(source, "func", None), "__name__", "source")
        try:
            found = source()
        except requests.HTTPError as e:
            print(f"Discovery failed ({name}): {e}")
            if _is_quota_error(e):
                print("Quota exhausted (or key rejected); stopping.")
                return 0
            continue
        for cid, cname in found.items():
            if cid not in known and cid not in candidates:
                candidates[cid] = cname

    todo = list(candidates.items())[:max_channels]
    print(f"{len(candidates)} unseen channels found, scraping {len(todo)}")

    total = 0
    for i, (cid, cname) in enumerate(todo, 1):
        try:
            result = queryChannelShorts(cid, batches=batches, channel_name=cname)
        except requests.HTTPError as e:
            print(f"[{i:03d}/{len(todo)}] {cid}: ERROR {e}")
            if _is_quota_error(e):
                print("Quota exhausted (or key rejected); stopping.")
                break
            continue
        total += result.added
        print(
            f"[{i:03d}/{len(todo)}] {cid}: {result.added} new / {result.fetched} fetched "
            f"(playlist {result.prefix or 'none found'})"
        )

    print(f"\n{total} new videos from {len(todo)} channels.")
    return total

if __name__ == "__main__":
    from db import DB_PATH, init_db

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if not os.path.exists(DB_PATH):
        init_db()

    scrape(
        sources=[
            partial(discover_from_charts, regions=("US",), pages=1),
        ],
        batches=1,
        max_channels=3,
    )
