# SafeFit — Daily Fit-To-Work & Fatigue Screening System

Full-stack daily pre-shift Fit-To-Work platform built with **FastAPI + PostgreSQL + SQLAlchemy + Alembic** and **React 19 + Vite + Tailwind CSS v4 (Clarity Grid Design System)**.

## Key Features
1. **Randomized Daily Pre-Shift Fit-To-Work Questionnaire**
   - Every session dynamically draws a **randomized subset of ACTIVE questions** from the master question bank and **randomly shuffles ACTIVE answer options** per question (preventing blind/muscle-memory clicking).
   - Risk weights and risk levels are kept strictly server-side (never exposed to the quiz payload).
   - Automatic classification into **`FIT`**, **`OBSERVATION`**, or **`UNFIT`** based on Fatigue, Illness, Medication, Mental Focus, Safety Readiness, and sleep duration (last 24 hours).
2. **Bilingual English & Bahasa Indonesia (`EN` / `ID` / `EN+ID`)**
   - Every master question and master answer option supports both **English** and **Bahasa Indonesia**.
   - Employees, Superiors, and HSE Managers can switch seamlessly between **Bahasa Indonesia**, **English**, or **Bilingual (EN + ID)** at any time.
3. **Master Questions & Master Answer Choices (Active / Inactive)**
   - HSE Manager / Admin can add, edit, delete, and **toggle Active/Inactive** on both individual questions and individual answer options.
   - Configurable randomization rules (`questions_per_session`, `shuffle_questions`, `shuffle_options`, risk score thresholds, and minimum safe sleep hours).
4. **Superior & HSE Manager Monitoring & Follow-Up Actions**
   - **Superior (Atasan)** views their team/subordinates' daily results, sees who has **Not Yet Checked Today**, inspects full bilingual Q&A answers, and records follow-up actions (`Cleared to Work`, `Light Duty`, `Sent to Site Clinic`, `Mandatory Rest`).
   - **HSE Manager** has full site-wide visibility, analytics dashboard, risk category breakdown, Master Q&A control, and CSV compliance export.
5. **Dynamic RBAC, Superior Assignment & Edit User/Password + Toastr**
   - Zero hardcoded role checks; Admin can edit user profiles, assign reporting superiors (`supervisor_id`), change/reset passwords, and customize roles & permissions.

---

## Run Commands

### 1. Backend (FastAPI — Port 8000)
```powershell
cd D:\newprojects\fit-to-work-app\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

> **First-time DB setup (already completed on local PostgreSQL):**
> ```powershell
> .\.venv\Scripts\alembic.exe upgrade head
> .\.venv\Scripts\python.exe -m app.db.seed
> ```

### 2. Frontend (React + Vite — Port 5178)
```powershell
cd D:\newprojects\fit-to-work-app\frontend
npm.cmd run dev
```

### 3. Run Backend Tests
```powershell
cd D:\newprojects\fit-to-work-app\backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Demo Accounts (Password: `password123`)
| Role | Email | Reporting To / Capabilities |
| :--- | :--- | :--- |
| **Employee (Ahmad)** | `employee1@mining.co.id` | Reports to Bambang Sutrisno (`superior.ops@mining.co.id`) — ready to fill today's randomized quiz |
| **Employee (Dedi)** | `employee2@mining.co.id` | Reports to Bambang Sutrisno (`superior.ops@mining.co.id`) — seeded today with `UNFIT` (Fatigue & Fever) |
| **Employee (Siti)** | `employee3@mining.co.id` | Reports to Hendra Wijaya (`superior.plant@mining.co.id`) — seeded today with `OBSERVATION` |
| **Superior (Ops)** | `superior.ops@mining.co.id` | Monitors Operations team, missing checks, and records clearance actions |
| **Superior (Plant)** | `superior.plant@mining.co.id` | Monitors Plant team, missing checks, and records clearance actions |
| **HSE Manager** | `hse.manager@mining.co.id` | Site-wide dashboard & monitoring, Master Q&A Bank (EN/ID + Active/Inactive), CSV export |
| **Admin** | `admin@mining.co.id` | Full system access (`*`), user/superior/password management & dynamic RBAC |
