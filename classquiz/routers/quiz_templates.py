# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from classquiz.auth import get_current_user
from classquiz.helpers import MAX_UNPACKED_QUIZ_BYTES
from classquiz.db.models import (
    CreateQuizTemplate,
    PublicQuizTemplate,
    QuizTemplate,
    User,
)

router = APIRouter()


def check_template_size(data: CreateQuizTemplate) -> None:
    if len(data.model_dump_json()) > MAX_UNPACKED_QUIZ_BYTES:
        raise HTTPException(status_code=413, detail="Quiz too large")


@router.get("/list")
async def list_quiz_templates(
    user: User = Depends(get_current_user),
) -> list[PublicQuizTemplate]:
    templates = await QuizTemplate.objects.all(user=user.id)
    return [PublicQuizTemplate.model_validate(template, from_attributes=True) for template in templates]


@router.post("/create", response_model_exclude={"user"})
async def create_quiz_template(data: CreateQuizTemplate, user: User = Depends(get_current_user)) -> PublicQuizTemplate:
    check_template_size(data)
    return PublicQuizTemplate.model_validate(
        await QuizTemplate(user=user.id, title=data.title, template=data.template.model_dump()).save(),
        from_attributes=True,
    )


@router.get("/{template_id}")
async def get_template_by_id(template_id: UUID, user: User = Depends(get_current_user)) -> PublicQuizTemplate:
    res = await QuizTemplate.objects.get_or_none(user=user.id, id=template_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Template not found")
    return PublicQuizTemplate.model_validate(res, from_attributes=True)


@router.delete("/{template_id}")
async def delete_template_by_id(template_id: UUID, user: User = Depends(get_current_user)) -> int:
    res = await QuizTemplate.objects.get_or_none(user=user.id, id=template_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Template not found")
    return await res.delete()


@router.put("/{template_id}", response_model_exclude={"user"})
async def update_quiz_template(
    template_id: UUID, data: CreateQuizTemplate, user: User = Depends(get_current_user)
) -> PublicQuizTemplate:
    check_template_size(data)
    res = await QuizTemplate.objects.get_or_none(user=user.id, id=template_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Template not found")
    res.title = data.title
    res.template = data.template.model_dump()
    await res.update()
    return PublicQuizTemplate.model_validate(res, from_attributes=True)
