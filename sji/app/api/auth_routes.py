# POST /api/auth/login
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import create_token, verify_password
from app.database import get_db
from app.models import User
from app.schemas import LoginIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def to_user_out(user: User) -> UserOut:
    employee = user.employee
    return UserOut(
        id=user.id,
        login=user.login,
        role=user.role,
        employee_id=employee.id,
        full_name=employee.full_name,
        position=employee.position,
        department_id=employee.department_id,
        department_name=employee.department.name,
    )


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.login == data.login).first()
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Неверный логин или пароль")
    return TokenOut(access_token=create_token(user), user=to_user_out(user))