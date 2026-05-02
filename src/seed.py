from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from src.db import SessionLocal
from src.models import Attendance, AttendanceStatus, Batch, BatchStudent, BatchTrainer, Institution, Session, User, UserRole
from src.security import hash_password


def _user_by_email(db, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def run_seed() -> None:
    db = SessionLocal()
    try:
        inst_names = ["North Skills Institute", "Riverdale Technical Centre"]
        institutions = []
        for name in inst_names:
            existing = db.scalar(select(Institution).where(Institution.name == name))
            if existing:
                institutions.append(existing)
            else:
                institution = Institution(name=name)
                db.add(institution)
                db.flush()
                institutions.append(institution)

        trainer_specs = [
            ("Trainer One", "trainer1@example.com", institutions[0].id),
            ("Trainer Two", "trainer2@example.com", institutions[0].id),
            ("Trainer Three", "trainer3@example.com", institutions[1].id),
            ("Trainer Four", "trainer4@example.com", institutions[1].id),
        ]
        trainers: list[User] = []
        for name, email, institution_id in trainer_specs:
            user = _user_by_email(db, email)
            if not user:
                user = User(
                    name=name,
                    email=email,
                    hashed_password=hash_password("password123"),
                    role=UserRole.trainer,
                    institution_id=institution_id,
                )
                db.add(user)
                db.flush()
            trainers.append(user)

        students: list[User] = []
        for i in range(1, 16):
            email = f"student{i}@example.com"
            user = _user_by_email(db, email)
            if not user:
                user = User(
                    name=f"Student {i}",
                    email=email,
                    hashed_password=hash_password("password123"),
                    role=UserRole.student,
                    institution_id=None,
                )
                db.add(user)
                db.flush()
            students.append(user)

        institution_users = [
            ("Institution Admin A", "institution1@example.com", institutions[0].id),
            ("Institution Admin B", "institution2@example.com", institutions[1].id),
        ]
        for name, email, institution_id in institution_users:
            user = _user_by_email(db, email)
            if not user:
                db.add(
                    User(
                        name=name,
                        email=email,
                        hashed_password=hash_password("password123"),
                        role=UserRole.institution,
                        institution_id=institution_id,
                    )
                )

        for name, email, role in [
            ("Programme Manager", "pm@example.com", UserRole.programme_manager),
            ("Monitoring Officer", "mo@example.com", UserRole.monitoring_officer),
        ]:
            user = _user_by_email(db, email)
            if not user:
                db.add(
                    User(
                        name=name,
                        email=email,
                        hashed_password=hash_password("password123"),
                        role=role,
                        institution_id=None,
                    )
                )

        batch_specs = [
            ("Batch Alpha", institutions[0].id),
            ("Batch Beta", institutions[0].id),
            ("Batch Gamma", institutions[1].id),
        ]
        batches: list[Batch] = []
        for name, institution_id in batch_specs:
            batch = db.scalar(select(Batch).where(Batch.name == name))
            if not batch:
                batch = Batch(name=name, institution_id=institution_id)
                db.add(batch)
                db.flush()
            batches.append(batch)

        trainer_assignments = [
            (batches[0].id, trainers[0].id),
            (batches[0].id, trainers[1].id),
            (batches[1].id, trainers[1].id),
            (batches[2].id, trainers[2].id),
            (batches[2].id, trainers[3].id),
        ]
        for batch_id, trainer_id in trainer_assignments:
            existing = db.scalar(
                select(BatchTrainer).where(
                    BatchTrainer.batch_id == batch_id,
                    BatchTrainer.trainer_id == trainer_id,
                )
            )
            if not existing:
                db.add(BatchTrainer(batch_id=batch_id, trainer_id=trainer_id))

        for idx, student in enumerate(students):
            batch = batches[idx % len(batches)]
            existing = db.scalar(
                select(BatchStudent).where(
                    BatchStudent.batch_id == batch.id,
                    BatchStudent.student_id == student.id,
                )
            )
            if not existing:
                db.add(BatchStudent(batch_id=batch.id, student_id=student.id))

        sessions: list[Session] = []
        base_date = date.today() - timedelta(days=4)
        for i in range(8):
            batch = batches[i % len(batches)]
            trainer = trainers[i % len(trainers)]
            title = f"Seed Session {i + 1}"
            session = db.scalar(select(Session).where(Session.title == title))
            if not session:
                session = Session(
                    batch_id=batch.id,
                    trainer_id=trainer.id,
                    title=title,
                    date=base_date + timedelta(days=i),
                    start_time=time(9, 0),
                    end_time=time(10, 30),
                    created_at=datetime.now(timezone.utc),
                )
                db.add(session)
                db.flush()
            sessions.append(session)

        status_cycle = [AttendanceStatus.present, AttendanceStatus.absent, AttendanceStatus.late]
        batch_students = db.execute(select(BatchStudent)).scalars().all()
        for session in sessions:
            eligible_students = [bs.student_id for bs in batch_students if bs.batch_id == session.batch_id]
            for idx, student_id in enumerate(eligible_students):
                existing = db.scalar(
                    select(Attendance).where(
                        Attendance.session_id == session.id,
                        Attendance.student_id == student_id,
                    )
                )
                if existing:
                    continue
                marked_at = datetime.combine(session.date, time(9, 15), tzinfo=timezone.utc)
                db.add(
                    Attendance(
                        session_id=session.id,
                        student_id=student_id,
                        status=status_cycle[(session.id + idx) % len(status_cycle)],
                        marked_at=marked_at,
                    )
                )

        db.commit()
        print("Seed data inserted/verified successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
