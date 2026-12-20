import asyncio
import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import cover

log = logging.getLogger("bsplay.generator")

DIFF_NAMES = {1: "Easy", 3: "Normal", 5: "Hard", 7: "Expert", 9: "ExpertPlus"}
ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def _song_entry(lb: dict) -> dict:
    diff = lb.get("difficulty") or {}
    raw = diff.get("difficultyRaw") or ""
    if raw.count("_") >= 2:
        name = raw.split("_")[1]
    else:
        name = DIFF_NAMES.get(diff.get("difficulty"), "Expert")
    song_hash = (lb.get("songHash") or "").upper()
    return {
        "songName": lb.get("songName") or "",
        "levelAuthorName": lb.get("levelAuthorName") or "",
        "hash": song_hash,
        "levelid": f"custom_level_{song_hash}",
        "difficulties": [{"characteristic": "Standard", "name": name}],
    }


def _stars(lb: dict) -> float:
    try:
        return float(lb.get("stars") or 0)
    except (TypeError, ValueError):
        return 0.0


def _sort_key(lb: dict) -> tuple:
    return (_stars(lb), (lb.get("songName") or "").lower(), lb.get("id") or 0)


async def _publish_playlist(
    *,
    uploader,
    filename: str,
    title: str,
    entries: list,
    make_image,
) -> dict:
    image_uri = await asyncio.to_thread(make_image)
    payload = {
        "customData": {"syncURL": uploader.url(filename)},
        "playlistTitle": title,
        "playlistAuthor": "",
        "songs": entries,
        "image": image_uri,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    await uploader.upload(filename, data)
    return {"title": title, "songs": len(entries), "bytes": len(data), "url": uploader.url(filename)}


async def run_generation(settings, uploader, progress=None, realm="both", cached=False):
    from .scoresaber import ScoreSaberClient

    font_path = await asyncio.to_thread(cover.ensure_font, ASSETS_DIR)
    templates = os.path.join(ASSETS_DIR, "templates")
    result = {"playlists": [], "skipped": []}
    directory = Path(os.getenv("PLAYLIST_DATA_DIR", "out/cache"))
    directory.mkdir(parents=True, exist_ok=True)
    realms = [
        ("main", int(os.getenv("MAIN_REALM_ID", "1")), "Main", ""),
        ("ppv3", int(os.getenv("PPV3_REALM_ID", "2")), "PPv3", "ppv3_"),
    ]
    client = ScoreSaberClient(settings)
    try:
        for key, realm_id, display, prefix in realms:
            if realm not in ("both", key):
                continue
            path = directory / f"ranked-v2-{realm_id}.json"
            if cached:
                leaderboards = json.loads(path.read_text(encoding="utf8"))
            else:
                leaderboards = await client.fetch_ranked(realm_id, progress)
                with NamedTemporaryFile("w", dir=directory, encoding="utf8", delete=False) as tmp:
                    json.dump(leaderboards, tmp, ensure_ascii=False)
                os.replace(tmp.name, path)
            await publish_realm(settings, uploader, progress, leaderboards, display, prefix,
                                templates, font_path, result)
    finally:
        await client.aclose()
    return result


async def publish_realm(settings, uploader, progress, leaderboards, display, prefix,
                        templates, font_path, result):
    for star in range(0, settings.max_star + 1):
        label = f"{display} ranked ★{star}"
        buckets = [lb for lb in leaderboards if int(_stars(lb)) == star]
        if not buckets:
            result["skipped"].append({"title": f"Scoresaber {display} Ranked {star:02d} Star", "reason": "해당 별 구간에 랭크맵 없음"})
            log.info("skip star %s (no maps)", star)
            continue
        buckets.sort(key=_sort_key, reverse=settings.sort_desc)
        entries = [_song_entry(lb) for lb in buckets]
        if progress:
            progress(f"{label}: 정렬·커버·업로드 중 ({len(entries)}맵)")
        item = await _publish_playlist(
            uploader=uploader,
            filename=f"{prefix}ranked_star_{star:02d}.bplist",
            title=f"Scoresaber {display} Ranked {star:02d} Star",
            entries=entries,
            make_image=lambda star=star: cover.number_cover_data_uri(templates, star, font_path),
        )
        result["playlists"].append(item)
        log.info("uploaded %s (%s songs)", item["title"], item["songs"])
