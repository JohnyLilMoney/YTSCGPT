import os
from typing import Optional
import re
import requests
from db import addVideo

from dotenv import load_dotenv
load_dotenv()
API_KEY = os.getenv("YT_API_KEY")

from db import DB_PATH, init_db, saveCommentsAndTranscript, getUnprocessedVideos
if not os.path.exists(DB_PATH):
    print(f"Database file '{DB_PATH}' niet gevonden. Wordt aangemaakt...")
    init_db()
else:
    print(f"Database file '{DB_PATH}' gevonden.")

import re
import requests
from datetime import datetime, timedelta, timezone

import re
import requests

def parse_duration_seconds(duration_str):
    match = re.fullmatch(
        r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",
        duration_str
    )

    if not match:
        return 0

    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)

    return hours * 3600 + minutes * 60 + seconds

def has_shorts_tag(item):
    snippet = item.get("snippet", {})

    tags = snippet.get("tags", [])

    for tag in tags:
        if tag.lower().strip().lstrip("#") == "shorts":
            return True

    text = (
        snippet.get("title", "") + " " +
        snippet.get("description", "")
    )

    return bool(re.search(r"#shorts\b", text, re.IGNORECASE))

def chartsList(
    category_id: Optional[int] = None,
    region="US",
    max_results=50,
    max_seconds=180,
    published_after: Optional[str] = None,
    published_before: Optional[str] = None,
):
    params = {
        "part": "snippet,contentDetails,statistics",
        "chart": "mostPopular",
        "regionCode": region,
        "maxResults": max_results,
        "key": API_KEY,
    }

    if category_id is not None:
        params["videoCategoryId"] = category_id

    if published_after:
        params["publishedAfter"] = published_after
    else:
        print("No 'published_after' parameter provided. Repeated calls can return the same videos.")
    if published_before:
        params["publishedBefore"] = published_before
    else:
        print("No 'published_before' parameter provided. Repeated calls can return the same videos.")

    resp = requests.get("https://www.googleapis.com/youtube/v3/videos", params=params, timeout=15)
    resp.raise_for_status()

    data = resp.json()

    shorts = []
    for item in data.get("items", []):
        duration_iso = item.get("contentDetails", {}).get("duration", "")
        duration = parse_duration_seconds(duration_iso)

        if duration == 0 or duration > max_seconds:
            continue
        if has_shorts_tag(item):
            shorts.append(item)

    return shorts

if __name__ == "__main__":
    shorts = chartsList(region="US", max_results=50)
    print(f"Got {len(shorts)} likely Shorts out of 50 candidates\n")
    for short in shorts:
        video_id = short.get("id")
        title = short.get("snippet", {}).get("title", "")
        print(f"Video ID: {video_id}, Title: {title}")
        addVideo(video_id, title, description=short.get("snippet", {}).get("description", ""), author=short.get("snippet", {}).get("channelTitle", ""))
