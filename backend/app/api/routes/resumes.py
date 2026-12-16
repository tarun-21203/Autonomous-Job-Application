from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.app.core.config import settings
from backend.app.schemas.domain import CandidateProfilePublic, ResumeUploadResponse
from backend.app.services.memory_store import memory_store
from backend.app.services.resume_parser import (
    ResumeParsingError,
    UnsupportedResumeFormatError,
    build_profile,
    extract_resume_text,
)


router = APIRouter()


def _split_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


async def _read_upload(file: UploadFile) -> bytes:
    limit = settings.max_resume_upload_bytes
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=413,
                detail=f"Resume file is too large. Maximum size is {limit / (1024 * 1024):g} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    target_roles: str | None = Form(default=None),
    preferred_locations: str | None = Form(default=None),
) -> ResumeUploadResponse:
    content = await _read_upload(file)
    try:
        resume_text = extract_resume_text(file.filename, content)
        profile = build_profile(
            resume_text=resume_text,
            target_roles=_split_csv(target_roles),
            preferred_locations=_split_csv(preferred_locations),
            name=name,
        )
        memory_store.save_profile(profile)
    except UnsupportedResumeFormatError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ResumeParsingError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    summary = (
        f"Resume uploaded for profile {profile.profile_id}. "
        f"Detected {len(profile.skills)} skills and {len(profile.achievements)} reusable achievements."
    )
    return ResumeUploadResponse(
        profile=CandidateProfilePublic.from_profile(profile),
        summary=summary,
    )


@router.get("/{profile_id}", response_model=CandidateProfilePublic)
def get_profile(profile_id: str) -> CandidateProfilePublic:
    profile = memory_store.get_profile(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Unknown profile_id: {profile_id}")
    return CandidateProfilePublic.from_profile(profile)


@router.delete("/{profile_id}")
def delete_profile(profile_id: str) -> dict:
    if not memory_store.delete_profile(profile_id):
        raise HTTPException(status_code=404, detail=f"Unknown profile_id: {profile_id}")
    return {"deleted": True, "profile_id": profile_id}


@router.get("/{profile_id}/export.json")
def export_profile_data(profile_id: str) -> dict:
    """Download everything stored for this profile (backup / portability)."""
    profile = memory_store.get_profile(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Unknown profile_id: {profile_id}")
    return {
        "profile": CandidateProfilePublic.from_profile(profile).model_dump(),
        "applications": [a.model_dump() for a in memory_store.list_applications(profile_id)],
        "searches": [s.model_dump() for s in memory_store.list_searches(profile_id)],
    }
