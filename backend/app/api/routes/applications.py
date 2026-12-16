from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from backend.app.schemas.domain import (
    ApplicationListResponse,
    ApplicationStatusUpdateRequest,
    ApplicationStatusUpdateResponse,
)
from backend.app.services.export_service import (
    cover_letter_markdown,
    export_filename,
    interview_prep_markdown,
    markdown_to_docx,
    markdown_to_pdf,
    tailored_resume_markdown,
)
from backend.app.services.memory_store import InvalidStatusTransitionError, memory_store


router = APIRouter()


@router.get("/profiles/{profile_id}", response_model=ApplicationListResponse)
def list_profile_applications(profile_id: str) -> ApplicationListResponse:
    if memory_store.get_profile(profile_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown profile_id: {profile_id}")
    applications = memory_store.list_applications(profile_id)
    return ApplicationListResponse(profile_id=profile_id, applications=applications)


@router.post("/{application_id}/status", response_model=ApplicationStatusUpdateResponse)
def update_application_status(
    application_id: str,
    request: ApplicationStatusUpdateRequest,
) -> ApplicationStatusUpdateResponse:
    try:
        application = memory_store.update_application_status(
            application_id=application_id,
            new_status=request.status,
            note=request.note,
        )
    except InvalidStatusTransitionError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    return ApplicationStatusUpdateResponse(
        application=application,
        message=f"Application {application_id} moved to {request.status}.",
    )


def _export(application_id: str, kind: str, fmt: str) -> Response:
    application = memory_store.get_application(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail=f"Unknown application_id: {application_id}")
    profile = memory_store.get_profile(application.profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile for this application no longer exists.")
    if kind == "resume":
        markdown = tailored_resume_markdown(profile, application)
    elif kind == "interview-prep":
        markdown = interview_prep_markdown(profile, application)
    else:
        markdown = cover_letter_markdown(profile, application)
    filename = export_filename(application, kind, fmt)
    if fmt == "pdf":
        return Response(
            content=markdown_to_pdf(markdown),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    if fmt == "docx":
        return Response(
            content=markdown_to_docx(markdown),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{application_id}/export/resume.docx")
def export_resume_docx(application_id: str) -> Response:
    return _export(application_id, "resume", "docx")


@router.get("/{application_id}/export/resume.md")
def export_resume_markdown(application_id: str) -> Response:
    return _export(application_id, "resume", "md")


@router.get("/{application_id}/export/cover-letter.docx")
def export_cover_letter_docx(application_id: str) -> Response:
    return _export(application_id, "cover-letter", "docx")


@router.get("/{application_id}/export/cover-letter.md")
def export_cover_letter_markdown(application_id: str) -> Response:
    return _export(application_id, "cover-letter", "md")


@router.get("/{application_id}/export/resume.pdf")
def export_resume_pdf(application_id: str) -> Response:
    return _export(application_id, "resume", "pdf")


@router.get("/{application_id}/export/cover-letter.pdf")
def export_cover_letter_pdf(application_id: str) -> Response:
    return _export(application_id, "cover-letter", "pdf")


from pydantic import BaseModel


class NotesUpdateRequest(BaseModel):
    notes: str = ""


@router.post("/{application_id}/notes")
def update_notes(application_id: str, request: NotesUpdateRequest) -> dict:
    try:
        application = memory_store.update_application_notes(application_id, request.notes)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {"application": application.model_dump(), "message": "Notes saved."}


@router.get("/alerts/profiles/{profile_id}")
def profile_alerts(profile_id: str) -> dict:
    """Follow-up reminders computed from tracker state."""
    from datetime import UTC, datetime, timedelta

    if memory_store.get_profile(profile_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown profile_id: {profile_id}")
    now = datetime.now(UTC)
    alerts: list[dict] = []
    for app in memory_store.list_applications(profile_id):
        try:
            updated = datetime.fromisoformat(app.updated_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        age_days = (now - updated).days
        if app.status == "applied" and age_days >= 7:
            alerts.append({
                "type": "follow_up", "application_id": app.application_id,
                "message": f"No update from {app.job.company} in {age_days} days. Consider a polite follow-up.",
            })
        elif app.status == "interviewing":
            alerts.append({
                "type": "interview", "application_id": app.application_id,
                "message": f"Interview stage at {app.job.company}. Download your interview prep.",
            })
        elif app.status == "evaluated" and app.recommendation == "apply":
            alerts.append({
                "type": "ready", "application_id": app.application_id,
                "message": f"{app.job.title} at {app.job.company} is a strong fit and not yet approved.",
            })
    return {"profile_id": profile_id, "alerts": alerts}


@router.get("/{application_id}/export/interview-prep.md")
def export_interview_prep(application_id: str) -> Response:
    return _export(application_id, "interview-prep", "md")
