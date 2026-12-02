COMMENTS_PER_VIDEO = 10
DELAY_RANGE = (1, 3)

import os
import random
import time

import requests
from dotenv import load_dotenv
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)

load_dotenv()
API_KEY = os.getenv("YT_API_KEY")

from db import DB_PATH, init_db, saveCommentsAndTranscript, getUnprocessedVideos, markProcessed

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
if not os.path.exists(DB_PATH):
    print(f"Database file '{DB_PATH}' niet gevonden. Wordt aangemaakt...")
    init_db()
else:
    print(f"Database file '{DB_PATH}' gevonden.")

PERMANENT_TRANSCRIPT_ERRORS = (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable)


def makeApi():
    user, password = os.getenv("WEBSHARE_USER"), os.getenv("WEBSHARE_PASS")
    if user and password:
        from youtube_transcript_api.proxies import WebshareProxyConfig
        return YouTubeTranscriptApi(
            proxy_config=WebshareProxyConfig(proxy_username=user, proxy_password=password)
        )
    proxy = os.getenv("TRANSCRIPT_PROXY_URL")
    if proxy:
        from youtube_transcript_api.proxies import GenericProxyConfig
        return YouTubeTranscriptApi(
            proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy)
        )
    return YouTubeTranscriptApi()


def getTranscript(api, video_id):
    transcripts = list(api.list(video_id))  # request 1
    if not transcripts:
        return ""
    chosen = (
        next((t for t in transcripts if not t.is_generated), None)
        or next((t for t in transcripts if t.language_code.startswith("en")), None)
        or transcripts[0]
    )
    fetched = chosen.fetch()  # request 2
    return "\n".join(f"{s.start}: {s.text}" for s in fetched)


def getComments(video_id, amount):
    url = "https://www.googleapis.com/youtube/v3/commentThreads"
    params = {
        "part": "snippet",
        "videoId": video_id,
        "key": API_KEY,
        "maxResults": amount,
        "order": "relevance",
        "textFormat": "plainText",
    }

    response = requests.get(url, params=params, timeout=10)
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError:
        if response.status_code == 403:
            reason = response.json().get("error", {}).get("errors", [{}])[0].get("reason")
            if reason == "commentsDisabled":
                return []
        raise

    comments = []
    for item in response.json().get("items", []):
        c = item["snippet"]["topLevelComment"]["snippet"]
        comments.append({
            "author": c["authorDisplayName"],
            "text": c["textDisplay"],
            "likes": c["likeCount"],
            "published_at": c["publishedAt"],
        })
    return comments


def processVideo(api, video_id, comment_amount):
    """Returns (message, made_transcript_request)."""
    comments = getComments(video_id, min(comment_amount, 100))
    if not comments:
        markProcessed(video_id)
        return f"{video_id}: no comments, skipped", False

    try:
        transcript = getTranscript(api, video_id)
    except PERMANENT_TRANSCRIPT_ERRORS as e:
        markProcessed(video_id)
        return f"{video_id}: no transcript ({type(e).__name__}), skipped", True

    if not transcript:
        markProcessed(video_id)
        return f"{video_id}: empty transcript, skipped", True

    return saveCommentsAndTranscript(video_id, transcript, comments), True


if __name__ == "__main__":
    api = makeApi()
    queue = getUnprocessedVideos()
    print(f"{len(queue)} videos to process")

    for i, video_id in enumerate(queue, 1):
        tag = f"[{i}/{len(queue)}]"
        try:
            message, hit_transcript = processVideo(api, video_id, COMMENTS_PER_VIDEO)
        except RequestBlocked:
            print(f"{tag} YouTube is blocking this IP. Stopping; rerun later or use a proxy.")
            break
        except requests.exceptions.HTTPError as e:
            print(f"{tag} {video_id}: API error {e}")
            if e.response is not None and e.response.status_code == 403:
                print("Likely out of API quota; stopping.")
                break
            continue
        except (CouldNotRetrieveTranscript, requests.exceptions.RequestException) as e:
            print(f"{tag} {video_id}: temporary error ({type(e).__name__}), retried next run")
            continue

        print(f"{tag} {message}")
        if hit_transcript:
            time.sleep(random.uniform(*DELAY_RANGE))
