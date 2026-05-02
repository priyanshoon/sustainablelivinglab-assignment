from datetime import datetime, timedelta, timezone

from jose import jwt


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_student_signup_and_login_returns_valid_jwt(client):
    signup_response = client.post(
        "/auth/signup",
        json={
            "name": "Student One",
            "email": "student1@example.com",
            "password": "password123",
            "role": "student",
        },
    )
    assert signup_response.status_code == 201
    signup_token = signup_response.json()["token"]["access_token"]

    signup_payload = jwt.decode(signup_token, "test-secret-key", algorithms=["HS256"])
    assert signup_payload["role"] == "student"
    assert signup_payload["token_use"] == "login"
    assert "user_id" in signup_payload
    assert "iat" in signup_payload
    assert "exp" in signup_payload

    login_response = client.post(
        "/auth/login",
        json={"email": "student1@example.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    login_token = login_response.json()["access_token"]
    login_payload = jwt.decode(login_token, "test-secret-key", algorithms=["HS256"])
    assert login_payload["role"] == "student"


def test_trainer_can_create_session(client):
    institution_response = client.post("/institutions", json={"name": "Inst A"})
    assert institution_response.status_code == 201
    institution_id = institution_response.json()["id"]

    trainer_signup = client.post(
        "/auth/signup",
        json={
            "name": "Trainer One",
            "email": "trainer1@example.com",
            "password": "password123",
            "role": "trainer",
            "institution_id": institution_id,
        },
    )
    assert trainer_signup.status_code == 201
    trainer_token = trainer_signup.json()["token"]["access_token"]

    batch_response = client.post(
        "/batches",
        json={"name": "Batch A", "institution_id": institution_id},
        headers=auth_headers(trainer_token),
    )
    assert batch_response.status_code == 201
    batch_id = batch_response.json()["id"]

    session_response = client.post(
        "/sessions",
        json={
            "batch_id": batch_id,
            "title": "Python Basics",
            "date": datetime.now(timezone.utc).date().isoformat(),
            "start_time": "09:00:00",
            "end_time": "10:00:00",
        },
        headers=auth_headers(trainer_token),
    )

    assert session_response.status_code == 201
    assert session_response.json()["batch_id"] == batch_id


def test_student_can_mark_own_attendance(client):
    institution_response = client.post("/institutions", json={"name": "Inst B"})
    assert institution_response.status_code == 201
    institution_id = institution_response.json()["id"]

    trainer_signup = client.post(
        "/auth/signup",
        json={
            "name": "Trainer Two",
            "email": "trainer2@example.com",
            "password": "password123",
            "role": "trainer",
            "institution_id": institution_id,
        },
    )
    trainer_token = trainer_signup.json()["token"]["access_token"]

    student_signup = client.post(
        "/auth/signup",
        json={
            "name": "Student Two",
            "email": "student2@example.com",
            "password": "password123",
            "role": "student",
        },
    )
    student_token = student_signup.json()["token"]["access_token"]

    batch_response = client.post(
        "/batches",
        json={"name": "Batch B", "institution_id": institution_id},
        headers=auth_headers(trainer_token),
    )
    batch_id = batch_response.json()["id"]

    invite_response = client.post(
        f"/batches/{batch_id}/invite",
        headers=auth_headers(trainer_token),
    )
    invite_token = invite_response.json()["token"]

    join_response = client.post(
        "/batches/join",
        json={"token": invite_token},
        headers=auth_headers(student_token),
    )
    assert join_response.status_code == 201

    now = datetime.now(timezone.utc)
    start_time = (now - timedelta(minutes=30)).time().replace(microsecond=0).isoformat()
    end_time = (now + timedelta(minutes=30)).time().replace(microsecond=0).isoformat()

    session_response = client.post(
        "/sessions",
        json={
            "batch_id": batch_id,
            "title": "Live Session",
            "date": now.date().isoformat(),
            "start_time": start_time,
            "end_time": end_time,
        },
        headers=auth_headers(trainer_token),
    )
    session_id = session_response.json()["id"]

    mark_response = client.post(
        "/attendance/mark",
        json={"session_id": session_id, "status": "present"},
        headers=auth_headers(student_token),
    )
    assert mark_response.status_code == 201
    assert mark_response.json()["session_id"] == session_id
    assert mark_response.json()["status"] == "present"


def test_post_monitoring_attendance_returns_405(client):
    response = client.post("/monitoring/attendance")
    assert response.status_code == 405


def test_protected_endpoint_without_token_returns_401(client):
    response = client.post("/batches", json={"name": "Batch Z", "institution_id": 1})
    assert response.status_code == 401
