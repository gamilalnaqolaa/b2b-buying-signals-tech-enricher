from __future__ import annotations

import asyncio
from typing import Any

import httpx
from apify import Actor

from .signals import USER_AGENT, enrich_company_signals, normalize_url

PRIMARY_EVENT_NAME = "company-signals-enriched"


async def _collect_targets(actor_input: dict[str, Any]) -> list[tuple[str, dict[str, Any] | None]]:
    targets: list[tuple[str, dict[str, Any] | None]] = []
    seen: set[str] = set()

    for raw in actor_input.get("urls") or []:
        if not isinstance(raw, str) or not raw.strip():
            continue
        norm = normalize_url(raw).rstrip("/").lower()
        if norm and norm not in seen:
            seen.add(norm)
            targets.append((raw.strip(), None))

    dataset_id = (actor_input.get("inputDatasetId") or "").strip()
    url_field = (actor_input.get("datasetUrlField") or "website").strip()

    if dataset_id:
        dataset = await Actor.open_dataset(id=dataset_id)
        data = await dataset.get_data()
        for item in data.items:
            if not isinstance(item, dict):
                continue
            raw_url = item.get(url_field)
            if not isinstance(raw_url, str) or not raw_url.strip():
                continue
            norm = normalize_url(raw_url).rstrip("/").lower()
            if norm and norm not in seen:
                seen.add(norm)
                metadata = {k: item.get(k) for k in ("name", "title", "industry", "city") if item.get(k) is not None}
                targets.append((raw_url.strip(), metadata or None))

    return targets


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        check_careers = bool(actor_input.get("checkCareersPage", True))
        check_activity = bool(actor_input.get("checkChangelogOrBlog", True))
        max_concurrency = max(1, min(30, int(actor_input.get("maxConcurrency", 10))))
        timeout_s = float(max(4, min(30, int(actor_input.get("requestTimeoutSeconds", 12)))))

        targets = await _collect_targets(actor_input)
        if not targets:
            Actor.log.warning("No URLs provided in 'urls' or 'inputDatasetId'. Exiting.")
            return

        Actor.log.info("Starting B2B buying-signal enrichment for %d companies", len(targets))

        semaphore = asyncio.Semaphore(max_concurrency)
        budget_exhausted = asyncio.Event()
        pushed_count = 0

        async with httpx.AsyncClient(
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
            limits=httpx.Limits(max_connections=max_concurrency * 2, max_keepalive_connections=max_concurrency),
        ) as client:

            async def worker(raw_url: str, metadata: dict[str, Any] | None) -> None:
                nonlocal pushed_count
                if budget_exhausted.is_set():
                    return
                async with semaphore:
                    if budget_exhausted.is_set():
                        return
                    result = await enrich_company_signals(
                        client=client,
                        raw_url=raw_url,
                        check_careers=check_careers,
                        check_activity=check_activity,
                        timeout_s=timeout_s,
                        extra_metadata=metadata,
                    )
                    await Actor.push_data(result)
                    pushed_count += 1
                    try:
                        charge_result = await Actor.charge(event_name=PRIMARY_EVENT_NAME)
                        if charge_result and getattr(charge_result, "event_charge_limit_reached", False):
                            Actor.log.info("User spending limit reached; stopping cleanly.")
                            budget_exhausted.set()
                    except Exception as exc:
                        Actor.log.debug("PPE charge skipped for %s: %s", raw_url, exc)

            await asyncio.gather(*(worker(url, meta) for url, meta in targets))

        Actor.log.info("Enrichment complete. Pushed %d company signal records.", pushed_count)
