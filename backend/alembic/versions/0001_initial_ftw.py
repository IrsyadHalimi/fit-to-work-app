"""Initial SafeFit Fit-To-Work schema

Revision ID: 0001_initial_ftw
Revises:
Create Date: 2026-12-09
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_ftw"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sites",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("region", sa.String(120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sites_code", "sites", ["code"])

    op.create_table(
        "departments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_departments_code", "departments", ["code"])

    op.create_table(
        "permissions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(80), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index("ix_permissions_code", "permissions", ["code"])

    op.create_table(
        "roles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_roles_code", "roles", ["code"])

    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.String(36), sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column(
            "permission_id", sa.String(36), sa.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("employee_code", sa.String(40), nullable=False, unique=True),
        sa.Column("full_name", sa.String(140), nullable=False),
        sa.Column("email", sa.String(160), nullable=False, unique=True),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("position_title", sa.String(120), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("site_id", sa.String(36), sa.ForeignKey("sites.id", ondelete="SET NULL"), nullable=True),
        sa.Column("department_id", sa.String(36), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("supervisor_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_employee_code", "users", ["employee_code"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_supervisor_id", "users", ["supervisor_id"])

    op.create_table(
        "user_roles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", sa.String(36), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scope_site_id", sa.String(36), sa.ForeignKey("sites.id", ondelete="SET NULL"), nullable=True),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_role"),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"])
    op.create_index("ix_user_roles_role_id", "user_roles", ["role_id"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])

    op.create_table(
        "ftw_configs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("questions_per_session", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("shuffle_questions", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("shuffle_options", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("caution_score_threshold", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("unfit_score_threshold", sa.Integer(), nullable=False, server_default="35"),
        sa.Column("min_sleep_hours_safe", sa.Float(), nullable=False, server_default="6.0"),
        sa.Column("min_sleep_hours_caution", sa.Float(), nullable=False, server_default="4.5"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "ftw_questions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("text_en", sa.Text(), nullable=False),
        sa.Column("text_id", sa.Text(), nullable=False),
        sa.Column("help_text_en", sa.Text(), nullable=True),
        sa.Column("help_text_id", sa.Text(), nullable=True),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ftw_questions_code", "ftw_questions", ["code"])
    op.create_index("ix_ftw_questions_category", "ftw_questions", ["category"])
    op.create_index("ix_ftw_questions_is_active", "ftw_questions", ["is_active"])

    op.create_table(
        "ftw_question_options",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("question_id", sa.String(36), sa.ForeignKey("ftw_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label_en", sa.String(240), nullable=False),
        sa.Column("label_id", sa.String(240), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False, server_default="SAFE"),
        sa.Column("risk_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ftw_question_options_question_id", "ftw_question_options", ["question_id"])
    op.create_index("ix_ftw_question_options_is_active", "ftw_question_options", ["is_active"])

    op.create_table(
        "ftw_submissions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("submission_number", sa.String(40), nullable=False, unique=True),
        sa.Column("employee_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("supervisor_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("site_id", sa.String(36), sa.ForeignKey("sites.id", ondelete="SET NULL"), nullable=True),
        sa.Column("department_id", sa.String(36), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("check_date", sa.Date(), nullable=False),
        sa.Column("check_time", sa.String(5), nullable=False, server_default="06:30"),
        sa.Column("shift", sa.String(20), nullable=False, server_default="SHIFT_1"),
        sa.Column("language_used", sa.String(20), nullable=False, server_default="ID"),
        sa.Column("sleep_hours", sa.Float(), nullable=True),
        sa.Column("employee_notes", sa.Text(), nullable=True),
        sa.Column("total_risk_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fitness_status", sa.String(20), nullable=False, server_default="FIT"),
        sa.Column("risk_flags", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(30), nullable=False, server_default="NOT_REQUIRED"),
        sa.Column("reviewed_by_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ftw_submissions_number", "ftw_submissions", ["submission_number"])
    op.create_index("ix_ftw_submissions_employee_id", "ftw_submissions", ["employee_id"])
    op.create_index("ix_ftw_submissions_supervisor_id", "ftw_submissions", ["supervisor_id"])
    op.create_index("ix_ftw_submissions_check_date", "ftw_submissions", ["check_date"])
    op.create_index("ix_ftw_submissions_fitness_status", "ftw_submissions", ["fitness_status"])
    op.create_index("ix_ftw_submissions_review_status", "ftw_submissions", ["review_status"])

    op.create_table(
        "ftw_submission_answers",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "submission_id", sa.String(36), sa.ForeignKey("ftw_submissions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("question_id", sa.String(36), sa.ForeignKey("ftw_questions.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "option_id", sa.String(36), sa.ForeignKey("ftw_question_options.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("question_text_en", sa.Text(), nullable=False),
        sa.Column("question_text_id", sa.Text(), nullable=False),
        sa.Column("selected_label_en", sa.String(240), nullable=False),
        sa.Column("selected_label_id", sa.String(240), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("risk_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("option_order_shown", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ftw_submission_answers_submission_id", "ftw_submission_answers", ["submission_id"])


def downgrade() -> None:
    op.drop_table("ftw_submission_answers")
    op.drop_table("ftw_submissions")
    op.drop_table("ftw_question_options")
    op.drop_table("ftw_questions")
    op.drop_table("ftw_configs")
    op.drop_table("refresh_tokens")
    op.drop_table("user_roles")
    op.drop_table("users")
    op.drop_table("role_permissions")
    op.drop_table("roles")
    op.drop_table("permissions")
    op.drop_table("departments")
    op.drop_table("sites")
