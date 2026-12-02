from datetime import datetime, timedelta, timezone
from typing import Optional

from queryvideos import chartsList
from db import addVideo

def scrape(
    start: datetime,
    end: datetime,
    interval_minutes: int = 10,
    region: str = "US",
    max_results: int = 50,
    category_id: Optional[int] = None,
) -> int:
    if end <= start:
        raise ValueError("end must be after start")

    interval = timedelta(minutes=interval_minutes)
    seen = set()
    added = 0
    window = 0
    current = start

    while current < end:
        window_end = min(current + interval, end)
        window     += 1

        pa = current.strftime("%Y-%m-%dT%H:%M:%SZ")
        pb = window_end.strftime("%Y-%m-%dT%H:%M:%SZ")

        print(f"[{window:03d}] {current:%H:%M}→{window_end:%H:%M}", end="  ", flush=True)

        try:
            shorts = chartsList(
                category_id = category_id,
                region = region,
                max_results = max_results,
                published_after = pa,
                published_before = pb,
            )
        except Exception as e:
            print(f"ERROR  {e}")
            current = window_end
            continue

        fresh  = [s for s in shorts if s["id"] not in seen]
        seen.update(s["id"] for s in fresh)

        for item in fresh:
            vid   = item["id"]
            snip  = item.get("snippet", {})
            addVideo(
                vid,
                snip.get("title", ""),
                description=snip.get("description", ""),
                author=snip.get("channelTitle", ""),
            )
            added += 1

        print(f"{len(shorts)} candidates, {len(fresh)} new")
        current = window_end

    print(f"\n✓ {added} new videos from {len(seen)} candidates.")
    return added

if __name__ == "__main__":
    scrape(
        start            = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
        end              = datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc),
        interval_minutes = 10,
    )
