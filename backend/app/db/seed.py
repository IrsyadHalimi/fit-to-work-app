from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Department,
    FtwConfig,
    FtwQuestion,
    FtwQuestionOption,
    FtwSubmission,
    FtwSubmissionAnswer,
    Permission,
    Role,
    RolePermission,
    Site,
    User,
    UserRole,
)

PERMISSIONS = [
    ("*", "Full system wildcard access"),
    ("dashboard:view", "View Fit-To-Work compliance & health analytics dashboard"),
    ("ftw:submit", "Complete daily pre-shift Fit-To-Work questionnaire"),
    ("ftw:view_team", "View subordinates and department Fit-To-Work submissions & missing checks"),
    ("ftw:view_all", "View all Fit-To-Work submissions across all sites and departments"),
    ("ftw:review", "Review UNFIT/OBSERVATION cases and record supervisor/HSE follow-up actions"),
    ("ftw:master_manage", "Manage master questions, answer choices (active/inactive), EN/ID translations & quiz settings"),
    ("master:manage", "Manage sites and departments"),
    ("rbac:manage", "Manage users, supervisors, passwords, dynamic roles, and permissions"),
]

ROLES = {
    "ADMIN": ("System Administrator", "Full access to all modules and settings", ["*"]),
    "HSE_MANAGER": (
        "HSE Manager",
        "Site-wide Fit-To-Work monitoring, high-risk case follow-up, and Master Q&A management",
        [
            "dashboard:view",
            "ftw:submit",
            "ftw:view_team",
            "ftw:view_all",
            "ftw:review",
            "ftw:master_manage",
            "master:manage",
        ],
    ),
    "SUPERIOR": (
        "Superior / Supervisor",
        "Monitors team daily Fit-To-Work status, fatigue/illness flags, and records clearance actions",
        ["dashboard:view", "ftw:submit", "ftw:view_team", "ftw:review"],
    ),
    "EMPLOYEE": (
        "Employee",
        "Completes daily pre-shift Fit-To-Work declaration and views personal history",
        ["ftw:submit"],
    ),
}

# 12 Bilingual (EN + ID) Master Questions (10 Active, 2 Inactive) with Active/Inactive Options
MASTER_QUESTIONS = [
    {
        "code": "FTW-Q01",
        "category": "FATIGUE",
        "text_en": "How was the quality and duration of your sleep over the past 24 hours?",
        "text_id": "Bagaimana kualitas dan durasi tidur Anda dalam 24 jam terakhir?",
        "help_text_en": "Adequate rest (minimum 6 hours) is essential to prevent microsleep on duty.",
        "help_text_id": "Istirahat cukup (minimal 6 jam) sangat penting untuk mencegah microsleep saat bekerja.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("Slept well (6+ hours) and feel fully refreshed", "Tidur nyenyak (≥ 6 jam) dan badan terasa segar", "SAFE", 0, True),
            ("Slept 4.5–6 hours; slightly tired but still alert", "Tidur 4,5–6 jam; sedikit lelah namun masih waspada", "CAUTION", 15, True),
            ("Slept less than 4.5 hours or feel severely drowsy", "Tidur kurang dari 4,5 jam atau merasa sangat mengantuk", "UNFIT", 45, True),
            ("Legacy option — irregular nap only (archived)", "Opsi lama — tidur singkat tidak teratur (nonaktif)", "CAUTION", 20, False),
        ],
    },
    {
        "code": "FTW-Q02",
        "category": "ILLNESS",
        "text_en": "Are you currently experiencing fever, dizziness, nausea, or body aches?",
        "text_id": "Apakah Anda saat ini mengalami demam, pusing, mual, atau nyeri badan?",
        "help_text_en": "Be honest about any physical symptoms so medical support can be provided early.",
        "help_text_id": "Jawab dengan jujur bila ada keluhan fisik agar penanganan medis dapat segera diberikan.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("No symptoms at all; physically healthy", "Tidak ada keluhan sama sekali; kondisi fisik sehat", "SAFE", 0, True),
            ("Mild discomfort (light headache/fatigue) but manageable", "Keluhan ringan (sedikit pusing/pegal) namun masih terkendali", "CAUTION", 15, True),
            ("Yes, experiencing fever, strong dizziness, or acute pain", "Ya, mengalami demam, pusing berat, atau nyeri akut", "UNFIT", 50, True),
        ],
    },
    {
        "code": "FTW-Q03",
        "category": "MEDICATION",
        "text_en": "Have you taken any medication in the last 12 hours that may cause drowsiness?",
        "text_id": "Apakah Anda mengonsumsi obat dalam 12 jam terakhir yang dapat menyebabkan kantuk?",
        "help_text_en": "Includes flu/allergy medicine, muscle relaxants, or strong painkillers.",
        "help_text_id": "Termasuk obat flu/alergi, pelemas otot, atau pereda nyeri dosis kuat.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("No medication taken (or vitamins only)", "Tidak mengonsumsi obat (atau hanya vitamin)", "SAFE", 0, True),
            ("Took mild non-drowsy medicine with doctor/clinic advice", "Minum obat ringan tidak menyebabkan kantuk sesuai anjuran klinik", "CAUTION", 15, True),
            ("Yes, took drowsy medication or strong prescription drugs", "Ya, mengonsumsi obat yang menyebabkan kantuk atau obat keras", "UNFIT", 45, True),
        ],
    },
    {
        "code": "FTW-Q04",
        "category": "FATIGUE",
        "text_en": "How would you rate your current energy and alertness level right before this shift?",
        "text_id": "Bagaimana tingkat energi dan kewaspadaan Anda saat ini menjelang shift kerja?",
        "help_text_en": "Self-check your reaction speed and eye fatigue.",
        "help_text_id": "Evaluasi kesiapan reaksi dan kelelahan mata Anda.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("High alertness and ready for full operational tasks", "Sangat waspada dan siap menjalankan seluruh tugas operasional", "SAFE", 0, True),
            ("Moderate energy; need short break or stretching before work", "Energi sedang; perlu peregangan singkat sebelum mulai kerja", "CAUTION", 15, True),
            ("Very exhausted, heavy eyelids, struggling to stay awake", "Sangat lelah, mata berat, dan sulit menahan kantuk", "UNFIT", 45, True),
        ],
    },
    {
        "code": "FTW-Q05",
        "category": "MENTAL_FOCUS",
        "text_en": "Are you currently experiencing heavy stress or personal issues affecting your concentration?",
        "text_id": "Apakah Anda sedang mengalami stres berat atau masalah pribadi yang mengganggu konsentrasi?",
        "help_text_en": "Distraction on site increases incident risk; speak with your superior confidentially.",
        "help_text_id": "Gangguan konsentrasi meningkatkan risiko insiden; Anda dapat berbicara dengan atasan secara rahasia.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("Calm, focused, and mentally ready to work safely", "Tenang, fokus, dan siap secara mental untuk bekerja aman", "SAFE", 0, True),
            ("Slightly distracted, would appreciate brief check-in with superior", "Sedikit terganggu, perlu diskusi singkat dengan atasan", "CAUTION", 15, True),
            ("Severely stressed/distracted and unable to focus safely", "Stres berat/tidak fokus sehingga tidak aman untuk bekerja", "UNFIT", 40, True),
        ],
    },
    {
        "code": "FTW-Q06",
        "category": "ILLNESS",
        "text_en": "Do you have any respiratory symptoms (persistent cough, shortness of breath, sore throat)?",
        "text_id": "Apakah Anda mengalami gangguan pernapasan (batuk berat, sesak napas, atau sakit tenggorokan)?",
        "help_text_en": "Respiratory symptoms require evaluation before dusty/field exposure.",
        "help_text_id": "Gejala pernapasan perlu pemeriksaan sebelum bekerja di area berdebu/lapangan.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("Breathing normally with no respiratory symptoms", "Pernapasan normal tanpa keluhan batuk atau sesak", "SAFE", 0, True),
            ("Mild dry throat/light cough without fever", "Tenggorokan agak kering/batuk ringan tanpa demam", "CAUTION", 15, True),
            ("Shortness of breath, heavy cough, or chest discomfort", "Sesak napas, batuk berat, atau rasa tidak nyaman di dada", "UNFIT", 50, True),
        ],
    },
    {
        "code": "FTW-Q07",
        "category": "SAFETY_READINESS",
        "text_en": "Have you consumed alcohol or any prohibited substance within the last 24 hours?",
        "text_id": "Apakah Anda mengonsumsi alkohol atau zat terlarang dalam 24 jam terakhir?",
        "help_text_en": "Zero tolerance policy applies across all mining & operational sites.",
        "help_text_id": "Kebijakan zero tolerance berlaku di seluruh area kerja dan operasional site.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("No, completely free from alcohol and prohibited substances", "Tidak, sepenuhnya bebas dari alkohol dan zat terlarang", "SAFE", 0, True),
            ("Unsure about tonic/herbal drink ingredients consumed", "Ragu terhadap kandungan minuman herbal/tonik yang diminum", "CAUTION", 20, True),
            ("Yes, consumed alcohol or prohibited substances", "Ya, mengonsumsi alkohol atau zat terlarang", "UNFIT", 60, True),
        ],
    },
    {
        "code": "FTW-Q08",
        "category": "ILLNESS",
        "text_en": "Do you have any muscle/joint injury or wound that limits movement or gripping tools?",
        "text_id": "Apakah Anda memiliki cedera otot/sendi atau luka yang membatasi gerak atau memegang alat?",
        "help_text_en": "Includes sprains, back pain, or recent cuts.",
        "help_text_id": "Termasuk keseleo, nyeri punggung, atau luka baru.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("No injury; full mobility and strength", "Tidak ada cedera; gerak tubuh dan kekuatan normal", "SAFE", 0, True),
            ("Minor soreness; can perform normal or light duties", "Pegal ringan; masih bisa melakukan tugas normal atau ringan", "CAUTION", 15, True),
            ("Active injury/pain that restricts safe task execution", "Cedera/nyeri aktif yang menghambat pekerjaan dengan aman", "UNFIT", 45, True),
        ],
    },
    {
        "code": "FTW-Q09",
        "category": "SAFETY_READINESS",
        "text_en": "Have you eaten properly and stayed hydrated before starting your shift?",
        "text_id": "Apakah Anda sudah makan cukup dan terhidrasi dengan baik sebelum memulai shift?",
        "help_text_en": "Dehydration and skipping meals accelerate heat stress and fatigue.",
        "help_text_id": "Dehidrasi dan melewatkan makan mempercepat heat stress dan kelelahan.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("Yes, had a proper meal and drank enough water", "Ya, sudah makan cukup dan minum air yang cukup", "SAFE", 0, True),
            ("Only had a light snack; need to hydrate before work", "Baru makan ringan; perlu minum air cukup sebelum kerja", "CAUTION", 10, True),
            ("Have not eaten for >12 hours and feel weak/lightheaded", "Belum makan >12 jam dan merasa lemas/berkunang-kunang", "UNFIT", 40, True),
        ],
    },
    {
        "code": "FTW-Q10",
        "category": "FATIGUE",
        "text_en": "Do you feel confident operating equipment or performing high-risk tasks safely today?",
        "text_id": "Apakah Anda merasa yakin dapat mengoperasikan unit atau melakukan pekerjaan berisiko tinggi dengan aman hari ini?",
        "help_text_en": "If in doubt, speak up — stopping unsafe work is always supported.",
        "help_text_id": "Jika ragu, segera laporkan — menghentikan pekerjaan tidak aman selalu didukung.",
        "is_mandatory": False,
        "is_active": True,
        "options": [
            ("Yes, 100% fit and confident to work safely", "Ya, 100% bugar dan yakin dapat bekerja dengan aman", "SAFE", 0, True),
            ("Partially confident; prefer supervisor check or non-critical task", "Cukup yakin; lebih baik dicek atasan atau tugas non-kritis", "CAUTION", 20, True),
            ("No, I do not feel safe to perform operational tasks today", "Tidak, saya merasa tidak aman untuk bekerja operasional hari ini", "UNFIT", 50, True),
        ],
    },
    {
        "code": "FTW-Q11",
        "category": "ILLNESS",
        "text_en": "Have you had close contact with anyone experiencing high contagious fever in the past 3 days?",
        "text_id": "Apakah Anda memiliki kontak erat dengan seseorang yang mengalami demam menular dalam 3 hari terakhir?",
        "help_text_en": "Optional seasonal outbreak screening question (currently inactive).",
        "help_text_id": "Pertanyaan skrining wabah musiman (saat ini nonaktif).",
        "is_mandatory": False,
        "is_active": False,
        "options": [
            ("No known contact", "Tidak ada kontak", "SAFE", 0, True),
            ("Possible contact; no personal symptoms", "Kemungkinan ada kontak; tidak ada gejala pribadi", "CAUTION", 15, True),
            ("Confirmed close contact and experiencing symptoms", "Kontak erat terkonfirmasi dan mengalami gejala", "UNFIT", 45, True),
        ],
    },
    {
        "code": "FTW-Q12",
        "category": "MENTAL_FOCUS",
        "text_en": "Did you experience any commute/travel fatigue (>3 hours travel) right before this shift?",
        "text_id": "Apakah Anda mengalami kelelahan perjalanan (>3 jam perjalanan) tepat sebelum shift ini?",
        "help_text_en": "Optional roster-change mobilization check (currently inactive).",
        "help_text_id": "Pertanyaan opsional saat mobilisasi pergantian roster (saat ini nonaktif).",
        "is_mandatory": False,
        "is_active": False,
        "options": [
            ("No long travel before shift", "Tidak ada perjalanan jauh sebelum shift", "SAFE", 0, True),
            ("Moderate travel; rested briefly", "Perjalanan sedang; sempat istirahat sebentar", "CAUTION", 15, True),
            ("Just arrived from long journey without rest", "Baru tiba dari perjalanan jauh tanpa istirahat", "UNFIT", 40, True),
        ],
    },
]


def seed_all(db: Session) -> None:
    # 1. Config
    if not db.query(FtwConfig).first():
        db.add(
            FtwConfig(
                questions_per_session=5,
                shuffle_questions=True,
                shuffle_options=True,
                caution_score_threshold=15,
                unfit_score_threshold=35,
                min_sleep_hours_safe=6.0,
                min_sleep_hours_caution=4.5,
            )
        )
        db.flush()

    # 2. Sites & Departments
    sites_data = [
        ("SITE-KLM", "Kalimantan Main Pit", "East Kalimantan"),
        ("SITE-SUL", "Sulawesi Nickel Site", "Central Sulawesi"),
        ("HQ-JKT", "Jakarta Head Office", "DKI Jakarta"),
    ]
    sites_map = {}
    for code, name, region in sites_data:
        obj = db.query(Site).filter(Site.code == code).first()
        if not obj:
            obj = Site(code=code, name=name, region=region)
            db.add(obj)
            db.flush()
        sites_map[code] = obj

    depts_data = [
        ("OPS", "Mining Operations"),
        ("PLANT", "Plant & Heavy Equipment"),
        ("HSE", "Health, Safety & Environment"),
        ("HRGA", "HR & General Affairs"),
    ]
    depts_map = {}
    for code, name in depts_data:
        obj = db.query(Department).filter(Department.code == code).first()
        if not obj:
            obj = Department(code=code, name=name)
            db.add(obj)
            db.flush()
        depts_map[code] = obj

    # 3. Permissions & Roles
    perm_map = {}
    for code, desc in PERMISSIONS:
        p = db.query(Permission).filter(Permission.code == code).first()
        if not p:
            p = Permission(code=code, description=desc)
            db.add(p)
            db.flush()
        perm_map[code] = p

    role_map = {}
    for rcode, (rname, rdesc, perm_codes) in ROLES.items():
        r = db.query(Role).filter(Role.code == rcode).first()
        if not r:
            r = Role(code=rcode, name=rname, description=rdesc, is_system=True)
            db.add(r)
            db.flush()
        existing_pids = {
            rp.permission_id for rp in db.query(RolePermission).filter(RolePermission.role_id == r.id).all()
        }
        for pc in perm_codes:
            if perm_map[pc].id not in existing_pids:
                db.add(RolePermission(role_id=r.id, permission_id=perm_map[pc].id))
        role_map[rcode] = r
    db.flush()

    # 4. Demo Users (create superiors first so subordinates can link supervisor_id)
    pwd_hash = hash_password("password123")
    users_spec = [
        ("ADM-001", "System Administrator", "admin@mining.co.id", "0811-1000-001", "IT & System Admin", "SITE-KLM", "HRGA", None, "ADMIN"),
        ("HSE-001", "Rendra Pratama", "hse.manager@mining.co.id", "0811-2000-001", "HSE Manager", "SITE-KLM", "HSE", None, "HSE_MANAGER"),
        ("SUP-001", "Bambang Sutrisno", "superior.ops@mining.co.id", "0811-3000-001", "Mining Operations Supervisor", "SITE-KLM", "OPS", None, "SUPERIOR"),
        ("SUP-002", "Hendra Wijaya", "superior.plant@mining.co.id", "0811-3000-002", "Plant Maintenance Supervisor", "SITE-KLM", "PLANT", None, "SUPERIOR"),
        ("EMP-001", "Ahmad Fauzi", "employee1@mining.co.id", "0812-4000-001", "Dump Truck Operator", "SITE-KLM", "OPS", "superior.ops@mining.co.id", "EMPLOYEE"),
        ("EMP-002", "Dedi Kurniawan", "employee2@mining.co.id", "0812-4000-002", "Excavator Operator", "SITE-KLM", "OPS", "superior.ops@mining.co.id", "EMPLOYEE"),
        ("EMP-003", "Siti Rahmawati", "employee3@mining.co.id", "0812-4000-003", "Heavy Equipment Mechanic", "SITE-KLM", "PLANT", "superior.plant@mining.co.id", "EMPLOYEE"),
    ]
    user_map = {}
    for emp_code, name, email, phone, pos, scode, dcode, sup_email, rcode in users_spec:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                employee_code=emp_code,
                full_name=name,
                email=email,
                phone=phone,
                position_title=pos,
                password_hash=pwd_hash,
                site_id=sites_map[scode].id,
                department_id=depts_map[dcode].id,
                supervisor_id=user_map[sup_email].id if sup_email and sup_email in user_map else None,
                is_active=True,
            )
            db.add(u)
            db.flush()
        if not db.query(UserRole).filter(UserRole.user_id == u.id, UserRole.role_id == role_map[rcode].id).first():
            db.add(UserRole(user_id=u.id, role_id=role_map[rcode].id, scope_site_id=u.site_id))
        user_map[email] = u
    db.flush()

    # 5. Master Questions & Options
    q_map = {}
    for spec in MASTER_QUESTIONS:
        q = db.query(FtwQuestion).filter(FtwQuestion.code == spec["code"]).first()
        if not q:
            q = FtwQuestion(
                code=spec["code"],
                category=spec["category"],
                text_en=spec["text_en"],
                text_id=spec["text_id"],
                help_text_en=spec["help_text_en"],
                help_text_id=spec["help_text_id"],
                is_mandatory=spec["is_mandatory"],
                is_active=spec["is_active"],
            )
            db.add(q)
            db.flush()
            for lbl_en, lbl_id, rlvl, rpts, active in spec["options"]:
                db.add(
                    FtwQuestionOption(
                        question_id=q.id,
                        label_en=lbl_en,
                        label_id=lbl_id,
                        risk_level=rlvl,
                        risk_points=rpts,
                        is_active=active,
                    )
                )
            db.flush()
        q_map[spec["code"]] = q

    # 6. Sample Submissions (only if none exist yet — leaves employee1 ready to take today's quiz!)
    if db.query(FtwSubmission).count() == 0:
        today = date.today()
        yesterday = today - timedelta(days=1)

        def _create_sample(sub_num, emp_email, dt, tm, shift, sleep_h, qa_specs, notes=None):
            emp = user_map[emp_email]
            total_pts = 0
            flags = set()
            has_unfit = False
            has_caution = False
            ans_rows = []
            for idx, (qcode, opt_risk) in enumerate(qa_specs, start=1):
                q = q_map[qcode]
                opt = (
                    db.query(FtwQuestionOption)
                    .filter(
                        FtwQuestionOption.question_id == q.id,
                        FtwQuestionOption.risk_level == opt_risk,
                        FtwQuestionOption.is_active.is_(True),
                    )
                    .first()
                )
                if not opt:
                    continue
                total_pts += opt.risk_points
                if opt.risk_level == "UNFIT":
                    has_unfit = True
                    flags.add(q.category)
                elif opt.risk_level == "CAUTION":
                    has_caution = True
                    flags.add(q.category)
                ans_rows.append((q, opt, idx))

            if sleep_h < 4.5:
                has_unfit = True
                total_pts += 35
                flags.add("FATIGUE")
            elif sleep_h < 6.0:
                has_caution = True
                total_pts += 15
                flags.add("FATIGUE")

            if has_unfit or total_pts >= 35:
                fstatus = "UNFIT"
                rstatus = "PENDING_REVIEW"
            elif has_caution or total_pts >= 15:
                fstatus = "OBSERVATION"
                rstatus = "PENDING_REVIEW"
            else:
                fstatus = "FIT"
                rstatus = "NOT_REQUIRED"

            sub = FtwSubmission(
                submission_number=sub_num,
                employee_id=emp.id,
                supervisor_id=emp.supervisor_id,
                site_id=emp.site_id,
                department_id=emp.department_id,
                check_date=dt,
                check_time=tm,
                shift=shift,
                language_used="BILINGUAL",
                sleep_hours=sleep_h,
                employee_notes=notes,
                total_risk_points=total_pts,
                fitness_status=fstatus,
                risk_flags=sorted(flags),
                review_status=rstatus,
            )
            db.add(sub)
            db.flush()
            for q, opt, idx in ans_rows:
                db.add(
                    FtwSubmissionAnswer(
                        submission_id=sub.id,
                        question_id=q.id,
                        option_id=opt.id,
                        category=q.category,
                        question_text_en=q.text_en,
                        question_text_id=q.text_id,
                        selected_label_en=opt.label_en,
                        selected_label_id=opt.label_id,
                        risk_level=opt.risk_level,
                        risk_points=opt.risk_points,
                        display_order=idx,
                        option_order_shown=[opt.id],
                    )
                )

        # Sample 1: Dedi Kurniawan (Today) — UNFIT (Fatigue + Fever) pending Superior review!
        _create_sample(
            f"FTW-{today.strftime('%Y%m')}-0001",
            "employee2@mining.co.id",
            today,
            "06:15",
            "SHIFT_1",
            3.5,
            [
                ("FTW-Q01", "UNFIT"),
                ("FTW-Q02", "UNFIT"),
                ("FTW-Q03", "SAFE"),
                ("FTW-Q05", "SAFE"),
                ("FTW-Q07", "SAFE"),
            ],
            notes="Felt feverish overnight and only slept 3.5 hours.",
        )

        # Sample 2: Siti Rahmawati (Today) — OBSERVATION (Mild fatigue)
        _create_sample(
            f"FTW-{today.strftime('%Y%m')}-0002",
            "employee3@mining.co.id",
            today,
            "06:22",
            "SHIFT_1",
            5.0,
            [
                ("FTW-Q01", "CAUTION"),
                ("FTW-Q04", "CAUTION"),
                ("FTW-Q06", "SAFE"),
                ("FTW-Q08", "SAFE"),
                ("FTW-Q09", "SAFE"),
            ],
            notes="Slightly tired after shift changeover, ready for light duty if needed.",
        )

        # Sample 3: Ahmad Fauzi (Yesterday) — FIT (so today he is still open to submit a fresh randomized quiz!)
        _create_sample(
            f"FTW-{yesterday.strftime('%Y%m')}-0003",
            "employee1@mining.co.id",
            yesterday,
            "06:10",
            "SHIFT_1",
            7.5,
            [
                ("FTW-Q01", "SAFE"),
                ("FTW-Q02", "SAFE"),
                ("FTW-Q03", "SAFE"),
                ("FTW-Q07", "SAFE"),
                ("FTW-Q10", "SAFE"),
            ],
            notes="Slept well and ready for morning shift.",
        )

    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_all(session)
    print("SafeFit Fit-To-Work database seeded successfully.")
