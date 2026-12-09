export function todayISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function nowTimeISO() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export function formatTime(val) {
  if (!val) return '-';
  return String(val).slice(0, 5);
}

export function getInitials(name = '') {
  return (
    name
      .split(' ')
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0].toUpperCase())
      .join('') || 'U'
  );
}

export const SHIFT_OPTIONS = [
  { value: 'SHIFT_1', label: 'Shift 1 (Morning / Pagi 06:00–18:00)' },
  { value: 'SHIFT_2', label: 'Shift 2 (Night / Malam 18:00–06:00)' },
  { value: 'DAY_SHIFT', label: 'Day Shift (Office / 08:00–17:00)' },
];

export const LANGUAGE_VIEW_OPTIONS = [
  { value: 'ID', label: 'Bahasa Indonesia' },
  { value: 'EN', label: 'English' },
  { value: 'BILINGUAL', label: 'Bilingual (EN + ID)' },
];

export const CATEGORY_OPTIONS = [
  { value: 'FATIGUE', label: 'Fatigue / Kelelahan', label_en: 'Fatigue & Sleep', label_id: 'Kelelahan & Tidur' },
  { value: 'ILLNESS', label: 'Illness / Kesehatan Fisik', label_en: 'Physical Illness', label_id: 'Sakit / Keluhan Fisik' },
  { value: 'MEDICATION', label: 'Medication / Obat-obatan', label_en: 'Medication', label_id: 'Konsumsi Obat' },
  { value: 'MENTAL_FOCUS', label: 'Mental Focus / Konsentrasi', label_en: 'Mental Focus & Stress', label_id: 'Fokus Mental & Stres' },
  { value: 'SAFETY_READINESS', label: 'Safety Readiness / Kesiapan Kerja', label_en: 'Safety Readiness', label_id: 'Kesiapan Kerja Aman' },
];

export const CATEGORY_MAP = Object.fromEntries(CATEGORY_OPTIONS.map((c) => [c.value, c]));

export const RISK_LEVEL_OPTIONS = [
  { value: 'SAFE', label: 'SAFE (Fit — 0 pts)' },
  { value: 'CAUTION', label: 'CAUTION (Observation — 10–25 pts)' },
  { value: 'UNFIT', label: 'UNFIT (High Risk / Stop Work — 40+ pts)' },
];

export const REVIEW_ACTION_OPTIONS = [
  { value: 'CLEARED_TO_WORK', label: 'Cleared to Work (Approved after check)' },
  { value: 'LIGHT_DUTY', label: 'Assign Light / Non-Critical Duty' },
  { value: 'SENT_TO_CLINIC', label: 'Send to Site Medical Clinic' },
  { value: 'REST_REQUIRED', label: 'Mandatory Rest at Mess / Home' },
];

export const REVIEW_LABELS = {
  NOT_REQUIRED: 'No Action Needed',
  PENDING_REVIEW: 'Pending Review',
  CLEARED_TO_WORK: 'Cleared to Work',
  LIGHT_DUTY: 'Light Duty',
  SENT_TO_CLINIC: 'Sent to Clinic',
  REST_REQUIRED: 'Rest Required',
};

export const FITNESS_LABELS = {
  FIT: { en: 'FIT TO WORK', id: 'LAYAK BEKERJA (FIT)' },
  OBSERVATION: { en: 'NEEDS OBSERVATION', id: 'PERLU OBSERVASI ATASAN' },
  UNFIT: { en: 'UNFIT FOR WORK', id: 'TIDAK LAYAK BEKERJA (UNFIT)' },
};

export function getStatusBadgeVariant(status) {
  const s = String(status || '').toUpperCase();
  if (['FIT', 'SAFE', 'CLEARED_TO_WORK', 'ACTIVE'].includes(s)) return 'blue';
  if (['OBSERVATION', 'CAUTION', 'PENDING_REVIEW', 'LIGHT_DUTY', 'BILINGUAL'].includes(s)) return 'sky';
  if (['UNFIT', 'SENT_TO_CLINIC', 'REST_REQUIRED'].includes(s)) return 'danger';
  return 'muted';
}

export function getCategoryLabel(cat, lang = 'EN') {
  const entry = CATEGORY_MAP[cat];
  if (!entry) return cat;
  if (lang === 'ID') return entry.label_id;
  if (lang === 'BILINGUAL') return `${entry.label_en} / ${entry.label_id}`;
  return entry.label_en;
}
