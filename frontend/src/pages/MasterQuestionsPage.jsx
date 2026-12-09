import { useEffect, useMemo, useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  Pencil,
  Plus,
  Save,
  SlidersHorizontal,
  Trash2,
  X,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import {
  Badge,
  Button,
  Heading,
  Icon,
  NumberInput,
  Surface,
  Switch,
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
import { useAuth } from '../context/AuthContext';
import { useConfirm } from '../context/ConfirmContext';
import { useToast } from '../context/ToastContext';
import { useDebounce } from '../hooks/useDebounce';
import { usePaginatedQuery } from '../hooks/usePaginatedQuery';
import {
  CATEGORY_OPTIONS,
  getCategoryLabel,
  getStatusBadgeVariant,
  RISK_LEVEL_OPTIONS,
} from '../utils/format';

const ACTIVE_FILTER_OPTIONS = [
  { value: '', label: 'All (Active & Inactive)' },
  { value: 'true', label: 'Active Only' },
  { value: 'false', label: 'Inactive Only' },
];

const CATEGORY_FILTER_OPTIONS = [
  { value: '', label: 'All Categories' },
  ...CATEGORY_OPTIONS.map((c) => ({ value: c.value, label: c.label })),
];

const DEFAULT_OPTIONS_TEMPLATE = [
  { label_en: 'No symptoms / Fully fit', label_id: 'Tidak ada keluhan / Sangat bugar', risk_level: 'SAFE', risk_points: 0, is_active: true },
  { label_en: 'Mild issue / Manageable with caution', label_id: 'Keluhan ringan / Perlu perhatian', risk_level: 'CAUTION', risk_points: 15, is_active: true },
  { label_en: 'Severe issue / Not fit to work', label_id: 'Keluhan berat / Tidak layak bekerja', risk_level: 'UNFIT', risk_points: 45, is_active: true },
];

export function MasterQuestionsPage({ initialSearch = '', searchNonce = 0 }) {
  const { hasPermission } = useAuth();
  const confirm = useConfirm();
  const toast = useToast();

  const canEdit = hasPermission('ftw:master_manage');

  const [search, setSearch] = useState(initialSearch);
  const [catFilter, setCatFilter] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const debouncedSearch = useDebounce(search, 300);

  // Quiz Randomization Config
  const [showConfig, setShowConfig] = useState(false);
  const [cfg, setCfg] = useState(null);
  const [savingCfg, setSavingCfg] = useState(false);

  // Add/Edit Question Form
  const [showQForm, setShowQForm] = useState(false);
  const [editingQ, setEditingQ] = useState(null);
  const [qForm, setQForm] = useState({
    code: '',
    category: 'FATIGUE',
    text_en: '',
    text_id: '',
    help_text_en: '',
    help_text_id: '',
    is_mandatory: false,
    is_active: true,
    options: DEFAULT_OPTIONS_TEMPLATE,
  });
  const [savingQ, setSavingQ] = useState(false);

  // Expanded question card to manage its master answer options
  const [expandedId, setExpandedId] = useState(null);
  const [newOptForm, setNewOptForm] = useState({
    label_en: '',
    label_id: '',
    risk_level: 'SAFE',
    risk_points: 0,
    is_active: true,
  });
  const [editingOptId, setEditingOptId] = useState(null);
  const [editOptForm, setEditOptForm] = useState({
    label_en: '',
    label_id: '',
    risk_level: 'SAFE',
    risk_points: 0,
    is_active: true,
  });

  useEffect(() => {
    if (searchNonce > 0 && initialSearch) setSearch(initialSearch);
  }, [initialSearch, searchNonce]);

  useEffect(() => {
    apiRequest('/ftw/config')
      .then((res) => setCfg(res))
      .catch((err) => toast.error(err.message || 'Failed to load randomization settings.'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const queryParams = useMemo(
    () => ({
      search: debouncedSearch || undefined,
      category: catFilter || undefined,
      is_active: activeFilter === '' ? undefined : activeFilter === 'true',
    }),
    [debouncedSearch, catFilter, activeFilter]
  );

  const qQuery = usePaginatedQuery('/ftw/questions', { params: queryParams, pageSize: 15 });

  const handleSaveConfig = async (e) => {
    e.preventDefault();
    if (!cfg) return;
    setSavingCfg(true);
    try {
      const updated = await apiRequest('/ftw/config', {
        method: 'PATCH',
        body: {
          questions_per_session: Number(cfg.questions_per_session),
          shuffle_questions: cfg.shuffle_questions,
          shuffle_options: cfg.shuffle_options,
          caution_score_threshold: Number(cfg.caution_score_threshold),
          unfit_score_threshold: Number(cfg.unfit_score_threshold),
          min_sleep_hours_safe: Number(cfg.min_sleep_hours_safe),
          min_sleep_hours_caution: Number(cfg.min_sleep_hours_caution),
        },
      });
      setCfg(updated);
      toast.success('Randomization & fitness threshold settings updated.');
    } catch (err) {
      toast.error(err.message || 'Failed to save randomization settings.');
    } finally {
      setSavingCfg(false);
    }
  };

  const openCreateQuestion = () => {
    setEditingQ(null);
    setQForm({
      code: '',
      category: 'FATIGUE',
      text_en: '',
      text_id: '',
      help_text_en: '',
      help_text_id: '',
      is_mandatory: false,
      is_active: true,
      options: DEFAULT_OPTIONS_TEMPLATE.map((o) => ({ ...o })),
    });
    setShowQForm(true);
  };

  const openEditQuestion = (q) => {
    setEditingQ(q);
    setQForm({
      code: q.code,
      category: q.category,
      text_en: q.text_en,
      text_id: q.text_id,
      help_text_en: q.help_text_en || '',
      help_text_id: q.help_text_id || '',
      is_mandatory: q.is_mandatory,
      is_active: q.is_active,
      options: [],
    });
    setShowQForm(true);
  };

  const handleSaveQuestion = async (e) => {
    e.preventDefault();
    setSavingQ(true);
    try {
      if (editingQ) {
        await apiRequest(`/ftw/questions/${editingQ.id}`, {
          method: 'PATCH',
          body: {
            code: qForm.code.trim(),
            category: qForm.category,
            text_en: qForm.text_en.trim(),
            text_id: qForm.text_id.trim(),
            help_text_en: qForm.help_text_en.trim() || null,
            help_text_id: qForm.help_text_id.trim() || null,
            is_mandatory: qForm.is_mandatory,
            is_active: qForm.is_active,
          },
        });
        toast.success(`Master question ${qForm.code} updated.`);
      } else {
        const cleanOpts = qForm.options.filter((o) => o.label_en.trim() && o.label_id.trim());
        if (cleanOpts.length < 2) {
          toast.warning('Please provide at least 2 bilingual (EN & ID) answer choices.');
          setSavingQ(false);
          return;
        }
        const created = await apiRequest('/ftw/questions', {
          method: 'POST',
          body: {
            code: qForm.code.trim(),
            category: qForm.category,
            text_en: qForm.text_en.trim(),
            text_id: qForm.text_id.trim(),
            help_text_en: qForm.help_text_en.trim() || null,
            help_text_id: qForm.help_text_id.trim() || null,
            is_mandatory: qForm.is_mandatory,
            is_active: qForm.is_active,
            options: cleanOpts.map((o) => ({
              label_en: o.label_en.trim(),
              label_id: o.label_id.trim(),
              risk_level: o.risk_level,
              risk_points: Number(o.risk_points) || 0,
              is_active: o.is_active,
            })),
          },
        });
        toast.success(`Master question ${created.code} added to bank.`);
        setExpandedId(created.id);
      }
      setShowQForm(false);
      setEditingQ(null);
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to save master question.');
    } finally {
      setSavingQ(false);
    }
  };

  const handleToggleQuestionActive = async (q) => {
    try {
      await apiRequest(`/ftw/questions/${q.id}`, {
        method: 'PATCH',
        body: { is_active: !q.is_active },
      });
      toast.success(`Question ${q.code} is now ${!q.is_active ? 'Active' : 'Inactive'}.`);
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to update question status.');
    }
  };

  const handleDeleteQuestion = async (q) => {
    const ok = await confirm({
      title: `Delete Master Question ${q.code}?`,
      message: 'Historical submissions will keep their text snapshots, but this question will be removed from the master bank.',
      confirmLabel: 'Delete Question',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await apiRequest(`/ftw/questions/${q.id}`, { method: 'DELETE' });
      toast.success(`Question ${q.code} deleted.`);
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to delete question.');
    }
  };

  const handleAddOption = async (e, questionId) => {
    e.preventDefault();
    if (!newOptForm.label_en.trim() || !newOptForm.label_id.trim()) {
      toast.warning('Please fill both English and Indonesian labels for the answer option.');
      return;
    }
    try {
      await apiRequest(`/ftw/questions/${questionId}/options`, {
        method: 'POST',
        body: {
          label_en: newOptForm.label_en.trim(),
          label_id: newOptForm.label_id.trim(),
          risk_level: newOptForm.risk_level,
          risk_points: Number(newOptForm.risk_points) || 0,
          is_active: newOptForm.is_active,
        },
      });
      setNewOptForm({ label_en: '', label_id: '', risk_level: 'SAFE', risk_points: 0, is_active: true });
      toast.success('Master answer option added.');
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to add answer option.');
    }
  };

  const handleToggleOptionActive = async (opt) => {
    try {
      await apiRequest(`/ftw/options/${opt.id}`, {
        method: 'PATCH',
        body: { is_active: !opt.is_active },
      });
      toast.success(`Answer choice set to ${!opt.is_active ? 'Active' : 'Inactive'}.`);
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to update answer choice status.');
    }
  };

  const handleSaveEditOption = async (optId) => {
    try {
      await apiRequest(`/ftw/options/${optId}`, {
        method: 'PATCH',
        body: {
          label_en: editOptForm.label_en.trim(),
          label_id: editOptForm.label_id.trim(),
          risk_level: editOptForm.risk_level,
          risk_points: Number(editOptForm.risk_points) || 0,
          is_active: editOptForm.is_active,
        },
      });
      setEditingOptId(null);
      toast.success('Answer choice updated.');
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to update answer choice.');
    }
  };

  const handleDeleteOption = async (opt) => {
    const ok = await confirm({
      title: 'Delete Answer Choice?',
      message: `Remove "${opt.label_en}" from this question?`,
      confirmLabel: 'Delete',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await apiRequest(`/ftw/options/${opt.id}`, { method: 'DELETE' });
      toast.success('Answer choice deleted.');
      qQuery.refetch();
    } catch (err) {
      toast.error(err.message || 'Failed to delete answer choice.');
    }
  };

  return (
    <div className="flex flex-col gap-6">
      {/* Toolbar */}
      <Surface elevation="sm" className="p-4 flex flex-wrap items-center justify-between gap-3 relative z-20">
        <div className="flex flex-wrap items-center gap-2.5 flex-1 min-w-0">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Search code, English, or Indonesian question..."
            className="w-full sm:w-[260px]"
          />
          <div className="w-full sm:w-[200px]">
            <SelectDropdown
              options={CATEGORY_FILTER_OPTIONS}
              value={catFilter}
              onChange={setCatFilter}
              placeholder="All Categories"
            />
          </div>
          <div className="w-full sm:w-[180px]">
            <SelectDropdown
              options={ACTIVE_FILTER_OPTIONS}
              value={activeFilter}
              onChange={setActiveFilter}
              placeholder="Active & Inactive"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canEdit && (
            <Button
              variant={showConfig ? 'primary' : 'white'}
              onClick={() => setShowConfig((v) => !v)}
              leftIcon={<Icon as={SlidersHorizontal} size="sm" />}
            >
              Randomization Settings
            </Button>
          )}
          {canEdit && (
            <Button
              variant={showQForm ? 'white' : 'primary'}
              onClick={() => (showQForm ? setShowQForm(false) : openCreateQuestion())}
              leftIcon={<Icon as={showQForm ? X : Plus} size="sm" />}
            >
              {showQForm ? 'Close Form' : 'Add Master Question'}
            </Button>
          )}
        </div>
      </Surface>

      {/* Randomization & Risk Threshold Settings */}
      {canEdit && showConfig && cfg && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div>
              <Heading as="h2" size="lg">Daily Randomization &amp; Fitness Scoring Settings</Heading>
              <Text size="sm" tone="muted">
                Control how many active questions are randomly drawn per check and how Fatigue / Unfit status is triggered.
              </Text>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setShowConfig(false)}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleSaveConfig} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5 items-end">
            <FormField label="Questions Per Daily Check" required>
              <NumberInput
                min={1}
                max={20}
                value={cfg.questions_per_session}
                onChange={(e) => setCfg((p) => ({ ...p, questions_per_session: e.target.value }))}
              />
            </FormField>
            <FormField label="Caution Threshold (Pts)" required>
              <NumberInput
                min={1}
                max={200}
                value={cfg.caution_score_threshold}
                onChange={(e) => setCfg((p) => ({ ...p, caution_score_threshold: e.target.value }))}
              />
            </FormField>
            <FormField label="Unfit Threshold (Pts)" required>
              <NumberInput
                min={5}
                max={300}
                value={cfg.unfit_score_threshold}
                onChange={(e) => setCfg((p) => ({ ...p, unfit_score_threshold: e.target.value }))}
              />
            </FormField>
            <FormField label="Safe Sleep Min (Hrs)" required>
              <NumberInput
                min={3}
                max={10}
                step={0.5}
                value={cfg.min_sleep_hours_safe}
                onChange={(e) => setCfg((p) => ({ ...p, min_sleep_hours_safe: e.target.value }))}
              />
            </FormField>
            <FormField label="Unfit Sleep Below (Hrs)" required>
              <NumberInput
                min={1}
                max={9}
                step={0.5}
                value={cfg.min_sleep_hours_caution}
                onChange={(e) => setCfg((p) => ({ ...p, min_sleep_hours_caution: e.target.value }))}
              />
            </FormField>

            <div className="sm:col-span-2 bg-canvas p-3">
              <Switch
                id="cfg-shuffle-q"
                checked={cfg.shuffle_questions}
                onChange={(val) => setCfg((p) => ({ ...p, shuffle_questions: val }))}
                label="Randomize Question Order Every Session"
                description="Draws a fresh randomized subset from active master questions."
              />
            </div>
            <div className="sm:col-span-2 bg-canvas p-3">
              <Switch
                id="cfg-shuffle-opt"
                checked={cfg.shuffle_options}
                onChange={(val) => setCfg((p) => ({ ...p, shuffle_options: val }))}
                label="Randomize Answer Option Order"
                description="Shuffles active choices on every question to prevent blind clicking."
              />
            </div>
            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={savingCfg} leftIcon={<Icon as={Save} size="sm" />}>
                {savingCfg ? 'Saving...' : 'Save Rules'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Add / Edit Master Question Form */}
      {canEdit && showQForm && (
        <Surface elevation="md" className="p-5 sm:p-6 flex flex-col gap-4 relative z-20">
          <div className="flex items-center justify-between">
            <div>
              <Heading as="h2" size="lg">
                {editingQ ? `Edit Master Question — ${editingQ.code}` : 'Add Bilingual Master Question (EN & ID)'}
              </Heading>
              <Text size="sm" tone="muted">
                Provide both English and Bahasa Indonesia text so employees can switch languages seamlessly.
              </Text>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setShowQForm(false)}>
              <Icon as={X} size="sm" />
            </Button>
          </div>

          <form onSubmit={handleSaveQuestion} className="flex flex-col gap-4">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3.5 items-end">
              <FormField label="Question Code" required>
                <TextInput
                  value={qForm.code}
                  onChange={(e) => setQForm((p) => ({ ...p, code: e.target.value }))}
                  placeholder="FTW-Q13"
                  required
                />
              </FormField>
              <FormField label="Risk Category" required>
                <SelectDropdown
                  options={CATEGORY_OPTIONS.map((c) => ({ value: c.value, label: c.label }))}
                  value={qForm.category}
                  onChange={(v) => setQForm((p) => ({ ...p, category: v }))}
                />
              </FormField>
              <div className="bg-canvas p-2.5">
                <Switch
                  id="q-is-active"
                  checked={qForm.is_active}
                  onChange={(val) => setQForm((p) => ({ ...p, is_active: val }))}
                  label="Active Question"
                  description="Include in random daily draw"
                />
              </div>
              <div className="bg-canvas p-2.5">
                <Switch
                  id="q-is-mandatory"
                  checked={qForm.is_mandatory}
                  onChange={(val) => setQForm((p) => ({ ...p, is_mandatory: val }))}
                  label="Always Include"
                  description="Pin into every daily session"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <FormField label="Question Text (English)" required>
                <Textarea
                  rows={2}
                  value={qForm.text_en}
                  onChange={(e) => setQForm((p) => ({ ...p, text_en: e.target.value }))}
                  placeholder="e.g. Are you experiencing blurred vision or eye fatigue right now?"
                  required
                />
              </FormField>
              <FormField label="Teks Pertanyaan (Bahasa Indonesia)" required>
                <Textarea
                  rows={2}
                  value={qForm.text_id}
                  onChange={(e) => setQForm((p) => ({ ...p, text_id: e.target.value }))}
                  placeholder="cth. Apakah Anda mengalami pandangan buram atau kelelahan mata saat ini?"
                  required
                />
              </FormField>
              <FormField label="Helper Guidance (English, Optional)">
                <TextInput
                  value={qForm.help_text_en}
                  onChange={(e) => setQForm((p) => ({ ...p, help_text_en: e.target.value }))}
                  placeholder="Optional guidance note..."
                />
              </FormField>
              <FormField label="Catatan Bantuan (Bahasa Indonesia, Opsional)">
                <TextInput
                  value={qForm.help_text_id}
                  onChange={(e) => setQForm((p) => ({ ...p, help_text_id: e.target.value }))}
                  placeholder="Catatan panduan opsional..."
                />
              </FormField>
            </div>

            {!editingQ && (
              <div className="bg-canvas p-4 flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <div className="text-[13px] font-bold text-brand uppercase">
                    Initial Master Answer Choices (Shuffled Randomly on Quiz)
                  </div>
                  <Button
                    type="button"
                    variant="white"
                    size="sm"
                    leftIcon={<Icon as={Plus} size={13} />}
                    onClick={() =>
                      setQForm((p) => ({
                        ...p,
                        options: [
                          ...p.options,
                          { label_en: '', label_id: '', risk_level: 'SAFE', risk_points: 0, is_active: true },
                        ],
                      }))
                    }
                  >
                    Add Choice Row
                  </Button>
                </div>

                {qForm.options.map((opt, idx) => (
                  <div key={idx} className="grid grid-cols-1 md:grid-cols-12 gap-2 items-center bg-surface p-3 shadow-xs">
                    <div className="md:col-span-4">
                      <TextInput
                        value={opt.label_en}
                        onChange={(e) =>
                          setQForm((p) => ({
                            ...p,
                            options: p.options.map((item, i) =>
                              i === idx ? { ...item, label_en: e.target.value } : item
                            ),
                          }))
                        }
                        placeholder="Answer label (English)"
                      />
                    </div>
                    <div className="md:col-span-4">
                      <TextInput
                        value={opt.label_id}
                        onChange={(e) =>
                          setQForm((p) => ({
                            ...p,
                            options: p.options.map((item, i) =>
                              i === idx ? { ...item, label_id: e.target.value } : item
                            ),
                          }))
                        }
                        placeholder="Label jawaban (Bahasa Indonesia)"
                      />
                    </div>
                    <div className="md:col-span-2">
                      <SelectDropdown
                        options={RISK_LEVEL_OPTIONS}
                        value={opt.risk_level}
                        onChange={(v) =>
                          setQForm((p) => ({
                            ...p,
                            options: p.options.map((item, i) =>
                              i === idx
                                ? {
                                    ...item,
                                    risk_level: v,
                                    risk_points: v === 'SAFE' ? 0 : v === 'CAUTION' ? 15 : 45,
                                  }
                                : item
                            ),
                          }))
                        }
                      />
                    </div>
                    <div className="md:col-span-1">
                      <NumberInput
                        min={0}
                        max={100}
                        value={opt.risk_points}
                        onChange={(e) =>
                          setQForm((p) => ({
                            ...p,
                            options: p.options.map((item, i) =>
                              i === idx ? { ...item, risk_points: e.target.value } : item
                            ),
                          }))
                        }
                      />
                    </div>
                    <div className="md:col-span-1 flex justify-end">
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() =>
                          setQForm((p) => ({
                            ...p,
                            options: p.options.filter((_, i) => i !== idx),
                          }))
                        }
                      >
                        <Icon as={Trash2} size={14} />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end gap-2">
              <Button type="button" variant="white" onClick={() => setShowQForm(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={savingQ} leftIcon={<Icon as={Save} size="sm" />}>
                {savingQ ? 'Saving...' : editingQ ? 'Update Question' : 'Create Master Question'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Master Questions & Inline Master Answers Accordion List */}
      <div className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <Heading as="h2" size="lg">
            Master Questions &amp; Answer Choices Bank ({qQuery.total})
          </Heading>
          <Text size="sm" tone="muted">
            Toggle Active/Inactive on any question or individual answer choice to control what appears in daily random checks.
          </Text>
        </div>

        {qQuery.items.map((q) => {
          const isOpen = expandedId === q.id;
          return (
            <Surface key={q.id} elevation="sm" className="p-4 sm:p-5 flex flex-col gap-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-extrabold text-brand text-[13px]">{q.code}</span>
                    <Badge variant="sky">{getCategoryLabel(q.category, 'BILINGUAL')}</Badge>
                    <Badge variant={q.is_active ? 'blue' : 'muted'}>
                      {q.is_active ? 'ACTIVE' : 'INACTIVE'}
                    </Badge>
                    {q.is_mandatory && <Badge variant="blue">ALWAYS INCLUDED</Badge>}
                    <span className="text-[12px] text-ink-muted">
                      {q.active_option_count} active / {(q.options || []).length} total answers
                    </span>
                  </div>
                  <div className="font-bold text-ink text-[15px] mt-1.5">{q.text_en}</div>
                  <div className="text-[13px] text-ink-secondary mt-0.5 italic">{q.text_id}</div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {canEdit && (
                    <Switch
                      id={`q-active-${q.id}`}
                      checked={q.is_active}
                      onChange={() => handleToggleQuestionActive(q)}
                      label={q.is_active ? 'Active' : 'Inactive'}
                    />
                  )}
                  <Button
                    variant="white"
                    size="sm"
                    onClick={() => setExpandedId(isOpen ? null : q.id)}
                    leftIcon={<Icon as={isOpen ? ChevronUp : ChevronDown} size={14} />}
                  >
                    Answers ({(q.options || []).length})
                  </Button>
                  {canEdit && (
                    <>
                      <Button
                        variant="white"
                        size="icon"
                        title="Edit Question"
                        onClick={() => openEditQuestion(q)}
                      >
                        <Icon as={Pencil} size={14} />
                      </Button>
                      <Button
                        variant="white"
                        size="icon"
                        title="Delete Question"
                        onClick={() => handleDeleteQuestion(q)}
                      >
                        <Icon as={Trash2} size={14} />
                      </Button>
                    </>
                  )}
                </div>
              </div>

              {isOpen && (
                <div className="bg-canvas p-4 flex flex-col gap-3 mt-1">
                  <div className="text-[12px] font-bold text-brand uppercase">
                    Master Answer Choices for {q.code} (Active choices are shuffled randomly)
                  </div>

                  <div className="flex flex-col gap-2">
                    {(q.options || []).map((opt) => {
                      const isEditingOpt = editingOptId === opt.id;
                      if (isEditingOpt) {
                        return (
                          <div key={opt.id} className="bg-surface p-3 shadow-xs grid grid-cols-1 md:grid-cols-12 gap-2 items-center">
                            <div className="md:col-span-4">
                              <TextInput
                                value={editOptForm.label_en}
                                onChange={(e) => setEditOptForm((p) => ({ ...p, label_en: e.target.value }))}
                                placeholder="English label"
                              />
                            </div>
                            <div className="md:col-span-4">
                              <TextInput
                                value={editOptForm.label_id}
                                onChange={(e) => setEditOptForm((p) => ({ ...p, label_id: e.target.value }))}
                                placeholder="Indonesian label"
                              />
                            </div>
                            <div className="md:col-span-2">
                              <SelectDropdown
                                options={RISK_LEVEL_OPTIONS}
                                value={editOptForm.risk_level}
                                onChange={(v) => setEditOptForm((p) => ({ ...p, risk_level: v }))}
                              />
                            </div>
                            <div className="md:col-span-1">
                              <NumberInput
                                min={0}
                                max={100}
                                value={editOptForm.risk_points}
                                onChange={(e) => setEditOptForm((p) => ({ ...p, risk_points: e.target.value }))}
                              />
                            </div>
                            <div className="md:col-span-1 flex gap-1 justify-end">
                              <Button variant="primary" size="icon" onClick={() => handleSaveEditOption(opt.id)}>
                                <Icon as={Save} size={13} />
                              </Button>
                              <Button variant="white" size="icon" onClick={() => setEditingOptId(null)}>
                                <Icon as={X} size={13} />
                              </Button>
                            </div>
                          </div>
                        );
                      }

                      return (
                        <div
                          key={opt.id}
                          className={`bg-surface p-3 shadow-xs flex flex-wrap items-center justify-between gap-2 ${
                            !opt.is_active ? 'opacity-60' : ''
                          }`}
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <Badge variant={getStatusBadgeVariant(opt.risk_level)}>
                                {opt.risk_level} ({opt.risk_points} pts)
                              </Badge>
                              <Badge variant={opt.is_active ? 'blue' : 'muted'}>
                                {opt.is_active ? 'Active' : 'Inactive'}
                              </Badge>
                            </div>
                            <div className="font-bold text-ink text-[13px] mt-1">{opt.label_en}</div>
                            <div className="text-[12px] text-ink-muted italic">{opt.label_id}</div>
                          </div>
                          {canEdit && (
                            <div className="flex items-center gap-2">
                              <Switch
                                id={`opt-active-${opt.id}`}
                                checked={opt.is_active}
                                onChange={() => handleToggleOptionActive(opt)}
                                label={opt.is_active ? 'Active' : 'Inactive'}
                              />
                              <Button
                                variant="white"
                                size="icon"
                                title="Edit Answer Choice"
                                onClick={() => {
                                  setEditingOptId(opt.id);
                                  setEditOptForm({
                                    label_en: opt.label_en,
                                    label_id: opt.label_id,
                                    risk_level: opt.risk_level,
                                    risk_points: opt.risk_points,
                                    is_active: opt.is_active,
                                  });
                                }}
                              >
                                <Icon as={Pencil} size={13} />
                              </Button>
                              <Button
                                variant="white"
                                size="icon"
                                title="Delete Answer Choice"
                                onClick={() => handleDeleteOption(opt)}
                              >
                                <Icon as={Trash2} size={13} />
                              </Button>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {canEdit && (
                    <form
                      onSubmit={(e) => handleAddOption(e, q.id)}
                      className="grid grid-cols-1 md:grid-cols-12 gap-2 items-end pt-2"
                    >
                      <div className="md:col-span-4">
                        <TextInput
                          value={newOptForm.label_en}
                          onChange={(e) => setNewOptForm((p) => ({ ...p, label_en: e.target.value }))}
                          placeholder="New answer option (English)..."
                        />
                      </div>
                      <div className="md:col-span-4">
                        <TextInput
                          value={newOptForm.label_id}
                          onChange={(e) => setNewOptForm((p) => ({ ...p, label_id: e.target.value }))}
                          placeholder="Pilihan jawaban baru (Bahasa Indonesia)..."
                        />
                      </div>
                      <div className="md:col-span-2">
                        <SelectDropdown
                          options={RISK_LEVEL_OPTIONS}
                          value={newOptForm.risk_level}
                          onChange={(v) =>
                            setNewOptForm((p) => ({
                              ...p,
                              risk_level: v,
                              risk_points: v === 'SAFE' ? 0 : v === 'CAUTION' ? 15 : 45,
                            }))
                          }
                        />
                      </div>
                      <div className="md:col-span-1">
                        <NumberInput
                          min={0}
                          max={100}
                          value={newOptForm.risk_points}
                          onChange={(e) => setNewOptForm((p) => ({ ...p, risk_points: e.target.value }))}
                        />
                      </div>
                      <div className="md:col-span-1">
                        <Button type="submit" variant="primary" size="sm" fullWidth>
                          <Icon as={Plus} size={14} />
                        </Button>
                      </div>
                    </form>
                  )}
                </div>
              )}
            </Surface>
          );
        })}

        <Surface elevation="sm" className="p-3">
          <Pagination
            page={qQuery.page}
            totalPages={qQuery.totalPages}
            total={qQuery.total}
            pageSize={qQuery.pageSize}
            onPageChange={qQuery.setPage}
          />
        </Surface>
      </div>
    </div>
  );
}
