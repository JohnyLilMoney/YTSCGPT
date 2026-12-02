import os
from flask import g
import sqlite3
import json
from werkzeug.security import check_password_hash

DB_PATH = "data/db/test.db"
JSON_PATH = "data/json/test.jsonl"
SCHEMA_PATH = "schema.sql"
CONTENT_PATH = os.path.join(os.path.dirname(__file__), 'static', 'content')

def init_db():
    db = sqlite3.connect(DB_PATH) 
    
    schema_path = os.path.join(os.path.dirname(__file__), SCHEMA_PATH)
    with open(schema_path, mode='r') as f:
        db.cursor().executescript(f.read())
        
    db.commit()
    db.close()

def saveCommentsAndTranscript(video_id, transcript, comments):
    with sqlite3.connect(DB_PATH) as db:
        try:
            row = db.execute(
                "SELECT title, author, description FROM videos WHERE id = ?",
                (video_id,)
            ).fetchone()

            if row is None:
                print(f"WARNING: no video row with id={video_id}")
                return None
            title, author, description = row

            db.execute(
                "UPDATE videos SET processed = 1 WHERE id = ?",
                (video_id,)
            )

            for comment in comments:
                db.execute(
                    "INSERT INTO comments (string, video_id) VALUES (?, ?)",
                    (comment["text"], video_id)
                )

            try:
                with open(JSON_PATH, "a", encoding="utf-8") as f:
                    for comment in comments:
                        record = {
                            "author": author, 
                            "title": title,
                            "description": description, 
                            "transcript": transcript, 
                            "comment": comment
                        }
                        f.write(json.dumps(record, ensure_ascii=False) + "\n")
            except (OSError, TypeError, ValueError) as e:
                db.rollback()
                return f"JSON write failed for {video_id}: {e}"

            db.commit()
            return "Success for ID " + video_id

        except sqlite3.Error as e:
            db.rollback()
            return f'Failed to save transcript/comments to db. Video ID: {video_id}, Error: {e}'
        
def getUnprocessedVideos():
    db = sqlite3.connect(DB_PATH)
    cursor = db.cursor()
    cursor.execute("SELECT id FROM videos WHERE processed = 0")
    unprocessed_videos = [row[0] for row in cursor.fetchall()]
    db.close()
    return unprocessed_videos

def addVideo(video_id, title, description, author):
    with sqlite3.connect(DB_PATH) as db:
        try:
            db.execute(
                "INSERT INTO videos (id, title, description, author) VALUES (?, ?, ?, ?)",
                (video_id, title, description, author)
            )
            db.commit()
            return f"Video {video_id} added successfully."
        except sqlite3.IntegrityError:
            return f"Video {video_id} already exists in the database."
        except sqlite3.Error as e:
            db.rollback()
            return f"Failed to add video {video_id}: {e}"

def removeVideo(video_id):
    with sqlite3.connect(DB_PATH) as db:
        try:
            db.execute("DELETE FROM videos WHERE id = ?", (video_id,))
            db.commit()
            return f"Video {video_id} and its comments removed successfully."
        except sqlite3.Error as e:
            db.rollback()
            return f"Failed to remove video {video_id}: {e}"
