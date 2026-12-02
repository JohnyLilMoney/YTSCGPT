PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY NOT NULL,
    processed BOOLEAN NOT NULL DEFAULT 0,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    channel TEXT NOT NULL,
    FOREIGN KEY (channel) REFERENCES channels (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS comments (
    string TEXT NOT NULL,
    video_id TEXT NOT NULL,
    PRIMARY KEY (string, video_id),
    FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS channels (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);