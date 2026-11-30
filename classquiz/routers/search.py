# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


from typing import Any
from uuid import UUID

import pydantic
from fastapi import APIRouter
from meilisearch.errors import MeilisearchApiError

from classquiz.config import meilisearch, settings
from classquiz.helpers import meilisearch_init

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


async def _perform_search(query: str, params: dict) -> dict[str, Any]:
    try:
        index = meilisearch.get_index(settings.meilisearch_index)
        return index.search(query, params)
    except MeilisearchApiError:
        await meilisearch_init()
        index = meilisearch.get_index(settings.meilisearch_index)
        return index.search(query, params)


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
