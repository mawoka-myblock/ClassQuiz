# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import io
import json
import uuid
from datetime import datetime
from typing import Any

import ormar.exceptions
import xlsxwriter
from aiohttp import ClientSession
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from fastapi.responses import StreamingResponse
from classquiz.auth import get_current_user
from classquiz.config import storage, settings, arq, ALLOWED_MIME_TYPES
from classquiz.db.models import Quiz, User, StorageItem, QuizQuestionType, QuizQuestion
from classquiz.helpers import (
    sanitize_quiz_dict,
    check_storage_limit,
    reserve_storage,
    add_to_storage_used,
    MAX_UNPACKED_QUIZ_BYTES,
    MAX_IMPORTED_QUESTIONS,
)
import gzip
import urllib.parse
import zlib
import magic

from classquiz.db.models import clean_quiz_colors

router = APIRouter()
settings = settings()
quiz_delimiter = b"\xc7\xc7\xc7\x00"
image_delimiter = b"\xc6\xc6\xc6\x00"
image_index_delimiter = b"\xc5\xc5\x00"


def unpack_quiz(data: bytes) -> dict:
    decompressor = zlib.decompressobj(wbits=31)  # gzip
    try:
        unpacked = decompressor.decompress(data, MAX_UNPACKED_QUIZ_BYTES)
    except zlib.error:
        raise HTTPException(status_code=400, detail="Not a ClassQuiz export")
    if decompressor.unconsumed_tail:
        raise HTTPException(status_code=413, detail="Quiz too large")
    if not decompressor.eof:
        raise HTTPException(status_code=400, detail="Not a ClassQuiz export")
    try:
        quiz_dict = json.loads(unpacked.decode("utf-8"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Not a ClassQuiz export")
    if not isinstance(quiz_dict, dict) or not isinstance(quiz_dict.get("questions"), list):
        raise HTTPException(status_code=400, detail="Not a ClassQuiz export")
    if len(quiz_dict["questions"]) > MAX_IMPORTED_QUESTIONS:
        raise HTTPException(status_code=413, detail="Quiz too large")
    return quiz_dict


class UUIDEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            # if the obj is uuid, we simply return the value of uuid
            return obj.hex
        return json.JSONEncoder.default(self, obj)


async def get_exportable_quiz(quiz_id: uuid.UUID, user: User) -> Quiz:
    """An export contains the solutions: only for the owner, or for anyone if the quiz is public."""
    try:
        return await Quiz.objects.filter(
            (Quiz.id == quiz_id) & ((Quiz.user_id.id == user.id) | (Quiz.public == True))  # noqa: E712
        ).first()
    except ormar.exceptions.NoMatch:
        raise HTTPException(status_code=404, detail="Quiz not found")


@router.get("/{quiz_id}")
async def export_quiz(quiz_id: uuid.UUID, user: User = Depends(get_current_user)):
    quiz = await get_exportable_quiz(quiz_id, user)
    image_urls = {}
    for i, question in enumerate(quiz.questions):
        if question["image"] is None:
            continue
        else:
            image_urls[i] = question["image"]
            question["image"] = i
    if quiz.cover_image is not None:
        image_urls[-1] = quiz.cover_image
        quiz.cover_image = "-1"
    quiz_dict = quiz.model_dump()
    del quiz_dict["user_id"], quiz_dict["id"]
    quiz_dict["created_at"] = quiz_dict["created_at"].isoformat()
    quiz_dict["updated_at"] = quiz_dict["updated_at"].isoformat()
    quiz_json = json.dumps(quiz_dict, cls=UUIDEncoder)
    bin_data = gzip.compress(quiz_json.encode("utf-8"), compresslevel=9)
    bin_data = bin_data + quiz_delimiter
    for image_key in image_urls:
        bin_data = bin_data + image_delimiter + str(image_key).encode("utf-8") + image_index_delimiter
        image_data = None
        async with (
            ClientSession() as session,
            session.get(f"{settings.root_address}/api/v1/storage/download/{image_urls[image_key]}") as resp,
        ):
            image_data = await resp.read()
        bin_data = bin_data + image_data

    def stream_response():
        yield bin_data

    return StreamingResponse(
        stream_response(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment;filename={urllib.parse.quote(quiz.title)}.cqa"
            # noqa: E501
        },
    )


@router.post("/")
async def import_quiz(file: UploadFile = File(), user: User = Depends(get_current_user)):
    # The images in the file are stored, so a file that can't fit is refused before it is read.
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    await check_storage_limit(user, file_size)
    data = await file.read()
    try:
        [split_data, images] = data.split(quiz_delimiter, 1)
    except ValueError:
        raise HTTPException(status_code=400, detail="Not a ClassQuiz export")
    quiz_dict = unpack_quiz(split_data)
    clean_quiz_colors(quiz_dict)
    image_splits = images.split(image_delimiter)
    quiz_id = uuid.uuid4()
    image_urls = {}
    print(len(data))
    for image_split in image_splits:
        res = image_split.split(image_index_delimiter)
        if len(res) != 2:
            continue
        [index, image_data] = res
        print(len(image_data))
        img_data = io.BytesIO(image_data)
        mime_type = magic.from_buffer(img_data.read(2048), mime=True)
        img_data.seek(0)
        print(mime_type)
        if mime_type not in ALLOWED_MIME_TYPES:
            # Never store an imported file with an active type (HTML, SVG, ...).
            mime_type = "application/octet-stream"
        index = int(index.decode("utf-8"))
        await reserve_storage(user, len(image_data))
        file_id = uuid.uuid4()
        file_obj = StorageItem(
            id=file_id,
            uploaded_at=datetime.now(),
            mime_type=mime_type,
            hash=None,
            user=user,
            size=len(image_data),
            deleted_at=None,
            alt_text=None,
        )
        try:
            await storage.upload(file_name=file_id.hex, file_data=img_data, mime_type=mime_type)
            await file_obj.save()
        except Exception:
            await add_to_storage_used(user.id, -len(image_data))
            raise
        await arq.enqueue_job("calculate_hash", file_id.hex)
        image = file_id.hex
        image_urls[index] = image
    quiz_dict["created_at"] = datetime.fromisoformat(quiz_dict["created_at"])
    quiz_dict["updated_at"] = datetime.fromisoformat(quiz_dict["updated_at"])
    quiz_dict["id"] = quiz_id
    for question in quiz_dict["questions"]:
        if question["image"] is not None:
            question["image"] = image_urls[question["image"]]
    if quiz_dict["cover_image"] is not None:
        quiz_dict["cover_image"] = image_urls[-1]
    # The file is user-supplied: clean it exactly like a quiz saved in the editor.
    sanitize_quiz_dict(quiz_dict)
    quiz = Quiz.model_validate(quiz_dict)
    quiz.user_id = user.id
    quiz.imported_from_kahoot = None
    quiz.mod_rating = None
    await quiz.save()
    return quiz


@router.get("/excel/{quiz_id}")
async def export_quiz_as_excel(quiz_id: uuid.UUID, user: User = Depends(get_current_user)):
    quiz = await get_exportable_quiz(quiz_id, user)
    storage = io.BytesIO()
    # Quiz text is written by users: never let the spreadsheet turn it into formulas or links.
    workbook = xlsxwriter.Workbook(storage, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    ws = workbook.add_worksheet()
    ws.name = "Main"
    ws.write(4, 1, "Title")
    ws.write(4, 2, quiz.title)
    ws.write(5, 1, "Description")
    ws.write(5, 2, quiz.description)
    ws.write_row(
        12,
        1,
        [
            "Question",
            "1st Answer",
            "2nd Answer",
            "3rd Answer",
            "4th Answer",
            "Time Limit (max. 120)",
            "Correct Answers",
        ],
    )
    for i, question in enumerate(quiz.questions):
        question = QuizQuestion.model_validate(question)
        data: list[Any] = [None] * 9
        data[0] = i + 1
        data[1] = question.question
        if question.type not in [QuizQuestionType.ABCD, QuizQuestionType.VOTING]:
            continue
        correct_answers = []
        for a, answer in enumerate(question.answers):
            data[2 + a] = answer.answer
            if question.type == QuizQuestionType.ABCD and answer.right:
                correct_answers.append(str(a + 1))
        data[6] = question.time
        data[7] = ",".join(correct_answers)
        ws.write_row(13 + i, 0, data)
    workbook.close()
    storage.seek(0)

    def iter_file():
        yield from storage

    return StreamingResponse(
        iter_file(),
        media_type="application/vnd.ms-excel",
        headers={
            "Content-Disposition": f"attachment;filename=ClassQuiz-{urllib.parse.quote(quiz.title)}.xlsx"  # noqa: E501
        },
    )
