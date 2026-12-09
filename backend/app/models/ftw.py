from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class FtwConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ftw_configs"

    questions_per_session: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    shuffle_options: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    caution_score_threshold: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    unfit_score_threshold: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    min_sleep_hours_safe: Mapped[float] = mapped_column(Float, default=6.0, nullable=False)
    min_sleep_hours_caution: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)


class FtwQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ftw_questions"

    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # FATIGUE, ILLNESS, MEDICATION, MENTAL_FOCUS, SAFETY_READINESS
    text_en: Mapped[str] = mapped_column(Text, nullable=False)
    text_id: Mapped[str] = mapped_column(Text, nullable=False)
    help_text_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    help_text_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    options: Mapped[List["FtwQuestionOption"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="FtwQuestionOption.risk_points.asc(), FtwQuestionOption.created_at.asc()",
    )


class FtwQuestionOption(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ftw_question_options"

    question_id: Mapped[str] = mapped_column(
        ForeignKey("ftw_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label_en: Mapped[str] = mapped_column(String(240), nullable=False)
    label_id: Mapped[str] = mapped_column(String(240), nullable=False)
    risk_level: Mapped[str] = mapped_column(
        String(20), default="SAFE", nullable=False
    )  # SAFE, CAUTION, UNFIT
    risk_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    question: Mapped["FtwQuestion"] = relationship(back_populates="options")


class FtwSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ftw_submissions"

    submission_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supervisor_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    site_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("sites.id", ondelete="SET NULL"), nullable=True, index=True
    )
    department_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )

    check_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    check_time: Mapped[str] = mapped_column(String(5), default="06:30", nullable=False)
    shift: Mapped[str] = mapped_column(String(20), default="SHIFT_1", nullable=False)  # SHIFT_1, SHIFT_2, DAY_SHIFT
    language_used: Mapped[str] = mapped_column(String(20), default="ID", nullable=False)  # EN, ID, BILINGUAL
    sleep_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    employee_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    total_risk_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fitness_status: Mapped[str] = mapped_column(
        String(20), default="FIT", nullable=False, index=True
    )  # FIT, OBSERVATION, UNFIT
    risk_flags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    review_status: Mapped[str] = mapped_column(
        String(30), default="NOT_REQUIRED", nullable=False, index=True
    )  # NOT_REQUIRED, PENDING_REVIEW, CLEARED_TO_WORK, LIGHT_DUTY, SENT_TO_CLINIC, REST_REQUIRED
    reviewed_by_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee = relationship("User", foreign_keys=[employee_id])
    supervisor = relationship("User", foreign_keys=[supervisor_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
    site = relationship("Site", foreign_keys=[site_id])
    department = relationship("Department", foreign_keys=[department_id])
    answers: Mapped[List["FtwSubmissionAnswer"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="FtwSubmissionAnswer.display_order.asc()",
    )


class FtwSubmissionAnswer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ftw_submission_answers"

    submission_id: Mapped[str] = mapped_column(
        ForeignKey("ftw_submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("ftw_questions.id", ondelete="SET NULL"), nullable=True
    )
    option_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("ftw_question_options.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    question_text_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_text_id: Mapped[str] = mapped_column(Text, nullable=False)
    selected_label_en: Mapped[str] = mapped_column(String(240), nullable=False)
    selected_label_id: Mapped[str] = mapped_column(String(240), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    risk_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    option_order_shown: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    submission: Mapped["FtwSubmission"] = relationship(back_populates="answers")
