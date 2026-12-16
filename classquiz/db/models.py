# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime
from enum import Enum
from typing import Self

import ormar
from ormar import ReferentialAction
from pydantic import (
    BaseModel,
    ConfigDict,
    Json,
    RootModel,
    ValidationInfo,
    field_validator,
)
from pydantic.functional_validators import model_validator
from sqlalchemy import func

from classquiz.config import redis

from . import database, metadata
from .quiztivity import QuizTivityPage


class UserAuthTypes(Enum):
    LOCAL = "LOCAL"
    GOOGLE = "GOOGLE"
    GITHUB = "GITHUB"
    CUSTOM = "CUSTOM"


class User(ormar.Model):
    """
    The user model in the database
    """

    id: uuid.UUID = ormar.UUID(primary_key=True, default=lambda: uuid.uuid4())
    email: str = ormar.String(unique=True, max_length=100)
    username: str = ormar.String(unique=True, max_length=100)
    password: str | None = ormar.String(max_length=100, nullable=True)
    verified: bool = ormar.Boolean(default=False)
    verify_key: str | None = ormar.String(unique=True, max_length=100, nullable=True)
    created_at: datetime = ormar.DateTime(default=lambda: datetime.now())
    auth_type: UserAuthTypes = ormar.Enum(enum_class=UserAuthTypes, default=UserAuthTypes.LOCAL)
    google_uid: str | None = ormar.String(unique=True, max_length=255, nullable=True)
    avatar: bytes = ormar.LargeBinary(max_length=25000, represent_as_base64_str=True)
    github_user_id: int | None = ormar.Integer(nullable=True)
    require_password: bool = ormar.Boolean(default=True, nullable=False)
    backup_code: str = ormar.String(
        max_length=64,
        min_length=64,
        nullable=False,
        default=lambda: os.urandom(32).hex(),
    )

    totp_secret: str | None = ormar.String(max_length=32, min_length=32, nullable=True, default=None)
    storage_used: int = ormar.BigInteger(nullable=False, default=0, minimum=0)

    ormar_config = ormar.OrmarConfig(
        tablename="users",
        metadata=metadata,
        database=database,
    )

    model_config = ConfigDict(use_enum_values=True)


class FidoCredentials(ormar.Model):
    pk: int = ormar.Integer(autoincrement=True, primary_key=True)
    id: bytes = ormar.LargeBinary(max_length=256)
    public_key: bytes = ormar.LargeBinary(max_length=256)
    sign_count: int = ormar.Integer()
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)

    ormar_config = ormar.OrmarConfig(
        tablename="fido_credentials",
        metadata=metadata,
        database=database,
    )


class ApiKey(ormar.Model):
    key: str = ormar.String(max_length=48, min_length=48, primary_key=True)
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)

    ormar_config = ormar.OrmarConfig(
        tablename="api_keys",
        metadata=metadata,
        database=database,
    )


class UserSession(ormar.Model):
    """
    The user session model for user-sessions
    """

    id: uuid.UUID = ormar.UUID(primary_key=True, default=lambda: uuid.uuid4())
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)
    session_key: str = ormar.String(unique=True, max_length=64)
    created_at: datetime = ormar.DateTime(default=lambda: datetime.now())
    ip_address: str | None = ormar.String(max_length=100, nullable=True)
    user_agent: str | None = ormar.String(max_length=255, nullable=True)
    last_seen: datetime = ormar.DateTime(default=lambda: datetime.now())

    ormar_config = ormar.OrmarConfig(
        tablename="user_sessions",
        metadata=metadata,
        database=database,
    )


# Colours are put into style="..." attributes by the frontend. Only accept what
# the editor's colour picker produces, so a value can't add other CSS
# (tracking images, position: fixed overlays, ...). Invalid values become None
# (the default colour) instead of failing, so stored quizzes still load.
HEX_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")


def hex_color_or_none(value: object) -> str | None:
    if isinstance(value, str) and HEX_COLOR.fullmatch(value.strip()):
        return value.strip()
    return None


def css_safe_image_or_none(value: object) -> str | None:
    """Background images end up in url('...'); refuse anything that could leave it."""
    if not isinstance(value, str) or any(c in value for c in "'\"()\\; "):
        return None
    return value


def clean_quiz_colors(quiz: dict) -> dict:
    """Clean colour and background fields of a quiz dict from an import (.cqa file)."""
    quiz["background_color"] = hex_color_or_none(quiz.get("background_color"))
    quiz["background_image"] = css_safe_image_or_none(quiz.get("background_image"))
    for question in quiz.get("questions") or []:
        answers = question.get("answers") if isinstance(question, dict) else None
        if isinstance(answers, list):
            for answer in answers:
                if isinstance(answer, dict) and "color" in answer:
                    answer["color"] = hex_color_or_none(answer["color"])
    return quiz


class ABCDQuizAnswer(BaseModel):
    right: bool
    answer: str
    color: str | None = None

    @field_validator("color", mode="before")
    @classmethod
    def valid_color(cls, v: object) -> str | None:
        return hex_color_or_none(v)


class RangeQuizAnswer(BaseModel):
    min: int
    max: int
    min_correct: int
    max_correct: int


class VotingQuizAnswer(BaseModel):
    answer: str
    image: str | None = None
    color: str | None = None

    @field_validator("color", mode="before")
    @classmethod
    def valid_color(cls, v: object) -> str | None:
        return hex_color_or_none(v)


class QuizQuestionType(str, Enum):
    ABCD = "ABCD"
    RANGE = "RANGE"
    VOTING = "VOTING"
    SLIDE = "SLIDE"
    TEXT = "TEXT"
    ORDER = "ORDER"
    CHECK = "CHECK"


class TextQuizAnswer(BaseModel):
    answer: str
    case_sensitive: bool


class QuizQuestion(BaseModel):
    question: str
    time: str  # in Secs
    type: None | QuizQuestionType = QuizQuestionType.ABCD
    answers: list[ABCDQuizAnswer] | RangeQuizAnswer | list[TextQuizAnswer] | list[VotingQuizAnswer] | str
    image: str | None = None
    hide_results: bool | None = False
    score_multiplier: float | None = None

    @field_validator("answers")
    def answers_not_none_if_abcd_type(
        cls,
        v: list[ABCDQuizAnswer] | RangeQuizAnswer | list[TextQuizAnswer] | list[VotingQuizAnswer] | str,
        info: ValidationInfo,
    ):
        if info.data["type"] == QuizQuestionType.ABCD and not isinstance(v[0], ABCDQuizAnswer):
            raise ValueError("Answers can't be none if type is ABCD")
        if info.data["type"] == QuizQuestionType.RANGE and not isinstance(v, RangeQuizAnswer):
            raise ValueError("Answer must be from type RangeQuizAnswer if type is RANGE")
        if info.data["type"] == QuizQuestionType.VOTING and not isinstance(v[0], VotingQuizAnswer):
            raise ValueError("Answer must be from type VotingQuizAnswer if type is VOTING")
        if info.data["type"] == QuizQuestionType.TEXT and not isinstance(v[0], TextQuizAnswer):
            raise ValueError("Answer must be from type TextQuizAnswer if type is TEXT")
        if info.data["type"] == QuizQuestionType.ORDER and not isinstance(v[0], VotingQuizAnswer):
            raise ValueError("Answer must be from type VotingQuizAnswer if type is ORDER")
        if info.data["type"] == QuizQuestionType.SLIDE and not isinstance(v, str):
            raise ValueError("Answer must be from type SlideElement if type is SLIDE")
        if info.data["type"] == QuizQuestionType.CHECK and not isinstance(v[0], ABCDQuizAnswer):
            raise ValueError("Answers can't be none if type is CHECK")
        return v

    @field_validator("score_multiplier")
    def none_if_score_multiplier_and_question_type_dont_match(cls, v, info: ValidationInfo):
        if info.data["type"] not in [
            QuizQuestionType.ABCD,
            QuizQuestionType.RANGE,
            QuizQuestionType.TEXT,
            QuizQuestionType.ORDER,
            QuizQuestionType.CHECK,
        ]:
            return None
        return v


class QuizInput(BaseModel):
    public: bool | None = False
    title: str
    description: str
    cover_image: str | None = None
    background_color: str | None = None
    questions: list[QuizQuestion]
    background_image: str | None = None
    translations: dict[str, list[QuizQuestion]] | None = None
    meta_translations: dict[str, QuizMetaTranslation] | None = None
    default_language: str | None = None

    @field_validator("background_color", mode="before")
    @classmethod
    def valid_background_color(cls, v: object) -> str | None:
        return hex_color_or_none(v)

    @model_validator(mode="after")
    def validate_translations(self):
        # Check if translations are enabled
        if self.default_language is None:
            # Translations disabled, but translations or meta_translations contain data
            if self.translations is not None or self.meta_translations is not None:
                raise ValueError("Translations cannot be present without a default language")
            return self

        if self.translations is None:
            raise ValueError("Default language is set, but translations are missing")

        if self.meta_translations is None:
            raise ValueError("Default language is set, but meta_translations are missing")

        # obtains language keys
        translation_langs = set(self.translations)
        meta_langs = set(self.meta_translations)

        invalid_languages = sorted(
            {
                language
                for language in list(self.translations) + list(self.meta_translations)
                if re.fullmatch(r"[a-z]{2}", language) is None
            }
        )
        if invalid_languages:
            raise ValueError("Language codes must be 2 lowercase letters (ISO 639-1): " + ", ".join(invalid_languages))

        if translation_langs != meta_langs:
            missing_meta = translation_langs - meta_langs
            missing_translations = meta_langs - translation_langs

            errors = []

            if missing_meta:
                errors.append(f"Missing meta_translations: {', '.join(sorted(missing_meta))}")

            if missing_translations:
                errors.append(f"Missing translations: {', '.join(sorted(missing_translations))}")

            raise ValueError("; ".join(errors))

        if self.default_language in translation_langs:
            raise ValueError(f"Default language '{self.default_language}' is present in translations")
        # verify that all translated questions have the same amount of questions
        original_question_count = len(self.questions)

        for language, translated_questions in self.translations.items():
            if len(translated_questions) != original_question_count:
                raise ValueError(
                    f"Translation for '{language}' has {len(translated_questions)} "
                    f"questions, but the original quiz has {original_question_count}"
                )

        return self


class QuizMetaTranslation(BaseModel):
    title: str
    description: str


class Quiz(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True, default=lambda: uuid.uuid4(), nullable=False, unique=True)
    public: bool = ormar.Boolean(default=False)
    title: str = ormar.Text()
    description: str | None = ormar.Text(nullable=True)
    created_at: datetime = ormar.DateTime(default=lambda: datetime.now())
    updated_at: datetime = ormar.DateTime(default=lambda: datetime.now())
    user_id: uuid.UUID = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)
    questions: Json[list[QuizQuestion]] = ormar.JSON(nullable=False)
    imported_from_kahoot: bool | None = ormar.Boolean(default=False, nullable=True)
    cover_image: str | None = ormar.Text(nullable=True, unique=False)
    background_color: str | None = ormar.Text(nullable=True, unique=False)
    background_image: str | None = ormar.Text(nullable=True, unique=False)
    kahoot_id: uuid.UUID | None = ormar.UUID(nullable=True, default=None)
    likes: int = ormar.Integer(nullable=False, default=0, server_default="0")
    dislikes: int = ormar.Integer(nullable=False, default=0, server_default="0")
    plays: int = ormar.Integer(nullable=False, default=0, server_default="0")
    views: int = ormar.Integer(nullable=False, default=0, server_default="0")
    mod_rating: int | None = ormar.SmallInteger(nullable=True)
    translations: Json[dict[str, list[QuizQuestion]]] | None = ormar.JSON(nullable=True)
    meta_translations: Json[dict[str, QuizMetaTranslation]] | None = ormar.JSON(nullable=True)
    default_language: str | None = ormar.Text(nullable=True)

    ormar_config = ormar.OrmarConfig(
        tablename="quiz",
        metadata=metadata,
        database=database,
    )


class InstanceData(ormar.Model):
    instance_id: uuid.UUID = ormar.UUID(primary_key=True, default=lambda: uuid.uuid4(), nullable=False, unique=True)

    ormar_config = ormar.OrmarConfig(
        tablename="instance_data",
        metadata=metadata,
        database=database,
    )


class Token(BaseModel):
    """
    For JWT
    """

    access_token: str
    token_type: str


class TokenData(BaseModel):
    """
    For JWT
    """

    email: str | None = None


class PlayGame(BaseModel):
    quiz_id: uuid.UUID | str
    description: str
    user_id: uuid.UUID
    title: str
    questions: list[QuizQuestion]
    translations: dict[str, list[QuizQuestion]] | None
    meta_translations: dict[str, QuizMetaTranslation] | None = None
    default_language: str | None
    game_id: uuid.UUID
    game_pin: str
    started: bool = False
    captcha_enabled: bool = False
    cover_image: str | None = None
    game_mode: str | None = None
    current_question: int = -1
    background_color: str | None = None
    background_image: str | None = None
    custom_field: str | None = None
    question_show: bool = False
    finished: bool = False

    # This is what the host and player screens put into style="...": quizzes
    # stored before colours were validated are cleaned here too.
    @field_validator("background_color", mode="before")
    @classmethod
    def valid_background_color(cls, v: object) -> str | None:
        return hex_color_or_none(v)

    @field_validator("background_image", mode="before")
    @classmethod
    def valid_background_image(cls, v: object) -> str | None:
        return css_safe_image_or_none(v)

    @classmethod
    async def get_from_redis(cls, game_pin: str) -> Self:
        redis_data: str = await redis.get(f"game:{game_pin}")
        data = cls.model_validate_json(redis_data)
        return data

    async def save(self, game_pin: str, ex: int = 7200):
        await redis.set(f"game:{game_pin}", self.model_dump_json(), ex=ex)

    def to_player_data(self) -> dict:
        return {
            # "translations" holds every question in the other languages, with the solutions.
            # "game_id" is the host's secret (see register_as_admin).
            **json.loads(self.model_dump_json(exclude={"quiz_id", "questions", "translations", "user_id", "game_id"})),
            "question_count": len(self.questions),
        }


class GamePlayer(BaseModel):
    username: str
    sid: str | None = None

    async def to_player_stack(self, game_pin: str):
        await redis.sadd(
            f"game_session:{game_pin}:players",
            self.model_dump_json(),
        )


class GameAnswer2(BaseModel):
    username: str
    right: bool
    answer: str


class GameAnswer1(BaseModel):
    id: int
    answers: list[GameAnswer2]


class GameSession(BaseModel):
    admin: str
    game_id: str
    # players: list[GamePlayer | None]
    answers: list[GameAnswer1 | None]

    @classmethod
    async def get_from_redis(cls, game_pin: str) -> Self:
        redis_data = await redis.get(f"game_session:{game_pin}")
        return cls.model_validate_json(redis_data)

    async def save(self, game_pin: str, ex: int = 7200):
        await redis.set(
            f"game_session:{game_pin}",
            self.model_dump_json(),
            ex=7200,
        )


class UpdatePassword(BaseModel):
    old_password: str
    new_password: str


class AnswerData(BaseModel):
    username: str
    answer: str
    right: bool
    time_taken: float  # In milliseconds
    score: int


class AnswerDataList(RootModel):
    root: list[AnswerData]

    def __iter__(self):
        return iter(self.root)

    def __getitem__(self, item):
        return self.root(item)

    def append(self, item):
        self.root.append(item)

    def __len__(self) -> int:
        return len(self.root)

    @classmethod
    async def get_redis_or_empty(cls, game_pin: str, question_number: str) -> Self:
        redis_res = await redis.lrange(f"game_session:{game_pin}:{question_number}", 0, -1)
        return cls([AnswerData.model_validate_json(a) for a in redis_res])


class GameInLobby(BaseModel):
    game_pin: str
    quiz_title: str
    game_id: uuid.UUID


# skipcq: PY-W0069
# class UserProfileLinks(ormar.Model):
#     id: int = ormar.Integer(primary_key=True, autoincrement=True)
#     user: Optional[User] = ormar.ForeignKey(User)
#     github_username: str | None = ormar.Text(nullable=True)
#     reddit_username: str | None = ormar.Text(nullable=True)
#     kahoot_user_id: str | None = ormar.Text(nullable=True)


class GameResults(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    quiz: uuid.UUID | Quiz = ormar.ForeignKey(Quiz, ondelete=ReferentialAction.CASCADE)
    user: uuid.UUID | User = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)
    timestamp: datetime = ormar.DateTime(default=lambda: datetime.now(), nullable=False)
    player_count: int = ormar.Integer(nullable=False, default=0)
    note: str | None = ormar.Text(nullable=True)
    answers: Json[list[AnswerData]] = ormar.JSON(True)
    player_scores: Json[dict[str, str]] | None = ormar.JSON(nullable=True)
    custom_field_data: Json[dict[str, str]] | None = ormar.JSON(nullable=True)
    title: str = ormar.Text(nullable=False)
    description: str = ormar.Text(nullable=False)
    questions: Json[list[QuizQuestion]] = ormar.JSON(nullable=False)

    ormar_config = ormar.OrmarConfig(
        tablename="game_results",
        metadata=metadata,
        database=database,
    )


class QuizTivityInput(BaseModel):
    title: str
    pages: list[QuizTivityPage]


class QuizTivity(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    title: str = ormar.Text(nullable=False)
    created_at: datetime = ormar.DateTime(nullable=False, server_default=func.now())
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)
    pages: list[QuizTivityPage] = ormar.JSON(nullable=False)

    ormar_config = ormar.OrmarConfig(
        tablename="quiztivitys",
        metadata=metadata,
        database=database,
    )


class QuizTivityShare(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    name: str | None = ormar.Text(nullable=True)
    expire_at: datetime | None = ormar.DateTime(nullable=True)
    quiztivity: QuizTivity | None = ormar.ForeignKey(QuizTivity, ondelete=ReferentialAction.CASCADE)
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.CASCADE)

    ormar_config = ormar.OrmarConfig(
        tablename="quiztivityshares",
        metadata=metadata,
        database=database,
    )


class OnlyId(BaseModel):
    id: uuid.UUID


class PublicQuizTivityShare(BaseModel):
    id: uuid.UUID
    name: str | None = None
    expire_in: int | None = None
    quiztivity: OnlyId
    user: OnlyId

    @classmethod
    def from_db_model(cls, data: QuizTivityShare):
        expire_in = None
        if data.expire_at is not None:
            expire_in = int((data.expire_at - datetime.now()).seconds / 60)
        return cls(
            id=data.id,
            name=data.name,
            expire_in=expire_in,
            quiztivity=OnlyId(id=data.quiztivity.id),
            user=OnlyId(id=data.user.id),
        )


class StorageItem(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    uploaded_at: datetime = ormar.DateTime(nullable=False, default=lambda: datetime.now())
    mime_type: str = ormar.Text(nullable=False)
    hash: bytes | None = ormar.LargeBinary(nullable=True, min_length=16, max_length=16)
    user: User | None = ormar.ForeignKey(User, ondelete=ReferentialAction.SET_NULL)
    size: int = ormar.BigInteger(nullable=False)
    storage_path: str | None = ormar.Text(nullable=True)
    deleted_at: datetime | None = ormar.DateTime(nullable=True, default=None)
    quiztivities: list[QuizTivity] | None = ormar.ManyToMany(QuizTivity)
    quizzes: list[Quiz] | None = ormar.ManyToMany(Quiz)
    alt_text: str | None = ormar.Text(default=None, nullable=True)
    filename: str | None = ormar.Text(default=None, nullable=True)
    thumbhash: str | None = ormar.Text(default=None, nullable=True)
    server: str | None = ormar.Text(default=None, nullable=True)
    imported: bool | None = ormar.Boolean(default=False, nullable=True)

    ormar_config = ormar.OrmarConfig(
        tablename="storage_items",
        metadata=metadata,
        database=database,
    )


class PublicStorageItem(BaseModel):
    id: uuid.UUID
    uploaded_at: datetime
    mime_type: str
    hash: str | None = None
    size: int
    deleted_at: datetime | None = None
    alt_text: str | None = None
    filename: str | None = None
    thumbhash: str | None = None
    server: str | None = None
    imported: bool

    @classmethod
    def from_db_model(cls, data: StorageItem):
        hash_data = None
        if data.hash is not None:
            hash_data = data.hash.hex()
        return cls(
            id=data.id,
            uploaded_at=data.uploaded_at,
            mime_type=data.mime_type,
            hash=hash_data,
            size=data.size,
            deleted_at=data.deleted_at,
            alt_text=data.alt_text,
            filename=data.filename,
            thumbhash=data.thumbhash,
            server=data.server,
            imported=data.imported,
        )


class PrivateStorageItem(PublicStorageItem):
    quizzes: list[OnlyId]
    quiztivities: list[OnlyId]

    @classmethod
    def from_db_model(cls, data: StorageItem):
        hash_data = None
        if data.hash is not None:
            hash_data = data.hash.hex()
        quiztivities = []
        quizzes = []
        for quiz in data.quizzes:
            quizzes.append(OnlyId(id=quiz.id))
        for quiztivity in data.quiztivities:
            quiztivities.append(OnlyId(id=quiztivity.id))
        return cls(
            id=data.id,
            uploaded_at=data.uploaded_at,
            mime_type=data.mime_type,
            hash=hash_data,
            size=data.size,
            deleted_at=data.deleted_at,
            alt_text=data.alt_text,
            filename=data.filename,
            quiztivities=quiztivities,
            quizzes=quizzes,
            thumbhash=data.thumbhash,
            server=data.server,
            imported=data.imported,
        )


class UpdateStorageItem(BaseModel):
    filename: str | None = None
    alt_text: str | None = None


class Controller(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    user: uuid.UUID | User = ormar.ForeignKey(User)
    secret_key: str = ormar.String(nullable=False, max_length=24, min_length=24)
    player_name: str = ormar.Text(nullable=False)
    last_seen: datetime | None = ormar.DateTime(nullable=True)
    first_seen: datetime | None = ormar.DateTime(nullable=True)
    name: str = ormar.Text(nullable=False)
    os_version: str | None = ormar.Text(nullable=True)
    wanted_os_version: str | None = ormar.Text(nullable=True, default=None)

    ormar_config = ormar.OrmarConfig(
        tablename="controller",
        metadata=metadata,
        database=database,
    )


class Rating(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True)
    user: uuid.UUID | User = ormar.ForeignKey(User)
    positive: bool = ormar.Boolean(nullable=False)
    created_at: datetime = ormar.DateTime(nullable=False, server_default=func.now())
    quiz: uuid.UUID | Quiz = ormar.ForeignKey(Quiz)

    ormar_config = ormar.OrmarConfig(
        tablename="rating",
        metadata=metadata,
        database=database,
    )


class QuizTemplateData(BaseModel):
    background_color: str | None = None
    background_image: str | None = None
    cover_image: str | None = None
    answer_colors: list[str | None] = [None, None, None, None]

    @field_validator("background_color", mode="before")
    @classmethod
    def valid_background_color(cls, v: str | None) -> str | None:
        return hex_color_or_none(v)

    @field_validator("background_image", mode="before")
    @classmethod
    def valid_background_image(cls, v: str | None) -> str | None:
        return css_safe_image_or_none(v)

    @field_validator("cover_image", mode="before")
    @classmethod
    def valid_cover_image(cls, v: str | None) -> str | None:
        return css_safe_image_or_none(v)

    @field_validator("answer_colors", mode="before")
    @classmethod
    def valid_answer_colors(cls, v: list[str | None] | None) -> list[str | None]:
        if not isinstance(v, list):
            return []
        return [hex_color_or_none(c) for c in v]


class QuizTemplate(ormar.Model):
    id: uuid.UUID = ormar.UUID(primary_key=True, default=lambda: uuid.uuid4())
    user: uuid.UUID | User = ormar.ForeignKey(User)
    created_at: datetime = ormar.DateTime(nullable=False, default=lambda: datetime.now())
    updated_at: datetime = ormar.DateTime(
        on_update=lambda: datetime.now(), nullable=False, default=lambda: datetime.now()
    )
    title: str = ormar.Text(nullable=False)
    template: Json[QuizTemplateData] = ormar.JSON(nullable=False)

    ormar_config = ormar.OrmarConfig(
        tablename="quiz_template",
        metadata=metadata,
        database=database,
        order_by=["-updated_at"],
    )


class CreateQuizTemplate(BaseModel):
    title: str
    template: QuizTemplateData


class PublicQuizTemplate(BaseModel):
    id: uuid.UUID
    title: str
    template: QuizTemplateData
    created_at: datetime
    updated_at: datetime
