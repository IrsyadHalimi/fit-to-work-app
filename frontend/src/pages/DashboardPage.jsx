import { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  HeartPulse,
  HelpCircle,
  RefreshCw,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { Badge, Button, Heading, Icon, Skeleton, Surface, Text, TextInput } from '../components/atoms';
import { StatCard } from '../components/molecules';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  formatTime,
  getCategoryLabel,
  getStatusBadgeVariant,
  REVIEW_LABELS,
  todayISO,
} from '../utils/format';

export function DashboardPage({ onNavigate }) {
  const { hasPermission } = useAuth();
  const toast = useToast();
  const [checkDate, setCheckDate] = useState(todayISO());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = (targetDate = checkDate) => {
    setLoading(true);
    apiRequest('/analytics/overview', { params: { check_date: targetDate } })
      .then((res) => setData(res))
      .catch((err) => toast.error(err.message || 'Failed to load Fit-To-Work analytics.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load(checkDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [checkDate]);

  if (loading && !data) {
    return (
      <div className="flex flex-col gap-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          {[1, 2, 3, 4].map((i) => (
            <Surface key={i} elevation="sm" className="p-5 flex flex-col gap-3">
              <Skeleton className="h-3.5 w-28" />
              <Skeleton className="h-8 w-20" />
              <Skeleton className="h-3 w-40" />
            </Surface>
          ))}
        </div>
      </div>
    );
  }

  const kpis = data?.kpis || {};
  const riskBreakdown = data?.risk_breakdown || [];
  const attentionCases = data?.attention_cases || [];
  const missingEmployees = data?.missing_employees || [];
  const maxRisk = Math.max(1, ...riskBreakdown.map((r) => r.count || 0));

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            onClick={() => onNavigate?.('daily_check')}
            leftIcon={<Icon as={HeartPulse} size="sm" />}
          >
            Fill Daily FTW Check
          </Button>
          <Button
            variant="white"
            onClick={() => onNavigate?.('monitoring')}
            leftIcon={<Icon as={Activity} size="sm" />}
          >
            Team &amp; Site Monitor
          </Button>
          {(hasPermission('ftw:master_manage') || hasPermission('ftw:view_all')) && (
            <Button
              variant="white"
              onClick={() => onNavigate?.('questions')}
              leftIcon={<Icon as={HelpCircle} size="sm" />}
            >
              Master Q&amp;A ({kpis.active_questions ?? 0}/{kpis.total_questions ?? 0} Active)
            </Button>
          )}
        </div>

        <div className="flex items-center gap-2">
          <TextInput
            type="date"
            value={checkDate}
            onChange={(e) => setCheckDate(e.target.value)}
            className="w-[165px]"
          />
          <Button variant="white" onClick={() => load(checkDate)} leftIcon={<Icon as={RefreshCw} size="sm" />}>
            Refresh
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
        <StatCard
          label="Daily Compliance Rate"
          value={`${kpis.compliance_rate ?? 0}%`}
          subtext={`${kpis.checked_today ?? 0} of ${kpis.total_employees ?? 0} employees checked (${data?.scope === 'ALL_SITE' ? 'All Sites' : 'My Team'})`}
          icon={CheckCircle2}
        />
        <StatCard
          label="Fit To Work Today"
          value={String(kpis.fit_count ?? 0)}
          subtext="Cleared with zero fatigue or illness flags"
          icon={HeartPulse}
        />
        <StatCard
          label="Unfit / Observation Alerts"
          value={`${kpis.unfit_count ?? 0} Unfit • ${kpis.observation_count ?? 0} Obs`}
          subtext={`${kpis.pending_reviews ?? 0} awaiting superior / HSE action`}
          icon={AlertTriangle}
        />
        <StatCard
          label="Not Yet Checked Today"
          value={String(kpis.missing_today ?? 0)}
          subtext="Employees who have not submitted pre-shift check"
          icon={Clock}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Surface elevation="sm" className="p-5 lg:col-span-2 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div>
              <Heading as="h2" size="lg">
                Fatigue &amp; Illness Attention Cases ({attentionCases.length})
              </Heading>
              <Text size="sm" tone="muted">
                Employees flagged UNFIT or OBSERVATION on {checkDate} requiring Superior / HSE action
              </Text>
            </div>
            <Button variant="ghost" size="sm" onClick={() => onNavigate?.('monitoring')}>
              Review All <Icon as={ArrowRight} size={14} />
            </Button>
          </div>

          {attentionCases.length === 0 ? (
            <div className="bg-canvas p-4 text-[13px] text-ink-muted">
              Great news! No UNFIT or OBSERVATION alerts recorded for {checkDate}.
            </div>
          ) : (
            <div className="flex flex-col gap-2.5">
              {attentionCases.map((c) => (
                <div
                  key={c.id}
                  className="bg-canvas p-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-ink text-[14px]">{c.employee_name}</span>
                      <span className="text-[12px] text-ink-muted">({c.employee_code})</span>
                      <Badge variant={getStatusBadgeVariant(c.fitness_status)}>{c.fitness_status}</Badge>
                      <Badge variant={getStatusBadgeVariant(c.review_status)}>
                        {REVIEW_LABELS[c.review_status] || c.review_status}
                      </Badge>
                    </div>
                    <div className="text-[12px] text-ink-muted mt-0.5">
                      {c.department_name} &bull; Superior: {c.supervisor_name} &bull; Checked at{' '}
                      {formatTime(c.check_time)} ({c.shift})
                      {c.sleep_hours !== null && c.sleep_hours !== undefined
                        ? ` • Sleep: ${c.sleep_hours}h`
                        : ''}
                    </div>
                    {(c.risk_flags || []).length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1.5">
                        {c.risk_flags.map((fl) => (
                          <Badge key={fl} variant="danger">
                            {getCategoryLabel(fl, 'BILINGUAL')}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                  <Button variant="primary" size="sm" onClick={() => onNavigate?.('monitoring')}>
                    Take Action
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Surface>

        <Surface elevation="sm" className="p-5 flex flex-col gap-4">
          <div>
            <Heading as="h2" size="lg">
              Risk Categories Triggered
            </Heading>
            <Text size="sm" tone="muted">
              Root causes behind today&apos;s fatigue / illness flags
            </Text>
          </div>

          {riskBreakdown.length === 0 ? (
            <div className="bg-canvas p-4 text-[13px] text-ink-muted">
              No risk factors triggered on {checkDate}.
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {riskBreakdown.map((row) => {
                const pct = Math.round((row.count / maxRisk) * 100);
                return (
                  <div key={row.category} className="flex flex-col gap-1">
                    <div className="flex items-center justify-between text-[12px]">
                      <span className="font-bold text-ink">{getCategoryLabel(row.category, 'BILINGUAL')}</span>
                      <span className="font-bold text-danger">{row.count}</span>
                    </div>
                    <div className="w-full h-2 bg-canvas">
                      <div className="h-full bg-danger" style={{ width: `${Math.max(10, pct)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="mt-2 pt-3 flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Heading as="h3" size="md">
                Not Yet Checked ({kpis.missing_today ?? 0})
              </Heading>
              <Button variant="ghost" size="sm" onClick={() => onNavigate?.('monitoring')}>
                View All
              </Button>
            </div>
            {missingEmployees.length === 0 ? (
              <div className="bg-sky-tint p-3 text-[12px] font-semibold text-brand">
                100% of employees have submitted today&apos;s Fit-To-Work check!
              </div>
            ) : (
              <div className="flex flex-col gap-1.5">
                {missingEmployees.map((u) => (
                  <div key={u.id} className="bg-canvas px-3 py-2 flex items-center justify-between text-[12px]">
                    <span className="font-bold text-ink">{u.full_name}</span>
                    <span className="text-ink-muted">{u.department_name}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Surface>
      </div>
    </div>
  );
}
