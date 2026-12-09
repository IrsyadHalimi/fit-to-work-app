from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.db.seed import seed_all
from app.db.session import SessionLocal
from app.main import app

client = TestClient(app)


def _login(email: str, password: str = "password123") -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_auth_refresh_and_readable_422():
    auth = _login("employee1@mining.co.id")
    assert auth["user"]["email"] == "employee1@mining.co.id"
    assert auth["user"]["supervisor_name"] == "Bambang Sutrisno"

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["access_token"]

    # Reusing rotated refresh token must fail
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": auth["refresh_token"]})
    assert reused.status_code == 401

    # Readable 422 validation error
    bad = client.post("/api/v1/auth/login", json={"email": "a"})
    assert bad.status_code == 422
    assert isinstance(bad.json()["detail"], str)


def test_seeder_idempotency():
    with SessionLocal() as db:
        seed_all(db)
        seed_all(db)


def test_random_quiz_active_only_and_bilingual_master_crud():
    hse = _login("hse.manager@mining.co.id")
    emp = _login("employee1@mining.co.id")

    # 1. Employee cannot manage master questions
    denied = client.post(
        "/api/v1/ftw/questions",
        headers=_headers(emp["access_token"]),
        json={"code": "FTW-DENY", "category": "FATIGUE", "text_en": "Blocked?", "text_id": "Ditolak?"},
    )
    assert denied.status_code == 403

    # 2. HSE Manager inspects master questions (active & inactive)
    q_list = client.get("/api/v1/ftw/questions", headers=_headers(hse["access_token"])).json()
    assert q_list["total"] >= 12
    inactive_q_ids = {q["id"] for q in q_list["items"] if not q["is_active"]}
    inactive_opt_ids = {
        o["id"] for q in q_list["items"] for o in q["options"] if not o["is_active"]
    }
    assert len(inactive_q_ids) >= 2
    assert len(inactive_opt_ids) >= 1

    # 3. Call /daily-quiz 12 times and confirm:
    #    - ZERO inactive questions ever appear
    #    - ZERO inactive options ever appear
    #    - Question order/selection & option order are genuinely randomized
    #    - Risk level/points are NOT leaked to quiz taker
    seen_question_orders = set()
    seen_option_orders = set()
    for _ in range(12):
        quiz = client.get("/api/v1/ftw/daily-quiz", headers=_headers(emp["access_token"]))
        assert quiz.status_code == 200, quiz.text
        data = quiz.json()
        assert len(data["questions"]) == data["questions_per_session"]
        q_tuple = tuple(q["id"] for q in data["questions"])
        seen_question_orders.add(q_tuple)

        for q in data["questions"]:
            assert q["id"] not in inactive_q_ids
            assert q["text_en"] and q["text_id"]
            assert len(q["options"]) >= 2
            seen_option_orders.add((q["id"], tuple(o["id"] for o in q["options"])))
            for o in q["options"]:
                assert o["id"] not in inactive_opt_ids
                assert "risk_level" not in o
                assert "risk_points" not in o
                assert o["label_en"] and o["label_id"]

    assert len(seen_question_orders) > 1, "Questions should randomize across sessions!"
    assert len(seen_option_orders) > len({x[0] for x in seen_option_orders}), "Answer choices should shuffle!"

    # 4. HSE Manager creates a new bilingual question + options, then toggles inactive
    unique_code = f"FTW-T{date.today().strftime('%d%m')}"
    existing = client.get(
        "/api/v1/ftw/questions", params={"search": unique_code}, headers=_headers(hse["access_token"])
    ).json()["items"]
    for ex in existing:
        client.delete(f"/api/v1/ftw/questions/{ex['id']}", headers=_headers(hse["access_token"]))

    created = client.post(
        "/api/v1/ftw/questions",
        headers=_headers(hse["access_token"]),
        json={
            "code": unique_code,
            "category": "FATIGUE",
            "text_en": "Do you experience eye strain right now?",
            "text_id": "Apakah mata Anda terasa lelah saat ini?",
            "is_active": True,
            "options": [
                {"label_en": "No eye strain", "label_id": "Tidak lelah", "risk_level": "SAFE", "risk_points": 0, "is_active": True},
                {"label_en": "Severe eye strain", "label_id": "Sangat lelah", "risk_level": "UNFIT", "risk_points": 45, "is_active": True},
            ],
        },
    )
    assert created.status_code == 201, created.text
    qid = created.json()["id"]
    opt_id = created.json()["options"][0]["id"]

    # Toggle option inactive
    upd_opt = client.patch(
        f"/api/v1/ftw/options/{opt_id}",
        headers=_headers(hse["access_token"]),
        json={"is_active": False},
    )
    assert upd_opt.status_code == 200
    assert upd_opt.json()["is_active"] is False

    # Cleanup test question
    del_res = client.delete(f"/api/v1/ftw/questions/{qid}", headers=_headers(hse["access_token"]))
    assert del_res.status_code == 204


def test_submission_fatigue_detection_superior_visibility_and_review():
    emp = _login("employee1@mining.co.id")
    sup = _login("superior.ops@mining.co.id")
    hse = _login("hse.manager@mining.co.id")

    # Use a dedicated test date so repeated pytest runs remain clean
    test_dt = (date.today() + timedelta(days=3)).isoformat()

    # Fetch master Q01 & Q02 to construct deterministic UNFIT answers
    masters = client.get("/api/v1/ftw/questions", headers=_headers(hse["access_token"])).json()["items"]
    q01 = next(q for q in masters if q["code"] == "FTW-Q01")
    q02 = next(q for q in masters if q["code"] == "FTW-Q02")
    unfit_opt1 = next(o for o in q01["options"] if o["risk_level"] == "UNFIT" and o["is_active"])
    safe_opt2 = next(o for o in q02["options"] if o["risk_level"] == "SAFE" and o["is_active"])

    # Submit daily FTW as Employee 1 (SHIFT_2 to avoid colliding with repeated runs)
    payload = {
        "check_date": test_dt,
        "check_time": "18:15",
        "shift": "SHIFT_2",
        "language_used": "ID",
        "sleep_hours": 3.5,
        "employee_notes": "Kurang tidur semalam dan agak pusing.",
        "answers": [
            {
                "question_id": q01["id"],
                "option_id": unfit_opt1["id"],
                "display_order": 1,
                "option_order_shown": [unfit_opt1["id"]],
            },
            {
                "question_id": q02["id"],
                "option_id": safe_opt2["id"],
                "display_order": 2,
                "option_order_shown": [safe_opt2["id"]],
            },
        ],
    }

    # Check if already submitted on test_dt (if test re-ran same day)
    sub_res = client.post("/api/v1/ftw/submissions", headers=_headers(emp["access_token"]), json=payload)
    if sub_res.status_code == 409:
        # Already exists from an earlier run; fetch it
        existing = client.get(
            "/api/v1/ftw/submissions",
            params={"check_date": test_dt, "scope": "mine"},
            headers=_headers(emp["access_token"]),
        ).json()["items"]
        sub = existing[0]
    else:
        assert sub_res.status_code == 201, sub_res.text
        sub = sub_res.json()

    assert sub["fitness_status"] == "UNFIT"
    assert "FATIGUE" in sub["risk_flags"]
    assert sub["supervisor_name"] == "Bambang Sutrisno"

    # Duplicate check must return 409
    dup = client.post("/api/v1/ftw/submissions", headers=_headers(emp["access_token"]), json=payload)
    assert dup.status_code == 409

    # Employee cannot review their own submission
    emp_rev = client.post(
        f"/api/v1/ftw/submissions/{sub['id']}/review",
        headers=_headers(emp["access_token"]),
        json={"review_status": "CLEARED_TO_WORK"},
    )
    assert emp_rev.status_code == 403

    # Superior sees subordinate's submission and marks SENT_TO_CLINIC
    team_list = client.get(
        "/api/v1/ftw/submissions",
        params={"check_date": test_dt, "scope": "team"},
        headers=_headers(sup["access_token"]),
    )
    assert team_list.status_code == 200
    assert any(item["id"] == sub["id"] for item in team_list.json()["items"])

    rev = client.post(
        f"/api/v1/ftw/submissions/{sub['id']}/review",
        headers=_headers(sup["access_token"]),
        json={"review_status": "SENT_TO_CLINIC", "review_notes": "Directed to site clinic for fatigue & vitals check."},
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["review_status"] == "SENT_TO_CLINIC"
    assert rev.json()["reviewed_by_name"] == "Bambang Sutrisno"

    # Analytics & Missing Today & CSV Export work for HSE Manager
    an = client.get("/api/v1/analytics/overview", headers=_headers(hse["access_token"]))
    assert an.status_code == 200
    assert "kpis" in an.json()

    miss = client.get("/api/v1/ftw/missing-today", headers=_headers(sup["access_token"]))
    assert miss.status_code == 200
    assert "missing_employees" in miss.json()

    csv_res = client.get("/api/v1/ftw/submissions/export", headers=_headers(hse["access_token"]))
    assert csv_res.status_code == 200
    assert "FTW #" in csv_res.text


def test_admin_edit_user_and_password_revocation():
    adm = _login("admin@mining.co.id")
    emp = _login("employee3@mining.co.id")
    old_refresh = emp["refresh_token"]
    emp_id = emp["user"]["id"]

    # Admin updates phone and changes password
    upd = client.patch(
        f"/api/v1/users/{emp_id}",
        headers=_headers(adm["access_token"]),
        json={"phone": "0812-9999-8888", "password": "newpassword123"},
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "0812-9999-8888"

    # Old refresh token must be revoked
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert ref.status_code == 401

    # New password works
    new_login = _login("employee3@mining.co.id", "newpassword123")
    assert new_login["access_token"]

    # Restore demo password
    restore = client.patch(
        f"/api/v1/users/{emp_id}",
        headers=_headers(adm["access_token"]),
        json={"password": "password123"},
    )
    assert restore.status_code == 200
