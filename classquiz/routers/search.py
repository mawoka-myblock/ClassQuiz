# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import asyncio
from typing import Any
from uuid import UUID

import pydantic
from fastapi import APIRouter, HTTPException
from meilisearch.errors import MeilisearchApiError

from classquiz.config import meilisearch, settings, LOGGER
from classquiz.helpers import meilisearch_init, meilisearch_apply_settings, MEILISEARCH_SORTABLE_ATTRIBUTES

settings = settings()

router = APIRouter()


class Hit(pydantic.BaseModel):
    id: UUID
    title: str
    description: str
    user: str
    imported_from_kahoot: bool | None
    languages: list[str] | None = None
    formatted: Hit | None = pydantic.Field(None, alias="_formatted")


class SearchResponse(pydantic.BaseModel):
    hits: list[Hit] | list[None]
    # nbHits: int
    # exhaustiveNbHits: bool
    query: str
    limit: int
    offset: int
    processingTimeMs: int


class SearchData(pydantic.BaseModel):
    q: str
    offset: int | None = 0
    limit: int | None = 20
    filter: str | None = None
    facetsDistribution: list[str] | None = None
    attributesToRetrieve: list[str] | None = ["*"]
    attributesToCrop: list[str] | None = None
    cropLength: int | None = 200
    attributesToHighlight: list[str] | None = None
    sort: list[str] | None = None


# Only one request at a time checks and repairs the index settings.
_settings_repair_lock = asyncio.Lock()


async def _restore_sort_settings() -> bool:
    """
    Meilisearch creates a missing index by itself when documents are added to it, but without the settings,
    so sorting by created_at (the explore page) fails. Returns True if the settings were missing and set again.
    """
    async with _settings_repair_lock:
        sortable = meilisearch.index(settings.meilisearch_index).get_sortable_attributes()
        if all(attribute in sortable for attribute in MEILISEARCH_SORTABLE_ATTRIBUTES):
            # The sort itself is invalid, or another request has just set the settings.
            return False
        LOGGER.warning("Sortable attributes of the MeiliSearch index are missing, setting them again")
        task = meilisearch_apply_settings()
        for _ in range(30):
            await asyncio.sleep(0.1)
            if meilisearch.get_task(task.task_uid).status not in ("enqueued", "processing"):
                break
        return True


def _search(query: str, params: dict) -> dict[str, Any]:
    index = meilisearch.get_index(settings.meilisearch_index)
    return index.search(query, params)


async def _perform_search(query: str, params: dict) -> dict[str, Any]:
    try:
        return _search(query, params)
    except MeilisearchApiError as e:
        error = e
    if error.code == "index_not_found":
        await meilisearch_init()
        return _search(query, params)
    # Any other error must not rebuild the whole index: every visitor can cause one.
    if error.code in ("invalid_sort", "invalid_search_sort") and await _restore_sort_settings():
        try:
            return _search(query, params)
        except MeilisearchApiError as e:
            error = e
    if error.type == "invalid_request":
        # e.g. an invalid filter or sort sent by the client
        raise HTTPException(status_code=400, detail="Invalid search request") from error
    raise error


@router.post("/", response_model=SearchResponse)
async def search(data: SearchData):
    query = await _perform_search(
        data.q,
        {
            "offset": data.offset,
            "limit": data.limit,
            "filter": data.filter,
            "cropLength": data.cropLength,
            "attributesToRetrieve": data.attributesToRetrieve,
            "attributesToCrop": data.attributesToCrop,
            "sort": data.sort,
            "attributesToHighlight": data.attributesToHighlight,
        },
    )
    print(query)
    return SearchResponse(**query)


@router.get("/", response_model=SearchResponse)
async def search_get(
    q: str,
    offset: int = 0,
    limit: int = 20,
    filter: str | None = None,  # skipcq: PYL-W0622
    cropLength: int = 200,
    attributesToHighlight: str | None = "*",
):
    query = await _perform_search(
        q,
        {
            "offset": offset,
            "limit": limit,
            "filter": filter,  # skipcq: PYL-W0622
            "cropLength": cropLength,
            "attributesToHighlight": [attributesToHighlight],
        },
    )
    return SearchResponse(**query)
