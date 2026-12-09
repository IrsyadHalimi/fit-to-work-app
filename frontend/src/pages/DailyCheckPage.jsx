import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  Globe,
  HeartPulse,
  Send,
  Shuffle,
  X,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import {
  Badge,
  Button,
  Heading,
  Icon,
  NumberInput,
  Skeleton,
  Surface,
  Text,
  Textarea,
  TextInput,
} from '../components/atoms';
import { FormField, Pagination, SelectDropdown } from '../components/molecules';
import { DataTable } from '../components/organisms';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { usePaginatedQuery } from '../hooks/usePaginatedQuery';
import { usePersistedState } from '../hooks/usePersistedState';
import {
  FITNESS_LABELS,
  formatTime,
  getCategoryLabel,
  getStatusBadgeVariant,
  LANGUAGE_VIEW_OPTIONS,
  nowTimeISO,
  REVIEW_LABELS,
  SHIFT_OPTIONS,
  todayISO,
} from '../utils/format';

function renderBilingual(enText, idText, lang) {
  if (lang === 'ID') return idText;
  if (lang === 'EN') return enText;
  return (
    <span>
      <span>{enText}</span>
      <span className="block text-[12px] text-ink-muted font-normal mt-0.5">{idText}</span>
    </span>
  );
}

export function DailyCheckPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [lang, setLang] = usePersistedState('ftw_quiz_lang', 'BILINGUAL');
  const [quiz, setQuiz] = useState(null);
  const [loadingQuiz, setLoadingQuiz] = useState(true);
  const [answers, setAnswers] = useState({});
  const [checkDate, setCheckDate] = useState(todayISO());
  const [checkTime, setCheckTime] = useState(nowTimeISO());
  const [shift, setShift] = useState('SHIFT_1');
  const [sleepHours, setSleepHours] = useState('7');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [latestResult, setLatestResult] = useState(null);
  const [detailSub, setDetailSub] = useState(null);

  const historyQ = usePaginatedQuery('/ftw/submissions', {
    params: { scope: 'mine' },
    pageSize: 8,
  });

  const loadQuiz = useCallback(
    (targetDate = checkDate) => {
      setLoadingQuiz(true);
      apiRequest('/ftw/daily-quiz', { params: { check_date: targetDate } })
        .then((res) => {
          setQuiz(res);
          setAnswers({});
        })
        .catch((err) => toast.error(err.message || 'Failed to generate daily Fit-To-Work questionnaire.'))
        .finally(() => setLoadingQuiz(false));
    },
    [checkDate, toast]
  );

  useEffect(() => {
    loadQuiz(checkDate);
  }, [checkDate, loadQuiz]);

  const selectOption = (questionId, optionId) => {
    setAnswers((prev) => ({ ...prev, [questionId]: optionId }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const questions = quiz?.questions || [];
    if (questions.length === 0) {
      toast.warning('No active questions loaded.');
      return;
    }
    const unanswered = questions.filter((q) => !answers[q.id]);
    if (unanswered.length > 0) {
      toast.warning(
        lang === 'ID'
          ? `Mohon jawab seluruh ${questions.length} pertanyaan (masih ada ${unanswered.length} belum dijawab).`
          : `Please answer all ${questions.length} questions (${unanswered.length} remaining).`
      );
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        check_date: checkDate,
        check_time: checkTime,
        shift,
        language_used: lang,
        sleep_hours: sleepHours !== '' ? Number(sleepHours) : null,
        employee_notes: notes.trim() || null,
        answers: questions.map((q) => ({
          question_id: q.id,
          option_id: answers[q.id],
          display_order: q.display_order,
          option_order_shown: (q.options || []).map((o) => o.id),
        })),
      };
      const created = await apiRequest('/ftw/submissions', { method: 'POST', body: payload });
      setLatestResult(created);
      setNotes('');
      if (created.fitness_status === 'FIT') {
        toast.success(
          lang === 'ID'
            ? `Fit-To-Work ${created.submission_number} tersimpan: LAYAK BEKERJA (FIT).`
            : `Fit-To-Work ${created.submission_number} submitted: FIT TO WORK.`
        );
      } else if (created.fitness_status === 'OBSERVATION') {
        toast.warning(
          lang === 'ID'
            ? `Hasil: PERLU OBSERVASI ATASAN (${(created.risk_flags || []).join(', ')}).`
            : `Result: NEEDS OBSERVATION (${(created.risk_flags || []).join(', ')}).`
        );
      } else {
        toast.error(
          lang === 'ID'
            ? `Hasil: TIDAK LAYAK BEKERJA (UNFIT). Segera lapor atasan / klinik site!`
            : `Result: UNFIT FOR WORK. Please report to your Superior / Site Clinic immediately!`
        );
      }
      historyQ.refetch();
      loadQuiz(checkDate);
    } catch (err) {
      toast.error(err.message || 'Failed to submit Fit-To-Work check.');
    } finally {
      setSubmitting(false);
    }
  };

  const answeredCount = (quiz?.questions || []).filter((q) => answers[q.id]).length;
  const totalQuestions = (quiz?.questions || []).length;

  return (
    <div className="flex flex-col gap-6">
      {/* Top Employee Info & Bilingual Language Toggle Bar */}
      <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="w-10 h-10 bg-sky-tint text-brand flex items-center justify-center shrink-0">
            <Icon as={HeartPulse} size={20} />
          </div>
          <div>
            <div className="font-bold text-ink text-[15px]">
              {user.full_name} <span className="text-ink-muted font-normal">({user.employee_code})</span>
            </div>
            <div className="text-[12px] text-ink-muted">
              {user.department_name || '-'} &bull; {user.site_name || '-'} &bull; Superior:{' '}
              <strong>{user.supervisor_name || 'Not Assigned'}</strong>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1 bg-canvas p-1">
            <Icon as={Globe} size={14} className="text-brand ml-1.5 mr-0.5" />
            {LANGUAGE_VIEW_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setLang(opt.value)}
                className={`px-2.5 py-1 text-[12px] font-bold cursor-pointer transition-colors ${
                  lang === opt.value
                    ? 'bg-brand text-surface shadow-xs'
                    : 'text-ink-secondary hover:text-brand'
                }`}
              >
                {opt.value === 'BILINGUAL' ? 'EN + ID' : opt.value === 'ID' ? 'Indonesia' : 'English'}
              </button>
            ))}
          </div>

          <Button
            variant="white"
            size="sm"
            onClick={() => loadQuiz(checkDate)}
            leftIcon={<Icon as={Shuffle} size={14} />}
          >
            Shuffle Questions
          </Button>
        </div>
      </Surface>

      {/* Instant Result Card after Submission */}
      {latestResult && (
        <Surface elevation="md" className="p-5 flex flex-wrap items-center justify-between gap-4 bg-sky-tint">
          <div className="flex items-start gap-3">
            <Icon
              as={latestResult.fitness_status === 'FIT' ? CheckCircle2 : AlertTriangle}
              size={26}
              className={latestResult.fitness_status === 'FIT' ? 'text-brand mt-0.5' : 'text-danger mt-0.5'}
            />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold text-brand text-[13px]">{latestResult.submission_number}</span>
                <Badge variant={getStatusBadgeVariant(latestResult.fitness_status)}>
                  {FITNESS_LABELS[latestResult.fitness_status]?.[lang === 'ID' ? 'id' : 'en'] ||
                    latestResult.fitness_status}
                </Badge>
                <Badge variant={getStatusBadgeVariant(latestResult.review_status)}>
                  {REVIEW_LABELS[latestResult.review_status] || latestResult.review_status}
                </Badge>
              </div>
              <Text size="sm" className="mt-1 font-semibold text-ink">
                {latestResult.fitness_status === 'FIT'
                  ? lang === 'ID'
                    ? 'Anda dinyatakan LAYAK BEKERJA hari ini. Tetap utamakan keselamatan kerja!'
                    : 'You are declared FIT TO WORK today. Have a safe shift!'
                  : latestResult.fitness_status === 'OBSERVATION'
                  ? lang === 'ID'
                    ? 'Terdeteksi tanda kelelahan/keluhan ringan. Atasan Anda telah mendapat notifikasi untuk observasi sebelum bertugas.'
                    : 'Mild fatigue or health caution detected. Your Superior has been notified to check in with you before work.'
                  : lang === 'ID'
                  ? 'PERHATIAN: Anda dinyatakan TIDAK LAYAK BEKERJA (UNFIT). Jangan mengoperasikan unit/alat berat — segera hubungi Atasan atau Klinik Site.'
                  : 'WARNING: You are flagged UNFIT FOR WORK. Do NOT operate equipment — contact your Superior or Site Clinic immediately.'}
              </Text>
              {(latestResult.risk_flags || []).length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {latestResult.risk_flags.map((fl) => (
                    <Badge key={fl} variant="danger">
                      {getCategoryLabel(fl, lang)}
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </div>
          <Button variant="white" size="sm" onClick={() => setLatestResult(null)}>
            Dismiss
          </Button>
        </Surface>
      )}

      {/* Daily Randomized Fit-To-Work Questionnaire Form */}
      <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Heading as="h2" size="lg">
              {lang === 'ID'
                ? 'Kuesioner Harian Fit-To-Work (Acak Otomatis)'
                : lang === 'EN'
                ? 'Daily Pre-Shift Fit-To-Work Questionnaire (Randomized)'
                : 'Daily Pre-Shift Fit-To-Work Questionnaire / Kuesioner Harian'}
            </Heading>
            <Text size="sm" tone="muted">
              {lang === 'ID'
                ? `Menampilkan ${totalQuestions} soal aktif acak dari ${quiz?.total_active_bank ?? 0} bank soal aktif. Urutan pilihan jawaban diacak di setiap pengisian.`
                : `Showing ${totalQuestions} randomized active questions from ${quiz?.total_active_bank ?? 0} active master questions. Answer choice order is shuffled every session.`}
            </Text>
          </div>

          <div className="flex items-center gap-2">
            {quiz?.already_submitted_today && (
              <Badge variant={getStatusBadgeVariant(quiz.today_fitness_status)}>
                Already checked today: {quiz.today_fitness_status}
              </Badge>
            )}
            <Badge variant="sky">
              Answered: {answeredCount} / {totalQuestions}
            </Badge>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-5">
          {/* Shift, Date, Time, Sleep Hours */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 bg-canvas p-4">
            <FormField label={lang === 'ID' ? 'Tanggal Cek' : 'Check Date'} required>
              <TextInput
                type="date"
                value={checkDate}
                onChange={(e) => setCheckDate(e.target.value)}
                required
              />
            </FormField>
            <FormField label={lang === 'ID' ? 'Jam Pengisian' : 'Check Time'} required>
              <TextInput
                type="time"
                value={checkTime}
                onChange={(e) => setCheckTime(e.target.value)}
                required
              />
            </FormField>
            <FormField label={lang === 'ID' ? 'Shift Kerja' : 'Work Shift'} required>
              <SelectDropdown options={SHIFT_OPTIONS} value={shift} onChange={setShift} />
            </FormField>
            <FormField
              label={lang === 'ID' ? 'Total Jam Tidur (24 Jam Terakhir)' : 'Sleep Duration (Last 24h, Hours)'}
              helper={lang === 'ID' ? 'Minimal aman: 6 jam' : 'Safe minimum: 6 hours'}
              required
            >
              <NumberInput
                min={0}
                max={24}
                step={0.5}
                value={sleepHours}
                onChange={(e) => setSleepHours(e.target.value)}
                placeholder="e.g. 7.0"
                required
              />
            </FormField>
          </div>

          {/* Randomized Questions List */}
          {loadingQuiz ? (
            <div className="flex flex-col gap-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="bg-canvas p-4 flex flex-col gap-2">
                  <Skeleton className="h-4 w-2/3" />
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </div>
              ))}
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {(quiz?.questions || []).map((q, qIdx) => {
                const chosenId = answers[q.id];
                return (
                  <div key={q.id} className="bg-canvas p-4 sm:p-5 flex flex-col gap-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5">
                        <span className="w-7 h-7 bg-brand text-surface text-[12px] font-extrabold flex items-center justify-center shrink-0 mt-0.5">
                          {qIdx + 1}
                        </span>
                        <div>
                          <div className="font-bold text-ink text-[15px] leading-snug">
                            {renderBilingual(q.text_en, q.text_id, lang)}
                          </div>
                          {(q.help_text_en || q.help_text_id) && (
                            <div className="text-[12px] text-ink-muted mt-1">
                              {lang === 'ID'
                                ? q.help_text_id || q.help_text_en
                                : lang === 'EN'
                                ? q.help_text_en || q.help_text_id
                                : `${q.help_text_en || ''} — ${q.help_text_id || ''}`}
                            </div>
                          )}
                        </div>
                      </div>
                      <Badge variant="sky">{getCategoryLabel(q.category, lang)}</Badge>
                    </div>

                    <div className="grid grid-cols-1 gap-2 pl-0 sm:pl-9">
                      {(q.options || []).map((opt) => {
                        const selected = chosenId === opt.id;
                        return (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() => selectOption(q.id, opt.id)}
                            className={`w-full text-left px-4 py-3 flex items-start gap-3 transition-all cursor-pointer ${
                              selected
                                ? 'bg-sky-soft shadow-sm text-brand font-bold'
                                : 'bg-surface shadow-xs text-ink hover:bg-sky-tint'
                            }`}
                          >
                            <span
                              className={`w-4 h-4 mt-0.5 shrink-0 flex items-center justify-center ${
                                selected ? 'bg-brand text-surface' : 'bg-canvas'
                              }`}
                            >
                              {selected && <span className="w-2 h-2 bg-surface" />}
                            </span>
                            <span className="text-[14px] leading-snug">
                              {renderBilingual(opt.label_en, opt.label_id, lang)}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <FormField
            label={
              lang === 'ID'
                ? 'Catatan Tambahan Kondisi Fisik (Opsional)'
                : 'Additional Health / Fatigue Notes (Optional)'
            }
          >
            <Textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder={
                lang === 'ID'
                  ? 'Tuliskan keluhan kesehatan, obat yang dikonsumsi, atau kondisi khusus bila ada...'
                  : 'Mention any physical discomfort, medication taken, or special note for your superior...'
              }
            />
          </FormField>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <Text size="sm" tone="muted">
              {lang === 'ID'
                ? 'Dengan mengirim formulir ini, saya menyatakan jawaban kondisi kesehatan di atas adalah jujur dan benar.'
                : 'By submitting this declaration, I confirm my pre-shift health answers are truthful and accurate.'}
            </Text>
            <Button
              type="submit"
              variant="primary"
              disabled={submitting || loadingQuiz || totalQuestions === 0}
              leftIcon={<Icon as={Send} size="sm" />}
            >
              {submitting
                ? 'Submitting...'
                : lang === 'ID'
                ? 'Kirim Pernyataan Fit-To-Work'
                : 'Submit Fit-To-Work Declaration'}
            </Button>
          </div>
        </form>
      </Surface>

      {/* Personal History Detail Drawer */}
      {detailSub && (
        <Surface elevation="md" className="p-5 flex flex-col gap-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold text-brand text-[13px]">{detailSub.submission_number}</span>
                <Badge variant={getStatusBadgeVariant(detailSub.fitness_status)}>
                  {detailSub.fitness_status}
                </Badge>
                <Badge variant={getStatusBadgeVariant(detailSub.review_status)}>
                  {REVIEW_LABELS[detailSub.review_status] || detailSub.review_status}
                </Badge>
              </div>
              <Text size="sm" tone="muted" className="mt-1">
                {detailSub.check_date} at {formatTime(detailSub.check_time)} ({detailSub.shift}) &bull; Sleep:{' '}
                {detailSub.sleep_hours ?? '-'}h &bull; Risk Score: {detailSub.total_risk_points}
              </Text>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setDetailSub(null)}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          {detailSub.review_notes && (
            <div className="bg-sky-tint p-3.5 text-[13px] text-ink">
              <strong className="text-brand">Superior / HSE Follow-Up ({detailSub.reviewed_by_name}):</strong>{' '}
              {detailSub.review_notes}
            </div>
          )}

          <div className="flex flex-col gap-2">
            {(detailSub.answers || []).map((a) => (
              <div key={a.id} className="bg-canvas p-3 flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-[13px] font-bold text-ink">
                    {a.display_order}. {lang === 'ID' ? a.question_text_id : a.question_text_en}
                  </div>
                  <div className="text-[12px] text-ink-secondary mt-0.5">
                    Answer: <strong>{lang === 'ID' ? a.selected_label_id : a.selected_label_en}</strong>
                  </div>
                </div>
                <Badge variant={getStatusBadgeVariant(a.risk_level)}>{a.risk_level}</Badge>
              </div>
            ))}
          </div>
        </Surface>
      )}

      {/* Personal Fit-To-Work History Table */}
      <DataTable
        title={`My Fit-To-Work History (${historyQ.total})`}
        loading={historyQ.loading}
        data={historyQ.items}
        columns={[
          {
            key: 'submission_number',
            label: 'FTW # / Date & Time',
            render: (_, r) => (
              <div>
                <div className="font-bold text-brand text-[12px]">{r.submission_number}</div>
                <div className="font-bold text-ink">
                  {r.check_date} &bull; {formatTime(r.check_time)}
                </div>
                <div className="text-[11px] text-ink-muted">{r.shift}</div>
              </div>
            ),
          },
          {
            key: 'sleep_hours',
            label: 'Sleep',
            render: (v) => (v !== null && v !== undefined ? `${v} hrs` : '-'),
          },
          {
            key: 'fitness_status',
            label: 'Result & Flags',
            render: (_, r) => (
              <div className="flex flex-col gap-1">
                <Badge variant={getStatusBadgeVariant(r.fitness_status)}>{r.fitness_status}</Badge>
                {(r.risk_flags || []).length > 0 && (
                  <span className="text-[11px] text-danger font-semibold">
                    {r.risk_flags.join(', ')}
                  </span>
                )}
              </div>
            ),
          },
          {
            key: 'review_status',
            label: 'Superior / HSE Action',
            render: (v, r) => (
              <div className="flex flex-col gap-0.5">
                <Badge variant={getStatusBadgeVariant(v)}>{REVIEW_LABELS[v] || v}</Badge>
                {r.reviewed_by_name && (
                  <span className="text-[11px] text-ink-muted">by {r.reviewed_by_name}</span>
                )}
              </div>
            ),
          },
          {
            key: 'actions',
            label: 'Actions',
            render: (_, r) => (
              <Button
                variant="white"
                size="sm"
                leftIcon={<Icon as={Eye} size={13} />}
                onClick={() => setDetailSub(r)}
              >
                View
              </Button>
            ),
          },
        ]}
        footer={
          <Pagination
            page={historyQ.page}
            totalPages={historyQ.totalPages}
            total={historyQ.total}
            pageSize={historyQ.pageSize}
            onPageChange={historyQ.setPage}
          />
        }
      />
    </div>
  );
}
