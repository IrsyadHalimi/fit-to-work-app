import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  Globe,
  RefreshCw,
  X,
} from 'lucide-react';
import { apiRequest, downloadFile } from '../api/client';
import {
  Badge,
  Button,
  Heading,
  Icon,
  Surface,
  Text,
  Textarea,
  TextInput,
} from '../components/atoms';
import {
  FormField,
  Pagination,
  SearchInput,
  SelectDropdown,
} from '../components/molecules';
import { DataTable } from '../components/organisms';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useDebounce } from '../hooks/useDebounce';
import { usePaginatedQuery } from '../hooks/usePaginatedQuery';
import { usePersistedState } from '../hooks/usePersistedState';
import {
  formatTime,
  getCategoryLabel,
  getStatusBadgeVariant,
  LANGUAGE_VIEW_OPTIONS,
  REVIEW_ACTION_OPTIONS,
  REVIEW_LABELS,
  todayISO,
} from '../utils/format';

const FITNESS_FILTER_OPTIONS = [
  { value: '', label: 'All Fitness Results' },
  { value: 'UNFIT', label: 'UNFIT (High Risk)' },
  { value: 'OBSERVATION', label: 'OBSERVATION (Caution)' },
  { value: 'FIT', label: 'FIT TO WORK' },
];

const REVIEW_FILTER_OPTIONS = [
  { value: '', label: 'All Review Statuses' },
  { value: 'PENDING_REVIEW', label: 'Pending Review' },
  { value: 'CLEARED_TO_WORK', label: 'Cleared to Work' },
  { value: 'LIGHT_DUTY', label: 'Light Duty' },
  { value: 'SENT_TO_CLINIC', label: 'Sent to Clinic' },
  { value: 'REST_REQUIRED', label: 'Rest Required' },
  { value: 'NOT_REQUIRED', label: 'No Action Needed' },
];

export function MonitoringPage({ initialSearch = '', searchNonce = 0 }) {
  const { hasPermission } = useAuth();
  const toast = useToast();

  const canReview = hasPermission('ftw:review') || hasPermission('ftw:view_all');
  const canViewAll = hasPermission('ftw:view_all');

  const [subTab, setSubTab] = usePersistedState('monitor_subtab', 'submissions');
  const [lang, setLang] = usePersistedState('ftw_monitor_lang', 'BILINGUAL');
  const [search, setSearch] = useState(initialSearch);
  const [checkDate, setCheckDate] = useState('');
  const [fitnessFilter, setFitnessFilter] = useState('');
  const [reviewFilter, setReviewFilter] = useState('');
  const debouncedSearch = useDebounce(search, 300);

  const [selectedSub, setSelectedSub] = useState(null);
  const [reviewForm, setReviewForm] = useState({
    review_status: 'SENT_TO_CLINIC',
    review_notes: '',
  });
  const [savingReview, setSavingReview] = useState(false);

  // Missing-today state
  const [missingDate, setMissingDate] = useState(todayISO());
  const [missingData, setMissingData] = useState(null);
  const [loadingMissing, setLoadingMissing] = useState(false);

  useEffect(() => {
    if (searchNonce > 0 && initialSearch) {
      setSubTab('submissions');
      setSearch(initialSearch);
    }
  }, [initialSearch, searchNonce, setSubTab]);

  const queryParams = useMemo(
    () => ({
      scope: canViewAll ? 'all' : 'team',
      check_date: checkDate || undefined,
      fitness_status: fitnessFilter || undefined,
      review_status: reviewFilter || undefined,
      search: debouncedSearch || undefined,
    }),
    [canViewAll, checkDate, fitnessFilter, reviewFilter, debouncedSearch]
  );

  const subsQ = usePaginatedQuery('/ftw/submissions', {
    params: queryParams,
    pageSize: 12,
    enabled: subTab === 'submissions',
  });

  const loadMissing = (dt = missingDate) => {
    setLoadingMissing(true);
    apiRequest('/ftw/missing-today', { params: { check_date: dt } })
      .then((res) => setMissingData(res))
      .catch((err) => toast.error(err.message || 'Failed to load missing employees list.'))
      .finally(() => setLoadingMissing(false));
  };

  useEffect(() => {
    if (subTab === 'missing') loadMissing(missingDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subTab, missingDate]);

  const openDetail = (row) => {
    setSelectedSub(row);
    setReviewForm({
      review_status:
        row.review_status && !['NOT_REQUIRED', 'PENDING_REVIEW'].includes(row.review_status)
          ? row.review_status
          : row.fitness_status === 'UNFIT'
          ? 'SENT_TO_CLINIC'
          : 'CLEARED_TO_WORK',
      review_notes: row.review_notes || '',
    });
  };

  const handleSaveReview = async (e) => {
    e.preventDefault();
    if (!selectedSub) return;
    setSavingReview(true);
    try {
      const updated = await apiRequest(`/ftw/submissions/${selectedSub.id}/review`, {
        method: 'POST',
        body: {
          review_status: reviewForm.review_status,
          review_notes: reviewForm.review_notes.trim() || null,
        },
      });
      setSelectedSub(updated);
      toast.success(
        `Follow-up recorded for ${updated.employee_name}: ${REVIEW_LABELS[updated.review_status] || updated.review_status}.`
      );
      subsQ.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to submit follow-up review.');
    } finally {
      setSavingReview(false);
    }
  };

  const handleExportCsv = async () => {
    try {
      await downloadFile('/ftw/submissions/export', {
        params: {
          check_date: checkDate || undefined,
          fitness_status: fitnessFilter || undefined,
        },
        filename: `fit_to_work_${checkDate || todayISO()}.csv`,
      });
      toast.success('Fit-To-Work compliance CSV exported.');
    } catch (err) {
      toast.error(err.message || 'Failed to export CSV.');
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Button
            variant={subTab === 'submissions' ? 'primary' : 'white'}
            onClick={() => setSubTab('submissions')}
            leftIcon={<Icon as={Activity} size="sm" />}
          >
            {canViewAll ? 'All Site Submissions' : 'My Team Submissions'}
          </Button>
          <Button
            variant={subTab === 'missing' ? 'primary' : 'white'}
            onClick={() => setSubTab('missing')}
            leftIcon={<Icon as={Clock} size="sm" />}
          >
            Not Yet Checked Today
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex items-center gap-1 bg-surface shadow-xs p-1">
            <Icon as={Globe} size={14} className="text-brand ml-1.5 mr-0.5" />
            {LANGUAGE_VIEW_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setLang(opt.value)}
                className={`px-2 py-1 text-[11px] font-bold cursor-pointer ${
                  lang === opt.value ? 'bg-brand text-surface' : 'text-ink-secondary hover:text-brand'
                }`}
              >
                {opt.value === 'BILINGUAL' ? 'EN+ID' : opt.value}
              </button>
            ))}
          </div>
          <Button variant="white" size="sm" onClick={handleExportCsv} leftIcon={<Icon as={Download} size={14} />}>
            Export CSV
          </Button>
        </div>
      </div>

      {subTab === 'submissions' && (
        <>
          <Surface elevation="sm" className="p-4 flex flex-wrap items-center gap-3 relative z-20">
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search FTW #, employee name or ID..."
              className="w-full sm:w-[230px]"
            />
            <TextInput
              type="date"
              value={checkDate}
              onChange={(e) => setCheckDate(e.target.value)}
              className="w-full sm:w-[165px]"
            />
            <div className="w-full sm:w-[190px]">
              <SelectDropdown
                options={FITNESS_FILTER_OPTIONS}
                value={fitnessFilter}
                onChange={setFitnessFilter}
                placeholder="All Fitness Results"
              />
            </div>
            <div className="w-full sm:w-[195px]">
              <SelectDropdown
                options={REVIEW_FILTER_OPTIONS}
                value={reviewFilter}
                onChange={setReviewFilter}
                placeholder="All Review Statuses"
              />
            </div>
            {checkDate && (
              <Button variant="ghost" size="sm" onClick={() => setCheckDate('')}>
                Clear Date
              </Button>
            )}
          </Surface>

          {selectedSub && (
            <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-brand text-[13px]">{selectedSub.submission_number}</span>
                    <Badge variant={getStatusBadgeVariant(selectedSub.fitness_status)}>
                      {selectedSub.fitness_status}
                    </Badge>
                    <Badge variant={getStatusBadgeVariant(selectedSub.review_status)}>
                      {REVIEW_LABELS[selectedSub.review_status] || selectedSub.review_status}
                    </Badge>
                    <Badge variant="sky">Risk Score: {selectedSub.total_risk_points}</Badge>
                  </div>
                  <Heading as="h2" size="lg" className="mt-1">
                    {selectedSub.employee_name}{' '}
                    <span className="text-ink-muted font-normal text-[14px]">
                      ({selectedSub.employee_code})
                    </span>
                  </Heading>
                  <Text size="sm" tone="muted">
                    {selectedSub.department_name || '-'} &bull; {selectedSub.site_name || '-'} &bull; Superior:{' '}
                    {selectedSub.supervisor_name || '-'} &bull; {selectedSub.check_date} at{' '}
                    {formatTime(selectedSub.check_time)} ({selectedSub.shift}) &bull; Sleep:{' '}
                    <strong>{selectedSub.sleep_hours ?? '-'} hrs</strong>
                  </Text>
                </div>
                <Button variant="ghost" size="icon" onClick={() => setSelectedSub(null)}>
                  <Icon as={X} size="sm" />
                </Button>
              </div>

              {(selectedSub.risk_flags || []).length > 0 && (
                <div className="flex flex-wrap items-center gap-2 bg-canvas p-3">
                  <span className="text-[12px] font-bold text-danger uppercase">Flagged Risks:</span>
                  {selectedSub.risk_flags.map((fl) => (
                    <Badge key={fl} variant="danger">
                      {getCategoryLabel(fl, lang)}
                    </Badge>
                  ))}
                </div>
              )}

              {selectedSub.employee_notes && (
                <div className="bg-canvas p-3.5 text-[13px] text-ink-secondary">
                  <strong className="text-ink">Employee Notes:</strong> {selectedSub.employee_notes}
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                <div className="lg:col-span-2 flex flex-col gap-2">
                  <div className="text-[12px] font-bold text-brand uppercase">
                    Randomized Questionnaire Answers ({(selectedSub.answers || []).length})
                  </div>
                  {(selectedSub.answers || []).map((a) => (
                    <div
                      key={a.id}
                      className="bg-canvas p-3.5 flex flex-wrap items-start justify-between gap-2"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="text-[13px] font-bold text-ink">
                          {a.display_order}.{' '}
                          {lang === 'ID'
                            ? a.question_text_id
                            : lang === 'EN'
                            ? a.question_text_en
                            : `${a.question_text_en} / ${a.question_text_id}`}
                        </div>
                        <div className="text-[12px] text-ink-secondary mt-1">
                          Chosen:{' '}
                          <strong className="text-brand">
                            {lang === 'ID'
                              ? a.selected_label_id
                              : lang === 'EN'
                              ? a.selected_label_en
                              : `${a.selected_label_en} / ${a.selected_label_id}`}
                          </strong>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Badge variant="sky">{getCategoryLabel(a.category, lang)}</Badge>
                        <Badge variant={getStatusBadgeVariant(a.risk_level)}>
                          {a.risk_level} ({a.risk_points} pts)
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>

                {canReview && (
                  <form onSubmit={handleSaveReview} className="bg-canvas p-4 flex flex-col gap-3 h-fit">
                    <div className="text-[12px] font-bold text-brand uppercase">
                      Superior / HSE Follow-Up Action
                    </div>
                    <FormField label="Clearance Decision" required>
                      <SelectDropdown
                        options={REVIEW_ACTION_OPTIONS}
                        value={reviewForm.review_status}
                        onChange={(v) => setReviewForm((p) => ({ ...p, review_status: v }))}
                      />
                    </FormField>
                    <FormField label="Supervisor / HSE Notes">
                      <Textarea
                        rows={3}
                        value={reviewForm.review_notes}
                        onChange={(e) => setReviewForm((p) => ({ ...p, review_notes: e.target.value }))}
                        placeholder="Record direct check-in, clinic referral, blood pressure check, or light duty assignment..."
                      />
                    </FormField>
                    {selectedSub.reviewed_by_name && (
                      <div className="text-[11px] text-ink-muted">
                        Last reviewed by <strong>{selectedSub.reviewed_by_name}</strong>
                      </div>
                    )}
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={savingReview}
                      leftIcon={<Icon as={CheckCircle2} size="sm" />}
                    >
                      {savingReview ? 'Saving...' : 'Save Follow-Up Action'}
                    </Button>
                  </form>
                )}
              </div>
            </Surface>
          )}

          <DataTable
            title={`Fit-To-Work Submissions (${subsQ.total})`}
            loading={subsQ.loading}
            data={subsQ.items}
            columns={[
              {
                key: 'employee_name',
                label: 'Employee / FTW #',
                render: (_, r) => (
                  <div>
                    <div className="font-bold text-ink">{r.employee_name}</div>
                    <div className="text-[12px] text-ink-muted">
                      {r.employee_code} &bull; {r.department_name || '-'} &bull;{' '}
                      <span className="text-brand font-semibold">{r.submission_number}</span>
                    </div>
                  </div>
                ),
              },
              {
                key: 'check_date',
                label: 'Date / Shift',
                render: (_, r) => (
                  <div className="text-[12px]">
                    <div className="font-bold text-ink">
                      {r.check_date} &bull; {formatTime(r.check_time)}
                    </div>
                    <div className="text-ink-muted">
                      {r.shift} &bull; Sleep: {r.sleep_hours ?? '-'}h
                    </div>
                  </div>
                ),
              },
              {
                key: 'supervisor_name',
                label: 'Superior',
                render: (v) => v || '-',
              },
              {
                key: 'fitness_status',
                label: 'Fitness & Flags',
                render: (_, r) => (
                  <div className="flex flex-col gap-1">
                    <Badge variant={getStatusBadgeVariant(r.fitness_status)}>{r.fitness_status}</Badge>
                    {(r.risk_flags || []).length > 0 && (
                      <span className="text-[11px] font-bold text-danger">
                        {r.risk_flags.join(', ')}
                      </span>
                    )}
                  </div>
                ),
              },
              {
                key: 'review_status',
                label: 'Review Status',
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
                    variant={r.review_status === 'PENDING_REVIEW' ? 'primary' : 'white'}
                    size="sm"
                    leftIcon={<Icon as={Eye} size={13} />}
                    onClick={() => openDetail(r)}
                  >
                    {r.review_status === 'PENDING_REVIEW' && canReview ? 'Review' : 'Inspect'}
                  </Button>
                ),
              },
            ]}
            footer={
              <Pagination
                page={subsQ.page}
                totalPages={subsQ.totalPages}
                total={subsQ.total}
                pageSize={subsQ.pageSize}
                onPageChange={subsQ.setPage}
              />
            }
          />
        </>
      )}

      {subTab === 'missing' && (
        <>
          <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <TextInput
                type="date"
                value={missingDate}
                onChange={(e) => setMissingDate(e.target.value)}
                className="w-[170px]"
              />
              {missingData && (
                <div className="flex flex-wrap items-center gap-2 text-[13px]">
                  <Badge variant="blue">Checked: {missingData.submitted_count}</Badge>
                  <Badge variant={missingData.missing_count > 0 ? 'danger' : 'blue'}>
                    Missing: {missingData.missing_count}
                  </Badge>
                  <span className="text-ink-muted">Total Active: {missingData.total_employees}</span>
                </div>
              )}
            </div>
            <Button variant="white" size="sm" onClick={() => loadMissing(missingDate)} leftIcon={<Icon as={RefreshCw} size={14} />}>
              Refresh
            </Button>
          </Surface>

          <DataTable
            title={`Employees Not Yet Checked on ${missingDate} (${missingData?.missing_count ?? 0})`}
            loading={loadingMissing}
            data={missingData?.missing_employees || []}
            columns={[
              {
                key: 'full_name',
                label: 'Employee',
                render: (_, r) => (
                  <div>
                    <div className="font-bold text-ink">{r.full_name}</div>
                    <div className="text-[12px] text-ink-muted">
                      {r.employee_code} &bull; {r.position_title || '-'}
                    </div>
                  </div>
                ),
              },
              { key: 'department_name', label: 'Department' },
              { key: 'site_name', label: 'Site' },
              { key: 'supervisor_name', label: 'Superior' },
              { key: 'phone', label: 'Phone', render: (v) => v || '-' },
            ]}
          />
        </>
      )}
    </div>
  );
}
