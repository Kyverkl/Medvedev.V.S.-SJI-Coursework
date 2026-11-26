# Подразделения и сотрудники (выбор ответственного).
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Department, Employee, User
from app.schemas import DepartmentOut, EmployeeOut

router = APIRouter(prefix="/api", tags=["staff"])


@router.get("/departments", response_model=list[DepartmentOut])
def departments(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Department).order_by(Department.name).all()
    return [DepartmentOut(id=row.id, name=row.name) for row in rows]


@router.get("/employees", response_model=list[EmployeeOut])
def employees(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Employee)
        .filter(Employee.is_archived.is_(False))
        .order_by(Employee.last_name)
        .all()
    )
    return [
        EmployeeOut(
            id=row.id,
            full_name=row.full_name,
            position=row.position,
            department_id=row.department_id,
            department_name=row.department.name,
        )
        for row in rows
    ]