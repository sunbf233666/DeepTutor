"""A private mathematics course in the current DeepTutor learning workspace."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from deeptutor.services.practice import (
    tutor_bank,
    tutor_image,
    tutor_record,
    tutor_runtime,
    tutor_store,
)

router = APIRouter()
_PRIVATE = {"Cache-Control": "private, no-store"}


class TutorProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1, max_length=240)


class CorrectionCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    revision: int = Field(ge=0, le=2147483647, strict=True)
    action: Literal["submit", "next"] = "submit"
    answer: str = Field(default="", max_length=100)
    working: str = Field(default="", max_length=100)


class MethodCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=120)
    answer: str = Field(min_length=1, max_length=100)


class TutorNote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(min_length=1, max_length=80)
    text: str = Field(max_length=4000)
    previous: str = Field(max_length=4000)


class TutorMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    message: str = Field(min_length=1, max_length=2000)
    topic: str = Field(min_length=1, max_length=80)
    use_ai: bool = False
    model_revision: str = Field(default="", max_length=64)


class TutorModelChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=64)


@contextmanager
def _errors():
    try:
        yield
    except tutor_runtime.ModelChanged as exc:
        raise HTTPException(409, {"code": "tutor_model_changed", "message": str(exc)}) from exc
    except tutor_record.StaleEdit as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("")
def math_tutor(response: Response, topic: str = Query(default="", max_length=80)):
    response.headers.update(_PRIVATE)
    with _errors():
        return tutor_store.state(topic)


@router.get("/model")
def math_model_options(response: Response):
    response.headers.update(_PRIVATE)
    with _errors():
        return tutor_runtime.model_state(include_options=True)


@router.put("/model")
def select_math_model(payload: TutorModelChoice, response: Response):
    response.headers.update(_PRIVATE)
    with _errors():
        return tutor_runtime.select_model(payload.id)


@router.post("/profile")
def plan_math_course(payload: TutorProfile):
    with _errors():
        return tutor_store.create(payload.goal)


@router.post("/chat")
async def ask_math_tutor(payload: TutorMessage):
    with _errors():
        return await tutor_store.chat(
            payload.topic,
            str(payload.request_id),
            payload.message,
            payload.use_ai,
            payload.model_revision,
        )


@router.put("/note")
def edit_math_note(payload: TutorNote):
    with _errors():
        tutor_store.save_note(payload.topic, payload.text, payload.previous)
        return {"saved": True}


@router.post("/correction")
def check_correction(payload: CorrectionCheck, response: Response):
    response.headers.update(_PRIVATE)
    with _errors():
        return tutor_store.check_correction(
            str(payload.id), payload.revision, payload.action, payload.answer, payload.working
        )


@router.post("/method-check")
def check_math_method(payload: MethodCheck, response: Response):
    response.headers.update(_PRIVATE)
    with _errors():
        return tutor_store.method_check(payload.topic, payload.title, payload.answer)


@router.post("/attempt")
async def assess_math_attempt(
    request_id: UUID = Form(...),
    question_id: int = Form(...),
    topic: str = Form(..., min_length=1, max_length=80),
    solution: str = Form("", max_length=6000),
    use_ai: bool = Form(False),
    model_revision: str = Form("", max_length=64),
    image: UploadFile | None = File(None),
):
    with _errors():
        picture = None
        if image is not None:
            try:
                if not use_ai:
                    raise HTTPException(422, "请先确认将图片交给 AI 诊断。")
                raw = await image.read(tutor_image.MAX_IMAGE_BYTES + 1)
                if len(raw) > tutor_image.MAX_IMAGE_BYTES:
                    raise HTTPException(413, "解答图片不能超过 8 MB。")
                picture = await asyncio.to_thread(tutor_image.as_jpeg, raw)
            finally:
                await image.close()
        return await tutor_store.submit(
            topic, str(request_id), question_id, solution, picture, use_ai, model_revision
        )


@router.post("/vault")
def sync_math_vault(read: bool = False):
    with _errors():
        return {"imported": tutor_store.sync(read=read)}


@router.get("/vault.zip")
def download_math_vault():
    with _errors():
        return Response(
            tutor_store.download(),
            media_type="application/zip",
            headers={
                **_PRIVATE,
                "Content-Disposition": 'attachment; filename="DeepTutor-Math.zip"',
            },
        )


@router.get("/textbook")
def read_math_textbook(topic: str = Query(..., min_length=1, max_length=80)):
    result = tutor_bank.textbook(topic)
    if result is None:
        raise HTTPException(404, "本工作区没有该知识点的本地教材。")
    return FileResponse(result[0], media_type="application/pdf", headers=_PRIVATE)
