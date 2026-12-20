import asyncio
import logging

import httpx

log = logging.getLogger("bsplay.scoresaber")

RETRY_STATUS = {429, 500, 502, 503, 504}


class ScoreSaberClient:
    def __init__(self, settings) -> None:
        self.settings = settings
        self._client = httpx.AsyncClient(
            base_url=settings.scoresaber_api_base,
            headers={"User-Agent": settings.user_agent},
            timeout=settings.request_timeout,
            follow_redirects=True,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict) -> dict:
        last_error = None
        for attempt in range(self.settings.max_retries + 1):
            await asyncio.sleep(max(0.25, self.settings.request_delay))
            try:
                resp = await self._client.get(path, params=params)
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code in RETRY_STATUS:
                    last_error = f"HTTP {resp.status_code}"
                else:
                    resp.raise_for_status()
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = str(exc)
            wait = min(2 ** attempt, 30)
            log.warning("retry %s %s (attempt %s) in %ss: %s", path, params, attempt + 1, wait, last_error)
            await asyncio.sleep(wait)
        raise RuntimeError(f"ScoreSaber 요청 실패 ({path}): {last_error}")

    async def fetch_ranked(self, realm_id, progress=None):
        rows = {}
        page = 1
        total = None
        while True:
            data = await self._get("/v2/leaderboards", {
                "realmId": realm_id, "status": "RANKED", "limit": 100,
                "page": page, "sortBy": "createdAt", "sortDirection": "desc",
            })
            meta = data["metadata"]
            if total is None:
                total = meta["totalItems"]
            if not data["data"] or meta["page"] != page or meta["totalItems"] != total:
                raise ValueError("Incomplete or changing leaderboard snapshot")
            for item in data["data"]:
                realm = item["realm"]
                if realm["realmId"] != realm_id or realm["leaderboardStatus"] != "RANKED":
                    raise ValueError("Unexpected realm or status")
                song = item["map"]
                diff = item["difficulty"]
                rows[item["id"]] = {
                    "id": item["id"], "songHash": song["hash"],
                    "songName": song["songName"], "levelAuthorName": song["levelAuthorName"],
                    "stars": float(realm["stars"]),
                    "difficulty": {"difficulty": diff["difficulty"], "difficultyRaw": diff["rawDifficulty"],
                                   "gameMode": diff["gameMode"]},
                }
            if progress:
                progress(f"Realm {realm_id} {page}/{meta['totalPages']} ({len(rows)}/{total})")
            if page >= meta["totalPages"]:
                break
            page += 1
        if len(rows) != total:
            raise ValueError("Missing or duplicate leaderboards")
        return list(rows.values())
