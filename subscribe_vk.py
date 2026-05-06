from __future__ import annotations

import argparse
import os
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv


API_URL = "https://api.vk.com/method"
DEFAULT_API_VERSION = "5.199"
VK_TOKEN="vk1.a.cBmiyMKw5RcibIe8stCDS8tysJ5viZ-SXkg7pZcFO2tnsBuokauo8rfzjKj0OCBbSsXbnpT0uSSj-8N6d1QLN4si-vu1fEoNqQm0bZpIRjUv_0Ecb1sWggPkAez3tbVun25ZBzADco_DvVMbRje6qlyR-CZn2uCIlhVygGYX6As7XHbgw3WnqEz5v6dw__Mlc1UlgQ8tYPTBz3kfYrMGig"



@dataclass
class VkApiError(Exception):
    error_code: int | None
    error_msg: str

    def __str__(self) -> str:
        return f"VK API error {self.error_code}: {self.error_msg}"


class RateLimiter:
    def __init__(self, rps: float) -> None:
        self.min_interval = 1.0 / max(0.05, rps)
        self._last_request_ts = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        wait_for = self._last_request_ts + self.min_interval - now
        if wait_for > 0:
            time.sleep(wait_for)
        self._last_request_ts = time.monotonic()


class VKClient:
    def __init__(self, token: str, api_version: str, rps: float, timeout_sec: int) -> None:
        self.token = token
        self.api_version = api_version
        self.timeout_sec = timeout_sec
        self.limiter = RateLimiter(rps)
        self.session = requests.Session()

    def method(self, method_name: str, params: dict[str, Any]) -> Any:
        self.limiter.wait()
        payload = {
            **params,
            "access_token": self.token,
            "v": self.api_version,
        }
        resp = self.session.post(f"{API_URL}/{method_name}", data=payload, timeout=self.timeout_sec)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            err = data["error"] or {}
            raise VkApiError(error_code=err.get("error_code"), error_msg=err.get("error_msg", "Unknown VK API error"))
        return data.get("response")

    def close(self) -> None:
        self.session.close()


def read_owner_ids(path: Path) -> list[int]:
    out: list[int] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        try:
            out.append(int(s))
        except ValueError:
            continue

    seen: set[int] = set()
    uniq: list[int] = []
    for owner_id in out:
        if owner_id in seen:
            continue
        seen.add(owner_id)
        uniq.append(owner_id)
    return uniq


def clean_text(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) > limit:
        return text[:limit].rstrip() + "..."
    return text


def post_date(post: dict[str, Any]) -> str:
    ts = int(post.get("date") or 0)
    if ts <= 0:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().isoformat(timespec="seconds")


def chunked[T](items: list[T], size: int) -> list[list[T]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def join_groups(
    vk: VKClient,
    owner_ids: list[int],
    *,
    join_limit: int,
    sleep_min: float,
    sleep_max: float,
) -> None:
    group_ids = [abs(x) for x in owner_ids if x < 0]
    if join_limit > 0:
        group_ids = group_ids[:join_limit]

    for idx, group_id in enumerate(group_ids, start=1):
        try:
            vk.method("groups.join", {"group_id": group_id})
            print(f"REQUEST groups.join {idx}/{len(group_ids)} group_id={group_id} status=ok", flush=True)
        except VkApiError as exc:
            print(
                f"REQUEST groups.join {idx}/{len(group_ids)} group_id={group_id} status=error code={exc.error_code}",
                flush=True,
            )
            if exc.error_code in {6, 9, 14}:
                time.sleep(max(60.0, sleep_max * 2))
        except Exception as exc:
            print(f"REQUEST groups.join {idx}/{len(group_ids)} group_id={group_id} status=error err={exc!r}", flush=True)

        if idx < len(group_ids):
            time.sleep(random.uniform(sleep_min, sleep_max))


def collect_newsfeed_loop(
    vk: VKClient,
    owner_ids: list[int],
    *,
    feed_only: bool,
    source_chunk_size: int,
    poll_sleep_min: float,
    poll_sleep_max: float,
    bootstrap_only: bool,
) -> None:
    target_sources = {x for x in owner_ids if x < 0}
    seen: set[tuple[int, int]] = set()
    source_chunks = [[]] if feed_only else chunked(sorted(target_sources), max(1, source_chunk_size))

    while True:
        total_items = 0
        for idx, sources in enumerate(source_chunks, start=1):
            source_ids = ",".join(str(x) for x in sources)
            params = {
                "filters": "post",
                "count": 100,
            }
            if not feed_only:
                params["source_ids"] = source_ids
            try:
                resp = vk.method("newsfeed.get", params)
                items = resp.get("items", []) if isinstance(resp, dict) else []
                groups = resp.get("groups", []) if isinstance(resp, dict) else []
                names = {-int(g["id"]): str(g.get("name") or -int(g["id"])) for g in groups if isinstance(g, dict) and g.get("id")}
                total_items += len(items)
                if feed_only:
                    print(f"REQUEST newsfeed.get feed_only=1 items={len(items)}", flush=True)
                else:
                    print(f"REQUEST newsfeed.get chunk={idx}/{len(source_chunks)} sources={len(sources)} items={len(items)}", flush=True)
            except VkApiError as exc:
                if feed_only:
                    print(f"REQUEST newsfeed.get feed_only=1 status=error code={exc.error_code}", flush=True)
                else:
                    print(f"REQUEST newsfeed.get chunk={idx}/{len(source_chunks)} status=error code={exc.error_code}", flush=True)
                if exc.error_code in {6, 9}:
                    time.sleep(60)
                continue
            except Exception as exc:
                if feed_only:
                    print(f"REQUEST newsfeed.get feed_only=1 status=error err={exc!r}", flush=True)
                else:
                    print(f"REQUEST newsfeed.get chunk={idx}/{len(source_chunks)} status=error err={exc!r}", flush=True)
                continue

            new_rows: list[tuple[int, int, dict[str, Any]]] = []
            for post in items:
                if not isinstance(post, dict):
                    continue
                source_id = int(post.get("source_id") or 0)
                post_id = int(post.get("post_id") or post.get("id") or 0)
                if post_id <= 0:
                    continue
                if not feed_only and source_id not in target_sources:
                    continue
                key = (source_id, post_id)
                if key in seen:
                    continue
                seen.add(key)
                new_rows.append((source_id, post_id, post))

            if bootstrap_only:
                continue

            new_rows.sort(key=lambda x: int(x[2].get("date") or 0))
            for source_id, post_id, post in new_rows:
                url = f"https://vk.com/wall{source_id}_{post_id}"
                print(f"{post_date(post)} - {url} - {clean_text(str(post.get('text') or ''), limit=50)}", flush=True)

        bootstrap_only = False
        time.sleep(random.uniform(poll_sleep_min, poll_sleep_max))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Local VK experiment: join groups from authors.txt and collect posts from newsfeed.")
    p.add_argument("--authors-file", default=str(Path(__file__).with_name("authors.txt")))
    p.add_argument("--skip-join", action="store_true", help="do not call groups.join, only collect newsfeed")
    p.add_argument("--feed-only", action="store_true", help="read account newsfeed without authors.txt/source_ids filtering")
    p.add_argument("--join-limit", type=int, default=0, help="max groups to join; 0 = all from file")
    p.add_argument("--join-sleep-min", type=float, default=35.0)
    p.add_argument("--join-sleep-max", type=float, default=45.0)
    p.add_argument("--rps", type=float, default=0.5)
    p.add_argument("--timeout-sec", type=int, default=30)
    p.add_argument("--source-chunk-size", type=int, default=100)
    p.add_argument("--poll-sleep-min", type=float, default=45.0)
    p.add_argument("--poll-sleep-max", type=float, default=75.0)
    p.add_argument("--emit-existing", action="store_true", help="print first newsfeed batch too")
    return p.parse_args()


def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    args = parse_args()

    # token = (os.getenv("VK_TOKEN") or "").strip()
    token = VK_TOKEN
    if not token:
        raise RuntimeError("VK_TOKEN is not set in vk/.env")

    owner_ids = [] if args.feed_only else read_owner_ids(Path(args.authors_file))
    if not args.feed_only and not owner_ids:
        raise RuntimeError(f"No owner_id found in {args.authors_file}")

    vk = VKClient(
        token=token,
        api_version=(os.getenv("VK_API_VERSION") or DEFAULT_API_VERSION).strip(),
        rps=args.rps,
        timeout_sec=args.timeout_sec,
    )
    try:
        if not args.feed_only and not args.skip_join:
            join_groups(
                vk,
                owner_ids,
                join_limit=args.join_limit,
                sleep_min=args.join_sleep_min,
                sleep_max=args.join_sleep_max,
            )
        collect_newsfeed_loop(
            vk,
            owner_ids,
            feed_only=args.feed_only,
            source_chunk_size=args.source_chunk_size,
            poll_sleep_min=args.poll_sleep_min,
            poll_sleep_max=args.poll_sleep_max,
            bootstrap_only=not args.emit_existing,
        )
    except KeyboardInterrupt:
        pass
    finally:
        vk.close()


if __name__ == "__main__":
    main()

