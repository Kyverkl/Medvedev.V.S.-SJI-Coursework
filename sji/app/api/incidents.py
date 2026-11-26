from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import (
    INCIDENT_STATUSES,
    INCIDENT_TYPES,
    Attachment,
    Employee,
    Incident,
    StatusEvent,
    User,
)
from app.schemas import (
    AttachmentOut,
    IncidentCreate,
    IncidentDetail,
    IncidentOut,
    IncidentUpdate,
    StatusChange,
    StatusEventOut,
)

router = APIRouter(prefix="/api", tags=["incidents"])


def base_query(db: Session, user: User):
    query = db.query(Incident).join(Incident.responsible).options(
        joinedload(Incident.responsible).joinedload(Employee.department)
    )
    if user.role == "RESPONSIBLE":
        query = query.filter(Incident.responsible_id == user.employee_id)
    elif user.role == "MANAGER":
        query = query.filter(Employee.department_id == user.employee.department_id)
    return query


def to_out(row: Incident) -> IncidentOut:
    person = row.responsible
    return IncidentOut(
        id=row.id,
        incident_date=row.incident_date,
        place=row.place,
        type=row.type,
        description=row.description,
        status=row.status,
        created_at=row.created_at,
        responsible_id=person.id,
        responsible_name=person.full_name,
        responsible_position=person.position,
        department_name=person.department.name,
    )


def get_visible(db: Session, user: User, incident_id: int) -> Incident:
    row = base_query(db, user).filter(Incident.id == incident_id).first()
    if row is None:
        raise HTTPException(404, "Инцидент не найден")
    return row


@router.get("/incidents", response_model=list[IncidentOut])
def list_incidents(
    status: str | None = None,
    type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = base_query(db, user)
    if status:
        query = query.filter(Incident.status == status)
    if type:
        query = query.filter(Incident.type == type)
    if date_from:
        query = query.filter(Incident.incident_date >= date_from)
    if date_to:
        query = query.filter(Incident.incident_date <= date_to)
    rows = query.order_by(Incident.incident_date.desc()).all()
    return [to_out(row) for row in rows]


@router.get("/incidents/{incident_id}", response_model=IncidentDetail)
def incident_detail(
    incident_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = get_visible(db, user, incident_id)
    events = (
        db.query(StatusEvent)
        .filter(StatusEvent.incident_id == row.id)
        .order_by(StatusEvent.changed_at)
        .all()
    )
    history = []
    for event in events:
        actor = db.get(User, event.changed_by)
        name = actor.employee.full_name if actor else "—"
        history.append(
            StatusEventOut(
                id=event.id,
                status=event.status,
                changed_at=event.changed_at,
                comment=event.comment,
                changed_by_name=name,
            )
        )
    files = [
        AttachmentOut(
            id=item.id,
            file_name=item.file_name,
            content_type=item.content_type,
            size_bytes=item.size_bytes,
        )
        for item in row.attachments
    ]
    data = to_out(row).model_dump()
    return IncidentDetail(**data, attachments=files, status_events=history)


@router.post("/incidents", response_model=IncidentDetail)
def create_incident(
    data: IncidentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in ("ADMIN", "OPERATOR"):
        raise HTTPException(403, "Регистрировать инцидент может оператор или администратор")
    if data.type not in INCIDENT_TYPES:
        raise HTTPException(400, "Неизвестный тип инцидента")
    if data.incident_date > datetime.now():
        raise HTTPException(400, "Дата инцидента не может быть в будущем")
    person = db.get(Employee, data.responsible_id)
    if person is None or person.is_archived:
        raise HTTPException(400, "Ответственный не найден")

    row = Incident(
        incident_date=data.incident_date,
        place=data.place.strip(),
        type=data.type,
        description=data.description.strip(),
        status="NEW",
        responsible_id=person.id,
        created_at=datetime.now(),
    )
    db.add(row)
    db.flush()
    db.add(
        StatusEvent(
            incident_id=row.id,
            status="NEW",
            changed_by=user.id,
            changed_at=row.created_at,
            comment="Инцидент зарегистрирован",
        )
    )
    db.commit()
    return incident_detail(row.id, user, db)


@router.patch("/incidents/{incident_id}", response_model=IncidentDetail)
def update_incident(
    incident_id: int,
    data: IncidentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in ("ADMIN", "OPERATOR"):
        raise HTTPException(403, "Исправлять сведения может оператор или администратор")
    row = get_visible(db, user, incident_id)
    person = db.get(Employee, data.responsible_id)
    if person is None or person.is_archived:
        raise HTTPException(400, "Ответственный не найден")
    row.place = data.place.strip()
    row.description = data.description.strip()
    row.responsible_id = person.id
    db.add(
        StatusEvent(
            incident_id=row.id,
            status=row.status,
            changed_by=user.id,
            changed_at=datetime.now(),
            comment="Изменены место, обстоятельства или ответственный",
        )
    )
    db.commit()
    return incident_detail(row.id, user, db)


@router.post("/incidents/{incident_id}/status", response_model=IncidentDetail)
def change_status(
    incident_id: int,
    data: StatusChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.status not in INCIDENT_STATUSES:
        raise HTTPException(400, "Неизвестный статус")
    row = get_visible(db, user, incident_id)
    if user.role == "RESPONSIBLE" and row.responsible_id != user.employee_id:
        raise HTTPException(403, "Недостаточно прав")
    row.status = data.status
    db.add(
        StatusEvent(
            incident_id=row.id,
            status=data.status,
            changed_by=user.id,
            changed_at=datetime.now(),
            comment=(data.comment or "").strip() or None,
        )
    )
    db.commit()
    return incident_detail(row.id, user, db)


@router.delete("/incidents/{incident_id}", status_code=204)
def delete_incident(
    incident_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "ADMIN":
        raise HTTPException(403, "Удалять инцидент может только администратор")
    row = get_visible(db, user, incident_id)
    for item in list(row.attachments):
        path = Path(settings.files_dir) / item.storage_key
        if path.is_file():
            path.unlink()
        db.delete(item)
    db.query(StatusEvent).filter(StatusEvent.incident_id == row.id).delete()
    db.delete(row)
    db.commit()


@router.get("/reports/incidents.csv")
def report_csv(
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = base_query(db, user)
    if date_from:
        query = query.filter(Incident.incident_date >= date_from)
    if date_to:
        query = query.filter(Incident.incident_date <= date_to)
    rows = query.order_by(Incident.incident_date).all()
    lines = ["Номер;Дата;Место;Тип;Статус;Ответственный;Должность;Подразделение;Обстоятельства"]
    for row in rows:
        person = row.responsible
        text = row.description.replace(";", ",").replace("\n", " ")
        lines.append(
            ";".join(
                [
                    str(row.id),
                    row.incident_date.strftime("%d.%m.%Y %H:%M"),
                    row.place,
                    row.type,
                    row.status,
                    person.full_name,
                    person.position,
                    person.department.name,
                    text,
                ]
            )
        )
    body = "\ufeff" + "\n".join(lines)
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=incidents.csv"},
    )