from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"
CATEGORIES_PATTERN = "^(FATIGUE|ILLNESS|MEDICATION|MENTAL_FOCUS|SAFETY_READINESS)$"
RISK_LEVEL_PATTERN = "^(SAFE|CAUTION|UNFIT)$"
SHIFT_PATTERN = "^(SHIFT_1|SHIFT_2|DAY_SHIFT)$"
LANG_PATTERN = "^(EN|ID|BILINGUAL)$"
REVIEW_ACTION_PATTERN = "^(CLEARED_TO_WORK|LIGHT_DUTY|SENT_TO_CLINIC|REST_REQUIRED)$"


# ─── QUESTIONNAIRE CONFIG ────────────────────────────────────────────────────

class FtwConfigOut(BaseModel):
    id: str
    questions_per_session: int
    shuffle_questions: bool
    shuffle_options: bool
    caution_score_threshold: int
    unfit_score_threshold: int
    min_sleep_hours_safe: float
    min_sleep_hours_caution: float

    model_config = {"from_attributes": True}


class FtwConfigUpdate(BaseModel):
    questions_per_session: Optional[int] = Field(default=None, ge=1, le=20)
    shuffle_questions: Optional[bool] = None
    shuffle_options: Optional[bool] = None
    caution_score_threshold: Optional[int] = Field(default=None, ge=1, le=200)
    unfit_score_threshold: Optional[int] = Field(default=None, ge=5, le=300)
    min_sleep_hours_safe: Optional[float] = Field(default=None, ge=3.0, le=10.0)
    min_sleep_hours_caution: Optional[float] = Field(default=None, ge=1.0, le=9.0)


# ─── MASTER QUESTIONS & OPTIONS (BILINGUAL EN/ID + ACTIVE/INACTIVE) ──────────

class FtwOptionCreate(BaseModel):
    label_en: str = Field(min_length=1, max_length=240)
    label_id: str = Field(min_length=1, max_length=240)
    risk_level: str = Field(default="SAFE", pattern=RISK_LEVEL_PATTERN)
    risk_points: int = Field(default=0, ge=0, le=100)
    is_active: bool = True


class FtwOptionUpdate(BaseModel):
    label_en: Optional[str] = Field(default=None, min_length=1, max_length=240)
    label_id: Optional[str] = Field(default=None, min_length=1, max_length=240)
    risk_level: Optional[str] = Field(default=None, pattern=RISK_LEVEL_PATTERN)
    risk_points: Optional[int] = Field(default=None, ge=0, le=100)
    is_active: Optional[bool] = None


class FtwOptionOut(BaseModel):
    id: str
    question_id: str
    label_en: str
    label_id: str
    risk_level: str
    risk_points: int
    is_active: bool

    model_config = {"from_attributes": True}


class FtwQuestionCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    category: str = Field(default="FATIGUE", pattern=CATEGORIES_PATTERN)
    text_en: str = Field(min_length=5)
    text_id: str = Field(min_length=5)
    help_text_en: Optional[str] = None
    help_text_id: Optional[str] = None
    is_mandatory: bool = False
    is_active: bool = True
    options: List[FtwOptionCreate] = Field(default_factory=list)


class FtwQuestionUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=30)
    category: Optional[str] = Field(default=None, pattern=CATEGORIES_PATTERN)
    text_en: Optional[str] = Field(default=None, min_length=5)
    text_id: Optional[str] = Field(default=None, min_length=5)
    help_text_en: Optional[str] = None
    help_text_id: Optional[str] = None
    is_mandatory: Optional[bool] = None
    is_active: Optional[bool] = None


class FtwQuestionOut(BaseModel):
    id: str
    code: str
    category: str
    text_en: str
    text_id: str
    help_text_en: Optional[str] = None
    help_text_id: Optional[str] = None
    is_mandatory: bool
    is_active: bool
    active_option_count: int = 0
    options: List[FtwOptionOut] = []


# ─── RANDOMIZED DAILY QUIZ PAYLOAD ───────────────────────────────────────────

class QuizOptionItem(BaseModel):
    id: str
    label_en: str
    label_id: str


class QuizQuestionItem(BaseModel):
    id: str
    code: str
    category: str
    text_en: str
    text_id: str
    help_text_en: Optional[str] = None
    help_text_id: Optional[str] = None
    display_order: int
    options: List[QuizOptionItem]


class DailyQuizOut(BaseModel):
    generated_at: datetime
    check_date: date
    already_submitted_today: bool
    today_submission_id: Optional[str] = None
    today_fitness_status: Optional[str] = None
    questions_per_session: int
    total_active_bank: int
    questions: List[QuizQuestionItem]


# ─── SUBMISSION & REVIEW ─────────────────────────────────────────────────────

class FtwAnswerInput(BaseModel):
    question_id: str
    option_id: str
    display_order: int = Field(default=1, ge=1)
    option_order_shown: List[str] = Field(default_factory=list)


class FtwSubmissionCreate(BaseModel):
    check_date: Optional[date] = None
    check_time: str = Field(default="06:30", pattern=TIME_PATTERN)
    shift: str = Field(default="SHIFT_1", pattern=SHIFT_PATTERN)
    language_used: str = Field(default="ID", pattern=LANG_PATTERN)
    sleep_hours: Optional[float] = Field(default=None, ge=0.0, le=24.0)
    employee_notes: Optional[str] = None
    answers: List[FtwAnswerInput] = Field(min_length=1)


class FtwReviewRequest(BaseModel):
    review_status: str = Field(pattern=REVIEW_ACTION_PATTERN)
    review_notes: Optional[str] = None


class FtwSubmissionAnswerOut(BaseModel):
    id: str
    question_id: Optional[str] = None
    option_id: Optional[str] = None
    category: str
    question_text_en: str
    question_text_id: str
    selected_label_en: str
    selected_label_id: str
    risk_level: str
    risk_points: int
    display_order: int
    option_order_shown: List[str] = []


class FtwSubmissionOut(BaseModel):
    id: str
    submission_number: str
    employee_id: str
    employee_code: str
    employee_name: str
    employee_position: Optional[str] = None
    supervisor_id: Optional[str] = None
    supervisor_name: Optional[str] = None
    site_id: Optional[str] = None
    site_name: Optional[str] = None
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    check_date: date
    check_time: str
    shift: str
    language_used: str
    sleep_hours: Optional[float] = None
    employee_notes: Optional[str] = None
    total_risk_points: int
    fitness_status: str
    risk_flags: List[str] = []
    review_status: str
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_notes: Optional[str] = None
    answers: List[FtwSubmissionAnswerOut] = []
    created_at: datetime
