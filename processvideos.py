COMMENTS_PER_VIDEO = 10

import os
import requests
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled

from dotenv import load_dotenv
load_dotenv()
API_KEY = os.getenv("YT_API_KEY")

from db import DB_PATH, init_db, saveCommentsAndTranscript, getUnprocessedVideos, removeVideo
if not os.path.exists(DB_PATH):
    print(f"Database file '{DB_PATH}' niet gevonden. Wordt aangemaakt...")
    init_db()
else:
    print(f"Database file '{DB_PATH}' gevonden.")

def getTranscript(video_id):
    api = YouTubeTranscriptApi()

    try:
        transcript_list = api.list(video_id)
        transcript_obj = next(
            t for t in transcript_list if not t.is_generated
        )
    except TranscriptsDisabled:
        return ""
    except StopIteration:
        try:
            transcript_obj = next(
                t for t in transcript_list if t.language_code.startswith('en')
            )
        except StopIteration:
            transcript_obj = next(iter(transcript_list))

    transcript = transcript_obj.fetch()

    return "\n".join(
        f"{snippet.start}: {snippet.text}"
        for snippet in transcript
    )

def getComments(video_id, amount):
    url = "https://www.googleapis.com/youtube/v3/commentThreads"

    params = {
        "part": "snippet",
        "videoId": video_id,
        "key": API_KEY,
        "maxResults": amount,
        "order": "relevance",
        "textFormat": "plainText"
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()

        data = response.json()

        comments = []

        for item in data.get("items", []):
            comment = item["snippet"]["topLevelComment"]["snippet"]

            comments.append({
                "author": comment["authorDisplayName"],
                "text": comment["textDisplay"],
                "likes": comment["likeCount"],
                "published_at": comment["publishedAt"]
            })

        return comments

    except requests.exceptions.HTTPError as e:
        if response.status_code == 403:
            error_reason = response.json().get("error", {}).get(
                "errors", [{}]
            )[0].get("reason")

            if error_reason == "commentsDisabled":
                return []

        raise

    except requests.exceptions.RequestException:
        raise

def processVideo(video_id, comment_amount):
    if not video_id:
        removeVideo(video_id)  
        return "Video ID is required."
    if comment_amount <= 0:
        removeVideo(video_id)  
        return "Comment amount must be greater than 0."    

    transcript = getTranscript(video_id)
    if not transcript:
        return f"No transcript found for video ID: {video_id}"
    
    comments = getComments(video_id, min(comment_amount, 100))
    if not comments:
        return f"No comments found for video ID: {video_id}"

    return saveCommentsAndTranscript(video_id, transcript, comments)

if __name__ == "__main__":
    for video_id in getUnprocessedVideos():
        print(processVideo(video_id, COMMENTS_PER_VIDEO))
