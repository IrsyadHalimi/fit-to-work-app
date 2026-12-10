import csv
import io
import random
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, get_user_permissions, require_permission
from app.core.event_bus import publish_event
from app.db.session import get_db
from app.models import (
    FtwConfig,
    FtwQuestion,
    FtwQuestionOption,
    FtwSubmission,
    FtwSubmissionAnswer,
    User,
)
from app.schemas.common import PaginatedResponse, paginate
from app.schemas.ftw import (
    DailyQuizOut,
    FtwConfigOut,
    FtwConfigUpdate,
    FtwOptionCreate,
    FtwOptionOut,
    FtwOptionUpdate,
    FtwQuestionCreate,
    FtwQuestionOut,
    FtwQuestionUpdate,
    FtwReviewRequest,
    FtwSubmissionCreate,
    FtwSubmissionOut,
)

router = APIRouter()
_rng = random.SystemRandom()


def _get_or_create_config(db: Session) -> FtwConfig:
    cfg = db.query(FtwConfig).order_by(FtwConfig.created_at.desc()).first()
    if not cfg:
        cfg = FtwConfig(
            questions_per_session=5,
            shuffle_questions=True,
            shuffle_options=True,
            caution_score_threshold=15,
            unfit_score_threshold=35,
            min_sleep_hours_safe=6.0,
            min_sleep_hours_caution=4.5,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _serialize_question(q: FtwQuestion) -> dict:
    opts = q.options or []
    return {
        "id": q.id,
        "code": q.code,
        "category": q.category,
        "text_en": q.text_en,
        "text_id": q.text_id,
        "help_text_en": q.help_text_en,
        "help_text_id": q.help_text_id,
        "is_mandatory": q.is_mandatory,
        "is_active": q.is_active,
        "active_option_count": sum(1 for o in opts if o.is_active),
        "options": [
            {
                "id": o.id,
                "question_id": o.question_id,
                "label_en": o.label_en,
                "label_id": o.label_id,
                "risk_level": o.risk_level,
                "risk_points": o.risk_points,
                "is_active": o.is_active,
            }
            for o in opts
        ],
    }


def _serialize_submission(s: FtwSubmission) -> dict:
    return {
        "id": s.id,
        "submission_number": s.submission_number,
        "employee_id": s.employee_id,
        "employee_code": s.employee.employee_code if s.employee else "-",
        "employee_name": s.employee.full_name if s.employee else "-",
        "employee_position": s.employee.position_title if s.employee else None,
        "supervisor_id": s.supervisor_id,
        "supervisor_name": s.supervisor.full_name if s.supervisor else None,
        "site_id": s.site_id,
        "site_name": s.site.name if s.site else None,
        "department_id": s.department_id,
        "department_name": s.department.name if s.department else None,
        "check_date": s.check_date,
        "check_time": s.check_time,
        "shift": s.shift,
        "language_used": s.language_used,
        "sleep_hours": s.sleep_hours,
        "employee_notes": s.employee_notes,
        "total_risk_points": s.total_risk_points,
        "fitness_status": s.fitness_status,
        "risk_flags": s.risk_flags or [],
        "review_status": s.review_status,
        "reviewed_by_name": s.reviewed_by.full_name if s.reviewed_by else None,
        "reviewed_at": s.reviewed_at,
        "review_notes": s.review_notes,
        "answers": [
            {
                "id": a.id,
                "question_id": a.question_id,
                "option_id": a.option_id,
                "category": a.category,
                "question_text_en": a.question_text_en,
                "question_text_id": a.question_text_id,
                "selected_label_en": a.selected_label_en,
                "selected_label_id": a.selected_label_id,
                "risk_level": a.risk_level,
                "risk_points": a.risk_points,
                "display_order": a.display_order,
                "option_order_shown": a.option_order_shown or [],
            }
            for a in (s.answers or [])
        ],
        "created_at": s.created_at,
    }


def _load_submission(db: Session, sub_id: str) -> Optional[FtwSubmission]:
    return (
        db.query(FtwSubmission)
        .options(
            joinedload(FtwSubmission.employee),
            joinedload(FtwSubmission.supervisor),
            joinedload(FtwSubmission.reviewed_by),
            joinedload(FtwSubmission.site),
            joinedload(FtwSubmission.department),
            joinedload(FtwSubmission.answers),
        )
        .filter(FtwSubmission.id == sub_id)
        .first()
    )


def _next_submission_number(db: Session, check_date: date) -> str:
    prefix = f"FTW-{check_date.strftime('%Y%m')}-"
    existing = (
        db.query(FtwSubmission.submission_number)
        .filter(FtwSubmission.submission_number.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (num,) in existing:
        try:
            max_seq = max(max_seq, int(num.split("-")[-1]))
        except ValueError:
            pass
    return f"{prefix}{max_seq + 1:04d}"


def _visible_employee_ids_for_team(db: Session, current_user: User) -> list[str]:
    q = db.query(User.id).filter(User.is_active.is_(True))
    conds = [User.supervisor_id == current_user.id, User.id == current_user.id]
    if current_user.department_id:
        conds.append(User.department_id == current_user.department_id)
    rows = q.filter(or_(*conds)).all()
    return [r[0] for r in rows]


# ─── CONFIG ENDPOINTS ────────────────────────────────────────────────────────

@router.get("/config", response_model=FtwConfigOut)
def get_ftw_config(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_or_create_config(db)


@router.patch("/config", response_model=FtwConfigOut)
def update_ftw_config(
    payload: FtwConfigUpdate,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    cfg = _get_or_create_config(db)
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(cfg, k, v)
    if cfg.unfit_score_threshold <= cfg.caution_score_threshold:
        raise HTTPException(
            status_code=400,
            detail="Unfit score threshold must be greater than Caution score threshold.",
        )
    if cfg.min_sleep_hours_safe <= cfg.min_sleep_hours_caution:
        raise HTTPException(
            status_code=400,
            detail="Safe minimum sleep hours must be greater than Caution minimum sleep hours.",
        )
    db.commit()
    db.refresh(cfg)
    return cfg


# ─── MASTER QUESTIONS & ANSWER OPTIONS (EN/ID + ACTIVE/INACTIVE) ─────────────

@router.get("/questions", response_model=PaginatedResponse[FtwQuestionOut])
def list_master_questions(
    search: Optional[str] = None,
    category: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_permission("ftw:master_manage", "ftw:view_all")),
    db: Session = Depends(get_db),
):
    q = db.query(FtwQuestion).options(joinedload(FtwQuestion.options))
    if category:
        q = q.filter(FtwQuestion.category == category)
    if is_active is not None:
        q = q.filter(FtwQuestion.is_active == is_active)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                FtwQuestion.code.ilike(like),
                FtwQuestion.text_en.ilike(like),
                FtwQuestion.text_id.ilike(like),
            )
        )
    total = q.count()
    rows = q.order_by(FtwQuestion.code.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return paginate([_serialize_question(item) for item in rows], total, page, page_size)


@router.post("/questions", response_model=FtwQuestionOut, status_code=201)
def create_master_question(
    payload: FtwQuestionCreate,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(FtwQuestion).filter(FtwQuestion.code == code).first():
        raise HTTPException(status_code=409, detail=f"Question code '{code}' already exists.")

    q_obj = FtwQuestion(
        code=code,
        category=payload.category,
        text_en=payload.text_en.strip(),
        text_id=payload.text_id.strip(),
        help_text_en=payload.help_text_en.strip() if payload.help_text_en else None,
        help_text_id=payload.help_text_id.strip() if payload.help_text_id else None,
        is_mandatory=payload.is_mandatory,
        is_active=payload.is_active,
    )
    db.add(q_obj)
    db.flush()

    for opt in payload.options:
        db.add(
            FtwQuestionOption(
                question_id=q_obj.id,
                label_en=opt.label_en.strip(),
                label_id=opt.label_id.strip(),
                risk_level=opt.risk_level,
                risk_points=opt.risk_points,
                is_active=opt.is_active,
            )
        )
    db.commit()
    loaded = (
        db.query(FtwQuestion)
        .options(joinedload(FtwQuestion.options))
        .filter(FtwQuestion.id == q_obj.id)
        .first()
    )
    return _serialize_question(loaded)


@router.patch("/questions/{question_id}", response_model=FtwQuestionOut)
def update_master_question(
    question_id: str,
    payload: FtwQuestionUpdate,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    q_obj = (
        db.query(FtwQuestion)
        .options(joinedload(FtwQuestion.options))
        .filter(FtwQuestion.id == question_id)
        .first()
    )
    if not q_obj:
        raise HTTPException(status_code=404, detail="Master question not found.")

    data = payload.model_dump(exclude_unset=True)
    if "code" in data and data["code"]:
        new_code = data["code"].strip().upper()
        if db.query(FtwQuestion).filter(FtwQuestion.code == new_code, FtwQuestion.id != q_obj.id).first():
            raise HTTPException(status_code=409, detail=f"Question code '{new_code}' already exists.")
        data["code"] = new_code

    for k, v in data.items():
        setattr(q_obj, k, v.strip() if isinstance(v, str) else v)

    db.commit()
    db.refresh(q_obj)
    loaded = (
        db.query(FtwQuestion)
        .options(joinedload(FtwQuestion.options))
        .filter(FtwQuestion.id == q_obj.id)
        .first()
    )
    return _serialize_question(loaded)


@router.delete("/questions/{question_id}", status_code=204)
def delete_master_question(
    question_id: str,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    q_obj = db.query(FtwQuestion).filter(FtwQuestion.id == question_id).first()
    if not q_obj:
        raise HTTPException(status_code=404, detail="Master question not found.")
    db.delete(q_obj)
    db.commit()


@router.post("/questions/{question_id}/options", response_model=FtwOptionOut, status_code=201)
def add_question_option(
    question_id: str,
    payload: FtwOptionCreate,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    q_obj = db.query(FtwQuestion).filter(FtwQuestion.id == question_id).first()
    if not q_obj:
        raise HTTPException(status_code=404, detail="Master question not found.")
    opt = FtwQuestionOption(
        question_id=q_obj.id,
        label_en=payload.label_en.strip(),
        label_id=payload.label_id.strip(),
        risk_level=payload.risk_level,
        risk_points=payload.risk_points,
        is_active=payload.is_active,
    )
    db.add(opt)
    db.commit()
    db.refresh(opt)
    return opt


@router.patch("/options/{option_id}", response_model=FtwOptionOut)
def update_question_option(
    option_id: str,
    payload: FtwOptionUpdate,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    opt = db.query(FtwQuestionOption).filter(FtwQuestionOption.id == option_id).first()
    if not opt:
        raise HTTPException(status_code=404, detail="Answer option not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(opt, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    db.refresh(opt)
    return opt


@router.delete("/options/{option_id}", status_code=204)
def delete_question_option(
    option_id: str,
    _: User = Depends(require_permission("ftw:master_manage")),
    db: Session = Depends(get_db),
):
    opt = db.query(FtwQuestionOption).filter(FtwQuestionOption.id == option_id).first()
    if not opt:
        raise HTTPException(status_code=404, detail="Answer option not found.")
    db.delete(opt)
    db.commit()


# ─── RANDOMIZED DAILY QUIZ GENERATOR ─────────────────────────────────────────

@router.get("/daily-quiz", response_model=DailyQuizOut)
def generate_daily_quiz(
    check_date: Optional[date] = None,
    current_user: User = Depends(require_permission("ftw:submit")),
    db: Session = Depends(get_db),
):
    """
    Generates a randomized set of ACTIVE questions & randomized ACTIVE answer options
    for every check session so employees must read carefully instead of clicking fixed positions.
    """
    target_date = check_date or date.today()
    cfg = _get_or_create_config(db)

    # Check if user already submitted today
    existing_today = (
        db.query(FtwSubmission)
        .filter(FtwSubmission.employee_id == current_user.id, FtwSubmission.check_date == target_date)
        .order_by(FtwSubmission.created_at.desc())
        .first()
    )

    all_active = (
        db.query(FtwQuestion)
        .options(joinedload(FtwQuestion.options))
        .filter(FtwQuestion.is_active.is_(True))
        .all()
    )
    # Only questions with >= 2 active options are eligible
    eligible = []
    for q in all_active:
        active_opts = [o for o in (q.options or []) if o.is_active]
        if len(active_opts) >= 2:
            eligible.append((q, active_opts))

    if not eligible:
        raise HTTPException(
            status_code=400,
            detail="No active Fit-To-Work questions with at least 2 active options are available. Please contact HSE Manager.",
        )

    mandatory_pool = [pair for pair in eligible if pair[0].is_mandatory]
    optional_pool = [pair for pair in eligible if not pair[0].is_mandatory]

    target_count = min(cfg.questions_per_session, len(eligible))
    selected = list(mandatory_pool[:target_count])
    remaining = target_count - len(selected)

    if remaining > 0 and optional_pool:
        # Stratified category sampling so each quiz covers diverse health/fatigue categories randomly
        by_cat: dict[str, list] = {}
        for pair in optional_pool:
            by_cat.setdefault(pair[0].category, []).append(pair)
        cats = list(by_cat.keys())
        _rng.shuffle(cats)

        picked_ids = {p[0].id for p in selected}
        # First pass: pick 1 random question per distinct category
        for cat in cats:
            if remaining <= 0:
                break
            candidates = [p for p in by_cat[cat] if p[0].id not in picked_ids]
            if candidates:
                choice = _rng.choice(candidates)
                selected.append(choice)
                picked_ids.add(choice[0].id)
                remaining -= 1

        # Second pass: fill any remaining slots randomly from leftover active questions
        if remaining > 0:
            leftovers = [p for p in optional_pool if p[0].id not in picked_ids]
            if leftovers:
                selected.extend(_rng.sample(leftovers, min(remaining, len(leftovers))))

    if cfg.shuffle_questions:
        _rng.shuffle(selected)

    quiz_questions = []
    for idx, (q, active_opts) in enumerate(selected, start=1):
        opts_copy = list(active_opts)
        if cfg.shuffle_options:
            _rng.shuffle(opts_copy)
        quiz_questions.append(
            {
                "id": q.id,
                "code": q.code,
                "category": q.category,
                "text_en": q.text_en,
                "text_id": q.text_id,
                "help_text_en": q.help_text_en,
                "help_text_id": q.help_text_id,
                "display_order": idx,
                "options": [
                    {
                        "id": o.id,
                        "label_en": o.label_en,
                        "label_id": o.label_id,
                    }
                    for o in opts_copy
                ],
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc),
        "check_date": target_date,
        "already_submitted_today": existing_today is not None,
        "today_submission_id": existing_today.id if existing_today else None,
        "today_fitness_status": existing_today.fitness_status if existing_today else None,
        "questions_per_session": cfg.questions_per_session,
        "total_active_bank": len(eligible),
        "questions": quiz_questions,
    }


# ─── SUBMISSIONS & SUPERIOR / HSE REVIEW ─────────────────────────────────────

@router.post("/submissions", response_model=FtwSubmissionOut, status_code=201)
def submit_daily_ftw(
    payload: FtwSubmissionCreate,
    current_user: User = Depends(require_permission("ftw:submit")),
    db: Session = Depends(get_db),
):
    check_dt = payload.check_date or date.today()
    cfg = _get_or_create_config(db)

    duplicate = (
        db.query(FtwSubmission)
        .filter(
            FtwSubmission.employee_id == current_user.id,
            FtwSubmission.check_date == check_dt,
            FtwSubmission.shift == payload.shift,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"You already submitted a Fit-To-Work check for {check_dt.isoformat()} ({payload.shift}).",
        )

    seen_q = set()
    resolved_answers = []
    total_points = 0
    has_unfit = False
    has_caution = False
    risk_flags_set: set[str] = set()

    for idx, ans in enumerate(payload.answers, start=1):
        if ans.question_id in seen_q:
            raise HTTPException(status_code=400, detail="Duplicate question submitted in questionnaire.")
        seen_q.add(ans.question_id)

        q_obj = db.query(FtwQuestion).filter(FtwQuestion.id == ans.question_id).first()
        if not q_obj or not q_obj.is_active:
            raise HTTPException(status_code=400, detail="One or more submitted questions are invalid or inactive.")

        opt_obj = (
            db.query(FtwQuestionOption)
            .filter(
                FtwQuestionOption.id == ans.option_id,
                FtwQuestionOption.question_id == q_obj.id,
                FtwQuestionOption.is_active.is_(True),
            )
            .first()
        )
        if not opt_obj:
            raise HTTPException(
                status_code=400,
                detail=f"Selected answer for question '{q_obj.code}' is invalid or inactive.",
            )

        total_points += opt_obj.risk_points
        if opt_obj.risk_level == "UNFIT":
            has_unfit = True
            risk_flags_set.add(q_obj.category)
        elif opt_obj.risk_level == "CAUTION":
            has_caution = True
            risk_flags_set.add(q_obj.category)

        resolved_answers.append((q_obj, opt_obj, ans.display_order or idx, ans.option_order_shown or []))

    # Evaluate sleep hours factor
    if payload.sleep_hours is not None:
        if payload.sleep_hours < cfg.min_sleep_hours_caution:
            has_unfit = True
            total_points += 35
            risk_flags_set.add("FATIGUE")
        elif payload.sleep_hours < cfg.min_sleep_hours_safe:
            has_caution = True
            total_points += 15
            risk_flags_set.add("FATIGUE")

    if has_unfit or total_points >= cfg.unfit_score_threshold:
        fitness_status = "UNFIT"
        review_status = "PENDING_REVIEW"
    elif has_caution or total_points >= cfg.caution_score_threshold:
        fitness_status = "OBSERVATION"
        review_status = "PENDING_REVIEW"
    else:
        fitness_status = "FIT"
        review_status = "NOT_REQUIRED"

    sub = FtwSubmission(
        submission_number=_next_submission_number(db, check_dt),
        employee_id=current_user.id,
        supervisor_id=current_user.supervisor_id,
        site_id=current_user.site_id,
        department_id=current_user.department_id,
        check_date=check_dt,
        check_time=payload.check_time,
        shift=payload.shift,
        language_used=payload.language_used,
        sleep_hours=payload.sleep_hours,
        employee_notes=payload.employee_notes.strip() if payload.employee_notes else None,
        total_risk_points=total_points,
        fitness_status=fitness_status,
        risk_flags=sorted(risk_flags_set),
        review_status=review_status,
    )
    db.add(sub)
    db.flush()

    for q_obj, opt_obj, disp_order, opt_order in resolved_answers:
        db.add(
            FtwSubmissionAnswer(
                submission_id=sub.id,
                question_id=q_obj.id,
                option_id=opt_obj.id,
                category=q_obj.category,
                question_text_en=q_obj.text_en,
                question_text_id=q_obj.text_id,
                selected_label_en=opt_obj.label_en,
                selected_label_id=opt_obj.label_id,
                risk_level=opt_obj.risk_level,
                risk_points=opt_obj.risk_points,
                display_order=disp_order,
                option_order_shown=opt_order,
            )
        )

    db.commit()
    loaded = _load_submission(db, sub.id)
    if loaded:
        publish_event(
            "ftw.status.updated",
            source="fit-to-work-app",
            payload={
                "submission_id": loaded.id,
                "submission_number": loaded.submission_number,
                "employee_code": loaded.employee.employee_code if loaded.employee else None,
                "employee_email": loaded.employee.email if loaded.employee else None,
                "employee_name": loaded.employee.full_name if loaded.employee else None,
                "check_date": loaded.check_date.isoformat(),
                "shift": loaded.shift,
                "fitness_status": loaded.fitness_status,
                "review_status": loaded.review_status,
                "total_risk_points": loaded.total_risk_points,
                "risk_flags": loaded.risk_flags or [],
            },
        )
    return _serialize_submission(loaded)


@router.get("/submissions", response_model=PaginatedResponse[FtwSubmissionOut])
def list_submissions(
    scope: str = Query(default="all", pattern="^(all|mine|team)$"),
    check_date: Optional[date] = None,
    fitness_status: Optional[str] = None,
    review_status: Optional[str] = None,
    department_id: Optional[str] = None,
    site_id: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms
    can_view_team = can_view_all or "ftw:view_team" in perms

    q = db.query(FtwSubmission).options(
        joinedload(FtwSubmission.employee),
        joinedload(FtwSubmission.supervisor),
        joinedload(FtwSubmission.reviewed_by),
        joinedload(FtwSubmission.site),
        joinedload(FtwSubmission.department),
        joinedload(FtwSubmission.answers),
    )

    if scope == "mine" or not can_view_team:
        q = q.filter(FtwSubmission.employee_id == current_user.id)
    elif scope == "team" or not can_view_all:
        team_ids = _visible_employee_ids_for_team(db, current_user)
        q = q.filter(
            or_(
                FtwSubmission.supervisor_id == current_user.id,
                FtwSubmission.employee_id.in_(team_ids),
            )
        )

    if check_date:
        q = q.filter(FtwSubmission.check_date == check_date)
    if fitness_status:
        q = q.filter(FtwSubmission.fitness_status == fitness_status)
    if review_status:
        q = q.filter(FtwSubmission.review_status == review_status)
    if department_id:
        q = q.filter(FtwSubmission.department_id == department_id)
    if site_id:
        q = q.filter(FtwSubmission.site_id == site_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.join(User, FtwSubmission.employee_id == User.id).filter(
            or_(
                FtwSubmission.submission_number.ilike(like),
                User.full_name.ilike(like),
                User.employee_code.ilike(like),
            )
        )

    total = q.count()
    rows = (
        q.order_by(FtwSubmission.check_date.desc(), FtwSubmission.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return paginate([_serialize_submission(s) for s in rows], total, page, page_size)


@router.get("/submissions/export")
def export_submissions_csv(
    check_date: Optional[date] = None,
    fitness_status: Optional[str] = None,
    current_user: User = Depends(require_permission("ftw:view_team", "ftw:view_all")),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms

    q = db.query(FtwSubmission).options(
        joinedload(FtwSubmission.employee),
        joinedload(FtwSubmission.supervisor),
        joinedload(FtwSubmission.reviewed_by),
        joinedload(FtwSubmission.site),
        joinedload(FtwSubmission.department),
    )
    if not can_view_all:
        team_ids = _visible_employee_ids_for_team(db, current_user)
        q = q.filter(
            or_(
                FtwSubmission.supervisor_id == current_user.id,
                FtwSubmission.employee_id.in_(team_ids),
            )
        )
    if check_date:
        q = q.filter(FtwSubmission.check_date == check_date)
    if fitness_status:
        q = q.filter(FtwSubmission.fitness_status == fitness_status)

    rows = q.order_by(FtwSubmission.check_date.desc(), FtwSubmission.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "FTW #",
            "Check Date",
            "Check Time",
            "Shift",
            "Employee ID",
            "Employee Name",
            "Department",
            "Site",
            "Superior",
            "Sleep Hours",
            "Risk Points",
            "Fitness Status",
            "Risk Flags",
            "Review Status",
            "Reviewed By",
            "Review Notes",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.submission_number,
                r.check_date.isoformat(),
                r.check_time,
                r.shift,
                r.employee.employee_code if r.employee else "",
                r.employee.full_name if r.employee else "",
                r.department.name if r.department else "",
                r.site.name if r.site else "",
                r.supervisor.full_name if r.supervisor else "",
                r.sleep_hours if r.sleep_hours is not None else "",
                r.total_risk_points,
                r.fitness_status,
                ", ".join(r.risk_flags or []),
                r.review_status,
                r.reviewed_by.full_name if r.reviewed_by else "",
                r.review_notes or "",
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="fit_to_work_{date.today().isoformat()}.csv"'},
    )


@router.get("/submissions/{submission_id}", response_model=FtwSubmissionOut)
def get_submission(
    submission_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = _load_submission(db, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Fit-To-Work submission not found.")

    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms
    if not can_view_all and sub.employee_id != current_user.id:
        team_ids = _visible_employee_ids_for_team(db, current_user)
        if not ("ftw:view_team" in perms and (sub.supervisor_id == current_user.id or sub.employee_id in team_ids)):
            raise HTTPException(status_code=403, detail="You are not authorized to view this submission.")
    return _serialize_submission(sub)


@router.post("/submissions/{submission_id}/review", response_model=FtwSubmissionOut)
def review_submission(
    submission_id: str,
    payload: FtwReviewRequest,
    current_user: User = Depends(require_permission("ftw:review", "ftw:view_all")),
    db: Session = Depends(get_db),
):
    sub = _load_submission(db, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Fit-To-Work submission not found.")

    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms
    if not can_view_all:
        team_ids = _visible_employee_ids_for_team(db, current_user)
        if sub.supervisor_id != current_user.id and sub.employee_id not in team_ids:
            raise HTTPException(status_code=403, detail="You can only review submissions from your own team.")

    sub.review_status = payload.review_status
    sub.reviewed_by_id = current_user.id
    sub.reviewed_at = datetime.now(timezone.utc)
    sub.review_notes = payload.review_notes.strip() if payload.review_notes else None
    db.commit()
    loaded = _load_submission(db, sub.id)
    if loaded:
        publish_event(
            "ftw.status.updated",
            source="fit-to-work-app",
            payload={
                "submission_id": loaded.id,
                "submission_number": loaded.submission_number,
                "employee_code": loaded.employee.employee_code if loaded.employee else None,
                "employee_email": loaded.employee.email if loaded.employee else None,
                "employee_name": loaded.employee.full_name if loaded.employee else None,
                "check_date": loaded.check_date.isoformat(),
                "shift": loaded.shift,
                "fitness_status": loaded.fitness_status,
                "review_status": loaded.review_status,
                "total_risk_points": loaded.total_risk_points,
                "risk_flags": loaded.risk_flags or [],
                "reviewed_by_name": current_user.full_name,
            },
        )
    return _serialize_submission(loaded)


@router.get("/missing-today")
def list_missing_employees(
    check_date: Optional[date] = None,
    current_user: User = Depends(require_permission("ftw:view_team", "ftw:view_all")),
    db: Session = Depends(get_db),
):
    target_date = check_date or date.today()
    perms = get_user_permissions(db, current_user)
    can_view_all = "*" in perms or "ftw:view_all" in perms

    emp_q = (
        db.query(User)
        .options(joinedload(User.department), joinedload(User.site), joinedload(User.supervisor))
        .filter(User.is_active.is_(True))
    )
    if not can_view_all:
        team_ids = _visible_employee_ids_for_team(db, current_user)
        emp_q = emp_q.filter(User.id.in_(team_ids))

    employees = emp_q.order_by(User.full_name.asc()).all()
    submitted_ids = {
        r[0]
        for r in db.query(FtwSubmission.employee_id).filter(FtwSubmission.check_date == target_date).all()
    }

    missing = [
        {
            "id": u.id,
            "employee_code": u.employee_code,
            "full_name": u.full_name,
            "position_title": u.position_title,
            "department_name": u.department.name if u.department else "-",
            "site_name": u.site.name if u.site else "-",
            "supervisor_name": u.supervisor.full_name if u.supervisor else "-",
            "phone": u.phone,
        }
        for u in employees
        if u.id not in submitted_ids
    ]

    return {
        "check_date": target_date.isoformat(),
        "total_employees": len(employees),
        "submitted_count": len(employees) - len(missing),
        "missing_count": len(missing),
        "missing_employees": missing,
    }
