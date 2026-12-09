from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_user_permissions, require_permission
from app.db.session import get_db
from app.models import FtwQuestion, FtwSubmission, User

router = APIRouter()


@router.get("/analytics/overview")
def get_analytics_overview(
    check_date: Optional[date] = None,
    current_user: User = Depends(require_permission("dashboard:view", "ftw:view_team", "ftw:view_all")),
    db: Session = Depends(get_db),
):
    target_date = check_date or date.today()
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms

    emp_q = db.query(User).options(joinedload(User.department)).filter(User.is_active.is_(True))
    sub_q = (
        db.query(FtwSubmission)
        .options(
            joinedload(FtwSubmission.employee),
            joinedload(FtwSubmission.department),
            joinedload(FtwSubmission.site),
            joinedload(FtwSubmission.supervisor),
        )
        .filter(FtwSubmission.check_date == target_date)
    )

    if not can_view_all:
        conds = [User.supervisor_id == current_user.id, User.id == current_user.id]
        if current_user.department_id:
            conds.append(User.department_id == current_user.department_id)
        emp_q = emp_q.filter(or_(*conds))
        team_ids = [u.id for u in emp_q.all()]
        sub_q = sub_q.filter(
            or_(FtwSubmission.supervisor_id == current_user.id, FtwSubmission.employee_id.in_(team_ids))
        )
        employees = emp_q.all()
    else:
        employees = emp_q.all()

    today_subs = sub_q.order_by(FtwSubmission.created_at.desc()).all()
    submitted_emp_ids = {s.employee_id for s in today_subs}

    fit_count = sum(1 for s in today_subs if s.fitness_status == "FIT")
    obs_count = sum(1 for s in today_subs if s.fitness_status == "OBSERVATION")
    unfit_count = sum(1 for s in today_subs if s.fitness_status == "UNFIT")
    pending_reviews = sum(1 for s in today_subs if s.review_status == "PENDING_REVIEW")

    total_emp = len(employees)
    checked_emp = len(submitted_emp_ids)
    compliance_pct = round((checked_emp / total_emp) * 100, 1) if total_emp else 0.0

    risk_flag_counts: dict[str, int] = {}
    for s in today_subs:
        for flag in s.risk_flags or []:
            risk_flag_counts[flag] = risk_flag_counts.get(flag, 0) + 1

    active_questions = db.query(FtwQuestion).filter(FtwQuestion.is_active.is_(True)).count()
    total_questions = db.query(FtwQuestion).count()

    alerts = [
        {
            "id": s.id,
            "submission_number": s.submission_number,
            "employee_code": s.employee.employee_code if s.employee else "-",
            "employee_name": s.employee.full_name if s.employee else "-",
            "department_name": s.department.name if s.department else "-",
            "supervisor_name": s.supervisor.full_name if s.supervisor else "-",
            "check_time": s.check_time,
            "shift": s.shift,
            "sleep_hours": s.sleep_hours,
            "fitness_status": s.fitness_status,
            "risk_flags": s.risk_flags or [],
            "review_status": s.review_status,
        }
        for s in today_subs
        if s.fitness_status in ("UNFIT", "OBSERVATION")
    ][:8]

    missing_employees = [
        {
            "id": u.id,
            "employee_code": u.employee_code,
            "full_name": u.full_name,
            "department_name": u.department.name if u.department else "-",
        }
        for u in employees
        if u.id not in submitted_emp_ids
    ][:8]

    return {
        "check_date": target_date.isoformat(),
        "scope": "ALL_SITE" if can_view_all else "MY_TEAM",
        "kpis": {
            "total_employees": total_emp,
            "checked_today": checked_emp,
            "missing_today": max(0, total_emp - checked_emp),
            "compliance_rate": compliance_pct,
            "fit_count": fit_count,
            "observation_count": obs_count,
            "unfit_count": unfit_count,
            "pending_reviews": pending_reviews,
            "active_questions": active_questions,
            "total_questions": total_questions,
        },
        "risk_breakdown": [
            {"category": k, "count": v}
            for k, v in sorted(risk_flag_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "attention_cases": alerts,
        "missing_employees": missing_employees,
    }


@router.get("/search")
def global_search(
    q: str = Query(min_length=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    like = f"%{q.strip()}%"
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms
    results = []

    sub_q = (
        db.query(FtwSubmission)
        .options(joinedload(FtwSubmission.employee))
        .join(User, FtwSubmission.employee_id == User.id)
        .filter(
            or_(
                FtwSubmission.submission_number.ilike(like),
                User.full_name.ilike(like),
                User.employee_code.ilike(like),
            )
        )
    )
    if not can_view_all:
        sub_q = sub_q.filter(
            or_(
                FtwSubmission.employee_id == current_user.id,
                FtwSubmission.supervisor_id == current_user.id,
            )
        )
    for s in sub_q.order_by(FtwSubmission.created_at.desc()).limit(5).all():
        results.append(
            {
                "type": "FTW",
                "target_tab": "monitoring",
                "title": f"{s.submission_number} — {s.employee.full_name if s.employee else '-'}",
                "subtitle": f"{s.check_date.isoformat()} {s.check_time} • {s.fitness_status} • {s.review_status}",
                "term": s.submission_number,
            }
        )

    if "*" in perms or "ftw:master_manage" in perms:
        for mq in (
            db.query(FtwQuestion)
            .filter(
                or_(
                    FtwQuestion.code.ilike(like),
                    FtwQuestion.text_en.ilike(like),
                    FtwQuestion.text_id.ilike(like),
                )
            )
            .limit(4)
            .all()
        ):
            results.append(
                {
                    "type": "QUESTION",
                    "target_tab": "questions",
                    "title": f"{mq.code} — {mq.text_en[:60]}",
                    "subtitle": f"{mq.category} • {'Active' if mq.is_active else 'Inactive'}",
                    "term": mq.code,
                }
            )

    return {"items": results[:10]}
