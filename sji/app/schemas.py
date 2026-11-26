from datetime import datetime

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    login: str
    password: str


class UserOut(BaseModel):
    id: int
    login: str
    role: str
    employee_id: int
    full_name: str
    position: str
    department_id: int
    department_name: str


class TokenOut(BaseModel):
    access_token: str
    user: UserOut


class DepartmentOut(BaseModel):
    id: int
    name: str


class EmployeeOut(BaseModel):
    id: int
    full_name: str
    position: str
    department_id: int
    department_name: str


class StatusEventOut(BaseModel):
    id: int
    status: str
    changed_at: datetime
    comment: str | None
    changed_by_name: str


class AttachmentOut(BaseModel):
    id: int
    file_name: str
    content_type: str
    size_bytes: int


class IncidentOut(BaseModel):
    id: int
    incident_date: datetime
    place: str
    type: str
    description: str
    status: str
    created_at: datetime
    responsible_id: int
    responsible_name: str
    responsible_position: str
    department_name: str


class IncidentDetail(IncidentOut):
    attachments: list[AttachmentOut]
    status_events: list[StatusEventOut]


class IncidentCreate(BaseModel):
    incident_date: datetime
    place: str = Field(min_length=1, max_length=200)
    type: str
    description: str = Field(min_length=1)
    responsible_id: int


class IncidentUpdate(BaseModel):
    place: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    responsible_id: int


class StatusChange(BaseModel):
    status: str
    comment: str | None = None