import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import hash_password
from app.database import SessionLocal
from app.models import Department, Employee, Incident, StatusEvent, User


def run() -> None:
    db = SessionLocal()
    try:
        if db.query(User).first():
            print("Пользователи уже есть, ничего не добавляю")
            return

        dev = Department(name="Разработка ПО")
        qa = Department(name="Тестирование")
        db.add_all([dev, qa])
        db.flush()

        ivanov = Employee(
            personnel_number="1001",
            last_name="Иванов",
            first_name="Иван",
            middle_name="Иванович",
            position="Разработчик ПО",
            department_id=dev.id,
        )
        petrova = Employee(
            personnel_number="1002",
            last_name="Петрова",
            first_name="Мария",
            middle_name="Сергеевна",
            position="Тестировщик",
            department_id=qa.id,
        )
        sidorov = Employee(
            personnel_number="1003",
            last_name="Сидоров",
            first_name="Пётр",
            middle_name="Алексеевич",
            position="Руководитель группы",
            department_id=dev.id,
        )
        admin_emp = Employee(
            personnel_number="1000",
            last_name="Админов",
            first_name="Алексей",
            middle_name="Олегович",
            position="Администратор системы",
            department_id=dev.id,
        )
        db.add_all([ivanov, petrova, sidorov, admin_emp])
        db.flush()

        users = [
            User(login="admin", password_hash=hash_password("admin"), role="ADMIN", employee_id=admin_emp.id),
            User(login="operator", password_hash=hash_password("operator"), role="OPERATOR", employee_id=petrova.id),
            User(login="responsible", password_hash=hash_password("responsible"), role="RESPONSIBLE", employee_id=ivanov.id),
            User(login="manager", password_hash=hash_password("manager"), role="MANAGER", employee_id=sidorov.id),
        ]
        db.add_all(users)
        db.flush()
        by_login = {user.login: user for user in users}
        now = datetime.now().replace(microsecond=0)

        first = Incident(
            incident_date=now - timedelta(days=2, hours=3),
            place="Серверная, стойка A3",
            type="TECHNICAL",
            description="Отключилось питание стойки. Сервер журнала был недоступен около 20 минут.",
            status="IN_PROGRESS",
            responsible_id=ivanov.id,
            created_at=now - timedelta(days=2),
        )
        second = Incident(
            incident_date=now - timedelta(days=1, hours=1),
            place="Кабинет 214",
            type="ORGANIZATIONAL",
            description="Сотрудник не передал смену. Инцидент предыдущей смены не был записан.",
            status="NEW",
            responsible_id=petrova.id,
            created_at=now - timedelta(days=1),
        )
        db.add_all([first, second])
        db.flush()
        db.add_all(
            [
                StatusEvent(
                    incident_id=first.id,
                    status="NEW",
                    changed_by=by_login["operator"].id,
                    changed_at=first.created_at,
                    comment="Инцидент зарегистрирован",
                ),
                StatusEvent(
                    incident_id=first.id,
                    status="IN_PROGRESS",
                    changed_by=by_login["responsible"].id,
                    changed_at=now - timedelta(days=1),
                    comment="Принял в работу, проверяю питание",
                ),
                StatusEvent(
                    incident_id=second.id,
                    status="NEW",
                    changed_by=by_login["operator"].id,
                    changed_at=second.created_at,
                    comment="Инцидент зарегистрирован",
                ),
            ]
        )
        db.commit()
        print("Демо-данные записаны")
    finally:
        db.close()


if __name__ == "__main__":
    run()