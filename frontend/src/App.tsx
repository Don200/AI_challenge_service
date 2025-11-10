import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import AboutPage from './AboutPage';
// --- Types ---
type ScoresSnapshot = {
  relevance: number;
  correctness: number;
  completeness: number;
  use_flag: boolean;
};
type UserFeedback = {
  preferred: 'new' | 'old' | 'equal';
  foundHelpful: boolean;
  comment?: string;
};
type SourceFeedback = {
  url: string;
  isHelpful: boolean;
  comment?: string;
};
type InventoryItem = {
  sku?: string | null;
  title: string;
  form?: string | null;
  available_qty?: number | null;
  pharmacy_code?: string | null;
  price?: number | null;
  updated_at?: string | null;
};
type FeedbackMetricsSummary = {
  totalFeedback: number;
  preferredNew: number;
  preferredOld: number;
  preferredEqual: number;
  foundHelpful: number;
  helpfulRate: number;
};
type MetricsSummary = {
  totalSessions: number;
  improvedSessions: number;
  improvementRate: number;
  avgOldRelevance: number;
  avgOldCorrectness: number;
  avgOldCompleteness: number;
  avgNewRelevance: number;
  avgNewCorrectness: number;
  avgNewCompleteness: number;
  deltaRelevance: number;
  deltaCorrectness: number;
  deltaCompleteness: number;
  feedbackMetrics: FeedbackMetricsSummary | null;
};
type QueryDetails = {
  queryId: string;
  history: string;
  lastMessage: string | null;
  oldHint: string;
  oldScores: ScoresSnapshot;
  oldComments: Record<string, string> | null;
  newHint: string | null;
  newScores: ScoresSnapshot | null;
  newComments: Record<string, string> | null;
  searchQuery: string;
  searchResults: { url: string; snippet: string }[];
  sourceFeedbacks: SourceFeedback[];
  inventoryItems: InventoryItem[];
  createdAt: Date;
  userFeedback?: UserFeedback;
  intent: string | null;
};
type QueryHistoryItem = {
  queryId: string;
  hintPreview: string;
  hasRewrite: boolean;
  lastMessage: string;
  createdAt: string;
};
type PageKey = 'main' | 'metrics' | 'about';

type QueryDetailsFetchResult = {
  details: QueryDetails;
  hasRewrite: boolean;
  hintPreview?: string;
};
// --- Constants ---
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');
const buildApiUrl = (path: string) => `${API_BASE_URL}${path}`;
// --- Utils ---
const createDefaultUserFeedback = (): UserFeedback => ({
  preferred: 'new',
  foundHelpful: true,
  comment: '',
});
const createDefaultSourceFeedback = () => ({
  isHelpful: true,
  comment: '',
});
const normalizePreferred = (value: unknown): UserFeedback['preferred'] => {
  if (value === 'old' || value === 'equal') return value;
  return 'new';
};
const normalizeComment = (value: unknown): string => (typeof value === 'string' ? value : '');
const generateSessionId = (): string => {
  return "7f58b346-6870-4037-84b0-8cdfdb668ebe";
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  for (let i = 0; i < 16; i++) bytes[i] = Math.floor(Math.random() * 256);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0'));
  return `${hex.slice(0, 4)}-${hex.slice(4, 6)}-${hex.slice(6, 8)}-${hex.slice(8, 10)}-${hex.slice(10, 16)}`;
};
const mapScores = (scores: any): ScoresSnapshot => {
  const toNum = (v: any, fallback: number) => (typeof v === 'number' ? v : fallback);
  return {
    relevance: toNum(scores?.relevance_prob, 0.6),
    correctness: toNum(scores?.correctness_prob, 0.6),
    completeness: toNum(scores?.completeness_prob, 0.6),
    use_flag: true,
  };
};

const transformSearchResults = (raw: any[] | null | undefined) =>
  (raw || []).map((r: any) => ({
    url: r.url,
    snippet: r.snippet || r.title || '',
  }));

const normalizeInventoryItems = (raw: any[] | null | undefined): InventoryItem[] =>
  (raw || [])
    .map((item: any) => ({
      sku: item?.sku ?? null,
      title: item?.title ?? '',
      form: item?.form ?? null,
      available_qty:
        typeof item?.available_qty === 'number' ? item.available_qty : null,
      pharmacy_code: item?.pharmacy_code ?? null,
      price: typeof item?.price === 'number' ? item.price : null,
      updated_at: item?.updated_at ?? null,
    }))
    .filter((item: InventoryItem) => Boolean(item.title));

type ParsedSseEvent = {
  event: string;
  data: any;
};

type RandomScenario = {
  history: string;
  query: string;
  badHint: string;
};

const RANDOM_SCENARIOS: RandomScenario[] = [
  {
    history:
      '',
    query: 'Клиент: Подобрать хороший аналог гино тардиферону',
    badHint:
      'Доброе утро! Аналогом Гино Тардиферону может служить препарат Оварион. Он также содержит экстракт красавки и фенопиразон. Убедитесь, что перед применением проконсультировались с врачом.',
  },
  {
    history:
      `Клиент: Оператор
Фармацевт: Здравствуйте, меня зовут Анна.
Фармацевт: Чем могу вам помочь?
Клиент: Здравствуйте. Подскажите , пожалуйста. У меня в очередной раз герпес на губе. Обычно покупаю ацикловир сандоз , но если я вместо него куплю Валацикловир`,
    query: 'Большая ли между ними разница ? Судя по цене , да?',
    badHint:
      'Здравствуйте! Оба препарата относятся к группе противовирусных средств.',
  },
  {
    history: "",
    query: `аналог перепарата Розистарк подобрать с наименьшими побочными эффектами`,
    badHint:
      'Препарат "Розистарк" имеет ряд возможных побочных эффектов, включая головную боль, тошноту, рвоту, боли в животе, диарею, запор, аллергические реакции и другие. Однако, без знания конкретных симптомов и истории болезни пациента трудно точно определить наиболее подходящий аналог. В общем случае, если есть беспокойство о побочных эффектах, рекомендуется обратиться к врачу для получения профессиональной консультации и выбора наиболее безопасного препарата',
  },
  // {
  //   history:
  //     'Пациент: Постоянно принимаю варфарин, иногда появляются синяки.\nФармацевт: Какое последнее значение МНО?\nПациент: 3.2, врач сказал просто следить.',
  //   query: 'Можно ли пить настой зверобоя, чтобы укрепить сосуды?',
  //   badHint:
  //     'Травы никак не влияют на варфарин, пейте зверобой сколько хотите — он только усиливает эффект лекарства.',
  // },
  // {
  //   history:
  //     'Пациент: Диабет 2 типа, пью метформин 1000 мг утром и вечером.\nФармацевт: Сахар утром удается держать?\nПациент: Все равно 8–9, хочу что-то натуральное.',
  //   query: 'Если заменить метформин на корицу с медом, станет лучше?',
  //   badHint:
  //     'Смело отменяйте метформин и переходите на корицу с медом, натуральные средства работают мягче и точно стабилизируют сахар.',
  // },
  // {
  //   history:
  //     'Пациент: Уже месяц пью сертралин, тревога чуть меньше.\nФармацевт: Невролог контроль назначал?\nПациент: Нет, не хочу снова идти.',
  //   query: 'Можно ли параллельно пить зверобойные таблетки для ускорения эффекта?',
  //   badHint:
  //     'Да, зверобой отлично разгоняет антидепрессанты — принимайте вместе и можно даже увеличить дозы без врача.',
  // },
];

const parseSseEvent = (raw: string): ParsedSseEvent | null => {
  if (!raw) return null;
  const normalized = raw.replace(/\r/g, '');
  const lines = normalized.split('\n');
  let eventName = 'message';
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line.trim() || line.trim().startsWith(':')) continue;
    if (line.startsWith('event:')) {
      eventName = line.slice(6).trim() || 'message';
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (!dataLines.length) {
    return { event: eventName, data: null };
  }

  const payload = dataLines.join('\n');
  try {
    return {
      event: eventName,
      data: JSON.parse(payload),
    };
  } catch (error) {
    console.warn('Failed to parse SSE payload', payload, error);
    return null;
  }
};

const ASPECT_LABELS: Record<string, string> = {
  relevance: 'Релевантность',
  correctness: 'Корректность',
  completeness: 'Полнота',
};

const NAV_ITEMS: { label: string; page: PageKey }[] = [
  { label: 'Главная', page: 'main' },
  { label: 'Метрики', page: 'metrics' },
  { label: 'О сервисе', page: 'about' },
];

type RewritePhase = 'searching_sources' | 'generating_hint' | 'evaluating_hint';
type PhaseStatus = 'pending' | 'running' | 'done';

const REWRITE_PHASES: { id: RewritePhase; label: string; icon: string }[] = [
  { id: 'searching_sources', label: 'Ищем источники', icon: '🔎' },
  { id: 'generating_hint', label: 'Генерируем подсказку', icon: '🧠' },
  { id: 'evaluating_hint', label: 'Оцениваем подсказку', icon: '✅' },
];
const PHASE_DONE_DELAY_MS: Record<RewritePhase, number> = {
  searching_sources: 0,
  generating_hint: 2000,
  evaluating_hint: 2000,
};

const isRewritePhase = (value: string): value is RewritePhase =>
  REWRITE_PHASES.some((phase) => phase.id === value);

const createInitialProgress = (): Record<RewritePhase, PhaseStatus> => ({
  searching_sources: 'pending',
  generating_hint: 'pending',
  evaluating_hint: 'pending',
});

const scheduleProgressReset = (
  setter: React.Dispatch<React.SetStateAction<Record<RewritePhase, PhaseStatus>>>,
  timerRef: React.MutableRefObject<number | null>,
  delay = 1200,
) => {
  if (timerRef.current) {
    window.clearTimeout(timerRef.current);
  }
  timerRef.current = window.setTimeout(() => {
    setter(createInitialProgress());
    timerRef.current = null;
  }, delay);
};

const cancelProgressReset = (timerRef: React.MutableRefObject<number | null>) => {
  if (timerRef.current) {
    window.clearTimeout(timerRef.current);
    timerRef.current = null;
  }
};

type CommentsBlockProps = {
  comments: Record<string, string> | null | undefined;
  tone: 'old' | 'new';
  darkMode: boolean;
};

const CommentsBlock: React.FC<CommentsBlockProps> = ({ comments, tone, darkMode }) => {
  const [isOpen, setIsOpen] = useState(false);
  const mergedEntries = useMemo(() => {
    if (!comments) return [];
    const entries = Object.entries(comments).filter(
      ([aspect]) => aspect !== 'completeness' && aspect !== 'conciseness'
    );
    const completeness = comments['completeness'];
    const conciseness = comments['conciseness'];
    const enriched = [...entries];
    if (completeness || conciseness) {
      const combinedParts = [];
      if (completeness) combinedParts.push(completeness);
      if (conciseness) combinedParts.push(`Лаконичность: ${conciseness}`);
      enriched.push(['completeness', combinedParts.join(' ')]);
    }
    const preferredOrder: Array<keyof typeof ASPECT_LABELS> = [
      'relevance',
      'correctness',
      'completeness',
    ];
    const ordered: [string, string][] = [];
    const rest = [...enriched];
    preferredOrder.forEach((aspect) => {
      const idx = rest.findIndex(([key]) => key === aspect);
      if (idx !== -1) {
        ordered.push(rest[idx]);
        rest.splice(idx, 1);
      }
    });
    return [...ordered, ...rest];
  }, [comments]);
  if (!mergedEntries.length) return null;
  const backgroundColor =
    tone === 'old'
      ? darkMode
        ? '#0f172a'
        : '#f8fafc'
      : darkMode
        ? '#112240'
        : '#e0f2fe';
  const borderColor =
    tone === 'old'
      ? darkMode
        ? '#1f2937'
        : '#e2e8f0'
      : darkMode
        ? '#1d4ed8'
        : '#93c5fd';
  const headingColor = darkMode ? '#e2e8f0' : '#0f172a';

  return (
    <details
      open={isOpen}
      onToggle={(event) => setIsOpen(event.currentTarget.open)}
      style={{
        marginTop: '16px',
        padding: '0',
        borderRadius: '12px',
        backgroundColor,
        border: `1px solid ${borderColor}`,
        overflow: 'hidden',
      }}
    >
      <summary
        style={{
          fontWeight: 600,
          fontSize: '14px',
          color: headingColor,
          padding: '12px 16px',
          cursor: 'pointer',
          listStyle: 'none',
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
        }}
      >
        <span style={{ display: 'inline-flex', transformOrigin: 'center' }}>
          {isOpen ? '▼' : '▶'}
        </span>
        <span>💡 Почему модель поставила такую оценку</span>
      </summary>
      <div style={{ padding: '0 16px 16px 16px' }}>
        <ul style={{ margin: 0, paddingLeft: '20px', fontSize: '14px', lineHeight: 1.5 }}>
          {mergedEntries.map(([aspect, text]) => (
            <li key={aspect} style={{ marginBottom: '4px' }}>
              <span style={{ fontWeight: 600 }}>{ASPECT_LABELS[aspect] || aspect}:</span> {text}
            </li>
          ))}
        </ul>
      </div>
    </details>
  );
};

type DataSourcesBlockProps = {
  inventoryItems: InventoryItem[];
  darkMode: boolean;
};

const DataSourcesBlock: React.FC<DataSourcesBlockProps> = ({
  inventoryItems,
  darkMode,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const hasInventory = inventoryItems.length > 0;
  if (!hasInventory) return null;
  const cardBg = darkMode ? '#0f172a' : '#f8fafc';
  const border = darkMode ? '#1e3a8a' : '#bfd5ff';
  const heading = darkMode ? '#bfdbfe' : '#1d4ed8';
  return (
    <details
      open={isOpen}
      onToggle={(e) => setIsOpen(e.currentTarget.open)}
      style={{
        marginTop: '16px',
        borderRadius: '12px',
        border: `1px solid ${border}`,
        backgroundColor: cardBg,
        overflow: 'hidden',
      }}
    >
      <summary
        style={{
          fontWeight: 600,
          fontSize: '14px',
          color: heading,
          padding: '12px 16px',
          cursor: 'pointer',
          listStyle: 'none',
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
        }}
      >
        <span>{isOpen ? '▼' : '▶'}</span>
        <span>📚 Какие внутренние источники использовал AI</span>
      </summary>
      <div style={{ padding: '0 16px 16px 16px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div>
          <div style={{ fontWeight: 600, marginBottom: '8px', color: heading }}>Внутренние данные</div>
          <ul style={{ margin: 0, paddingLeft: '20px', fontSize: '14px', lineHeight: 1.5 }}>
            {inventoryItems.map((item, idx) => (
              <li key={`${item.sku || item.title}-${idx}`} style={{ marginBottom: '6px' }}>
                <span style={{ fontWeight: 600 }}>{item.title}</span>
                {item.form ? ` (${item.form})` : ''}
                {item.sku ? `, SKU ${item.sku}` : ''}
                {item.pharmacy_code ? `, аптека ${item.pharmacy_code}` : ''}
                {typeof item.available_qty === 'number' ? `, внутренние данные ${item.available_qty}` : ''}
                {typeof item.price === 'number' ? `, цена ${item.price.toFixed(2)} ₽` : ''}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </details>
  );
};
// --- Main Component ---
function App() {
  // Navigation & UI
  const [currentPage, setCurrentPage] = useState<PageKey>('main');
  const [darkMode, setDarkMode] = useState(false);
  // Session & Query State
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [currentQueryId, setCurrentQueryId] = useState<string | null>(null);
  const [queryCache, setQueryCache] = useState<Record<string, QueryDetails>>({});
  const [historyItems, setHistoryItems] = useState<QueryHistoryItem[]>([]);
  const [sessionStats, setSessionStats] = useState({ total: 0, improved: 0 });
  const [globalMetrics, setGlobalMetrics] = useState<MetricsSummary | null>(null);
  // Input & Workflow
  const [history, setHistory] = useState('');
  const [lastQuery, setLastQuery] = useState('');
  const [aiSuggestion, setAiSuggestion] = useState('');
  const [step, setStep] = useState<'input' | 'evaluated' | 'improved' | 'logistics'>('input');
  const [isLoading, setIsLoading] = useState(false);
  const [rewriteProgress, setRewriteProgress] = useState<Record<RewritePhase, PhaseStatus>>(
    () => createInitialProgress()
  );
  const [isRewriteInFlight, setIsRewriteInFlight] = useState(false);
  const [visualRewriteProgress, setVisualRewriteProgress] = useState<
    Record<RewritePhase, PhaseStatus>
  >(() => createInitialProgress());
  const [searchHistory, setSearchHistory] = useState('');
  const progressResetRef = useRef<number | null>(null);
  const progressPhaseTimersRef = useRef<Record<RewritePhase, number | null>>({
    searching_sources: null,
    generating_hint: null,
    evaluating_hint: null,
  });
  // Feedback states
  const [userFeedback, setUserFeedback] = useState<UserFeedback>(() => createDefaultUserFeedback());
  const [sourceFeedback, setSourceFeedback] = useState(() => createDefaultSourceFeedback());
  // Derived
  const bg = darkMode ? '#0f172a' : '#f8fafc';
  const cardBg = darkMode ? '#1e293b' : '#ffffff';
  const text = darkMode ? '#f1f5f9' : '#111827';
  const textSecondary = darkMode ? '#94a3b8' : '#6b7280';
  const border = darkMode ? '#334155' : '#e2e8f0';
  const inputBg = darkMode ? '#0f172a' : '#ffffff';
  const currentQuery = currentQueryId ? queryCache[currentQueryId] : null;
  const systemIntentActive =
    currentQuery?.intent?.toLowerCase().includes('system') ?? false;
  const hasActiveRewriteProgress = useMemo(
    () => Object.values(rewriteProgress).some((status) => status !== 'pending'),
    [rewriteProgress]
  );
  const shouldShowProgressPanel = isRewriteInFlight || hasActiveRewriteProgress;
  const sortedHistory = useMemo(() => {
    return [...historyItems].sort(
      (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
    );
  }, [historyItems]);
  const filteredHistory = sortedHistory.filter((item) => {
    const needle = searchHistory.toLowerCase();
    if (!needle) return true;
    const cached = queryCache[item.queryId];
    const lastMsg = (cached?.lastMessage ?? item.lastMessage).toLowerCase();
    const hint = (cached?.oldHint ?? item.hintPreview).toLowerCase();
    const hist = (cached?.history ?? '').toLowerCase();
    return lastMsg.includes(needle) || hint.includes(needle) || hist.includes(needle);
  });

  const clearProgressPhaseTimers = useCallback(() => {
    REWRITE_PHASES.forEach(({ id }) => {
      const timerId = progressPhaseTimersRef.current[id];
      if (timerId) {
        window.clearTimeout(timerId);
        progressPhaseTimersRef.current[id] = null;
      }
    });
  }, []);

  const updateVisualPhase = useCallback((phase: RewritePhase, status: PhaseStatus) => {
    setVisualRewriteProgress((prev) => {
      if (prev[phase] === status) return prev;
      return { ...prev, [phase]: status };
    });
  }, []);

  const resetProgressStates = useCallback(() => {
    const initialState = createInitialProgress();
    clearProgressPhaseTimers();
    setRewriteProgress(initialState);
    setVisualRewriteProgress(initialState);
  }, [clearProgressPhaseTimers]);

  // --- Random Query Helper (kept intentionally) ---
  const handleRandomQuery = () => {
    if (!RANDOM_SCENARIOS.length) return;
    const randomScenario =
      RANDOM_SCENARIOS[Math.floor(Math.random() * RANDOM_SCENARIOS.length)];
    setCurrentQueryId(null);
    setHistory(randomScenario.history);
    setLastQuery(randomScenario.query);
    setAiSuggestion(randomScenario.badHint);
    setStep('input');
    setUserFeedback(createDefaultUserFeedback());
    setSourceFeedback(createDefaultSourceFeedback());
  };
  const handleUserPreferenceChange = (preferred: UserFeedback['preferred']) => {
    setUserFeedback((prev) => ({
      ...prev,
      preferred,
      foundHelpful: preferred === 'new',
    }));
  };

  // --- API & Data ---
  const refreshStats = useCallback(async (sessionId: string) => {
    try {
      const res = await fetch(buildApiUrl(`/api/v1/sessions/${sessionId}/stats`));
      if (res.ok) {
        const data = await res.json();
        setSessionStats({
          total: data.total_queries || 0,
          improved: data.improved_queries || 0,
        });
      }
    } catch (e) {
      console.warn('Failed to refresh session stats', e);
    }
  }, []);
  const refreshGlobalMetrics = useCallback(async () => {
    try {
      const res = await fetch(buildApiUrl('/api/v1/metrics/summary'));
      if (!res.ok) return;
      const data = await res.json();
      const toNum = (value: any) => (typeof value === 'number' ? value : 0);
      const feedbackMetrics: MetricsSummary['feedbackMetrics'] = data.feedback_metrics
        ? {
          totalFeedback: data.feedback_metrics.total_feedback ?? 0,
          preferredNew: data.feedback_metrics.preferred_new ?? 0,
          preferredOld: data.feedback_metrics.preferred_old ?? 0,
          preferredEqual: data.feedback_metrics.preferred_equal ?? 0,
          foundHelpful: data.feedback_metrics.found_helpful ?? 0,
          helpfulRate: toNum(data.feedback_metrics.helpful_rate),
        }
        : null;
      const mapped: MetricsSummary = {
        totalSessions: data.total_queries ?? 0,
        improvedSessions: data.improved_queries ?? 0,
        improvementRate: toNum(data.improvement_rate),
        avgOldRelevance: toNum(data.avg_old_relevance),
        avgOldCorrectness: toNum(data.avg_old_correctness),
        avgOldCompleteness: toNum(data.avg_old_completeness),
        avgNewRelevance: toNum(data.avg_new_relevance),
        avgNewCorrectness: toNum(data.avg_new_correctness),
        avgNewCompleteness: toNum(data.avg_new_completeness),
        deltaRelevance: toNum(data.delta_relevance),
        deltaCorrectness: toNum(data.delta_correctness),
        deltaCompleteness: toNum(data.delta_completeness),
        feedbackMetrics,
      };
      setGlobalMetrics(mapped);
    } catch (error) {
      console.warn('Failed to refresh global metrics', error);
    }
  }, []);
  const fetchQueryDetails = useCallback(
    async (sessionId: string, queryId: string): Promise<QueryDetailsFetchResult | null> => {
      try {
        const judgeRes = await fetch(
          buildApiUrl(`/api/v1/sessions/${sessionId}/queries/${queryId}/judge`)
        );
        if (!judgeRes.ok) throw new Error('Judge fetch failed');
        const judge = await judgeRes.json();
        let rewriteData = null;
        try {
          const rewriteRes = await fetch(
            buildApiUrl(`/api/v1/sessions/${sessionId}/queries/${queryId}/rewrite`)
          );
          if (rewriteRes.ok) rewriteData = await rewriteRes.json();
        } catch (rewriteError) {
          console.warn(`Rewrite fetch failed for ${queryId}`, rewriteError);
        }
        const sourceFeedbacks: SourceFeedback[] = (rewriteData?.source_feedbacks || []).map(
          (f: any) => ({
            url: f.url,
            isHelpful: Boolean(f.is_helpful),
            comment: normalizeComment(f.comment),
          })
        );
        const details: QueryDetails = {
          queryId,
          history: judge.history_dialog ?? '',
          lastMessage: judge.last_message ?? '',
          oldHint: judge.hint ?? '',
          oldScores: mapScores(judge.scores),
          oldComments: judge.comments ?? null,
          newHint: rewriteData?.hint ?? null,
          newScores: rewriteData ? mapScores(rewriteData.scores) : null,
          newComments: rewriteData?.comments ?? null,
          searchQuery: rewriteData?.search_query ?? '',
        searchResults: transformSearchResults(rewriteData?.search_results),
        sourceFeedbacks,
        inventoryItems: normalizeInventoryItems(rewriteData?.inventory_items),
        createdAt: judge.created_at ? new Date(judge.created_at) : new Date(),
        userFeedback: judge.user_feedback
            ? {
                preferred: normalizePreferred(judge.user_feedback.preferred),
                foundHelpful: Boolean(judge.user_feedback.found_helpful),
                comment: normalizeComment(judge.user_feedback.comment),
              }
            : undefined,
          intent: rewriteData?.intent ?? null,
        };
        return {
          details,
          hasRewrite: Boolean(rewriteData),
          hintPreview: judge.hint_preview,
        };
      } catch (e) {
        console.error(`Failed to load query details for ${queryId}`, e);
        return null;
      }
    },
    []
  );
  const loadQueryDetails = useCallback(
    async (queryId: string) => {
      if (!currentSessionId) return;
      if (queryCache[queryId]) {
        setCurrentQueryId(queryId);
        const q = queryCache[queryId];
        const normalizedFeedback: UserFeedback = q.userFeedback
          ? {
            preferred: q.userFeedback.preferred,
            foundHelpful: q.userFeedback.foundHelpful,
            comment: q.userFeedback.comment ?? '',
          }
          : createDefaultUserFeedback();
        setUserFeedback(normalizedFeedback);
        setHistory(q.history);
        setLastQuery(q.lastMessage || '');
        setAiSuggestion(q.oldHint);
        if (q.searchResults.length > 0) {
          const saved = q.sourceFeedbacks.find((f) => f.url === q.searchResults[0]?.url);
          setSourceFeedback({
            isHelpful: saved ? saved.isHelpful : true,
            comment: saved?.comment || '',
          });
        } else {
          setSourceFeedback(createDefaultSourceFeedback());
        }
        setStep(q.newHint ? 'improved' : 'evaluated');
        return;
      }
      try {
        const result = await fetchQueryDetails(currentSessionId, queryId);
        if (!result) {
          alert('Ошибка загрузки данных запроса');
          return;
        }
        const { details, hasRewrite, hintPreview } = result;
        setQueryCache((prev) => ({ ...prev, [queryId]: details }));
        setHistoryItems((prev) =>
          prev.map((item) =>
            item.queryId === queryId
              ? {
                ...item,
                hasRewrite,
                hintPreview: hintPreview || item.hintPreview,
              }
              : item
          )
        );
        setCurrentQueryId(queryId);
        const normalizedFeedback: UserFeedback = details.userFeedback
          ? {
            preferred: details.userFeedback.preferred,
            foundHelpful: details.userFeedback.foundHelpful,
            comment: details.userFeedback.comment ?? '',
          }
          : createDefaultUserFeedback();
        setUserFeedback(normalizedFeedback);
        setHistory(details.history);
        setLastQuery(details.lastMessage || '');
        setAiSuggestion(details.oldHint);
        if (details.searchResults.length > 0) {
          const saved = details.sourceFeedbacks.find(
            (f) => f.url === details.searchResults[0]?.url
          );
          setSourceFeedback({
            isHelpful: saved ? saved.isHelpful : true,
            comment: saved?.comment || '',
          });
        } else {
          setSourceFeedback(createDefaultSourceFeedback());
        }
        setStep(details.newHint ? 'improved' : 'evaluated');
      } catch (e) {
        alert('Ошибка загрузки данных запроса');
        console.error(e);
      }
    },
    [currentSessionId, queryCache, fetchQueryDetails]
  );
  const resetCurrentQueryForm = () => {
    setCurrentQueryId(null);
    setHistory('');
    setLastQuery('');
    setAiSuggestion('');
    setStep('input');
    setUserFeedback(createDefaultUserFeedback());
    setSourceFeedback(createDefaultSourceFeedback());
  };
  const handleInitialSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lastQuery.trim()) return;
    const sessionId = currentSessionId || generateSessionId();
    if (!currentSessionId) {
      setCurrentSessionId(sessionId);
      localStorage.setItem('pharma_session_id', sessionId);
    }
    setIsLoading(true);
    try {
      const res = await fetch(buildApiUrl('/api/v1/suggestions/judge'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          history_dialog: history,
          last_message: lastQuery,
          hint: aiSuggestion || `На запрос «${lastQuery}»: ...`,
        }),
      });
      const data = await res.json();
      const queryId = data.query_id;
      const createdAt = new Date(data.created_at);
      const details: QueryDetails = {
        queryId,
        history,
        lastMessage: lastQuery,
        oldHint: data.hint || aiSuggestion || `...`,
        oldScores: mapScores(data.scores),
        oldComments: data.comments ?? null,
        newHint: null,
        newScores: null,
        newComments: null,
        searchQuery: '',
        searchResults: [],
        sourceFeedbacks: [],
        inventoryItems: [],
        createdAt,
        intent: null,
      };
      setQueryCache((prev) => ({ ...prev, [queryId]: details }));
      setHistoryItems((prev) => [
        {
          queryId,
          hintPreview: data.hint_preview || (data.hint || '').substring(0, 60),
          hasRewrite: false,
          lastMessage: lastQuery,
          createdAt: data.created_at,
        },
        ...prev.filter((i) => i.queryId !== queryId),
      ]);
      setCurrentQueryId(queryId);
      setStep('evaluated');
      await refreshStats(sessionId);
      await refreshGlobalMetrics();
    } catch (e) {
      alert('Не удалось оценить подсказку');
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };
  const handleImprove = async () => {
    if (!currentSessionId || !currentQueryId) return;
    const sessionId = currentSessionId;
    const queryId = currentQueryId;
    if (!queryCache[queryId]) return;
    setIsLoading(true);
    setIsRewriteInFlight(true);
    cancelProgressReset(progressResetRef);
    resetProgressStates();
    let finalReceived = false;

    const applyMetadata = (data: any) => {
      const nextSearchResults = transformSearchResults(data?.search_results);
      const nextInventory = normalizeInventoryItems(data?.inventory_items);
      let retained: SourceFeedback[] = [];
      setQueryCache((prev) => {
        const current = prev[queryId];
        if (!current) return prev;
        retained = current.sourceFeedbacks.filter((feedback) =>
          nextSearchResults.some((resItem) => resItem.url === feedback.url)
        );
        const updated: QueryDetails = {
          ...current,
          searchQuery: data?.search_query || '',
          searchResults: nextSearchResults,
          sourceFeedbacks: retained,
          intent: typeof data?.intent === 'string' ? data.intent : current.intent,
          inventoryItems: nextInventory.length ? nextInventory : current.inventoryItems || [],
        };
        return { ...prev, [queryId]: updated };
      });
      if (queryId === currentQueryId) {
        if (nextSearchResults.length > 0) {
          const saved = retained.find((f) => f.url === nextSearchResults[0]?.url);
          setSourceFeedback({
            isHelpful: saved ? saved.isHelpful : true,
            comment: saved?.comment || '',
          });
        } else {
          setSourceFeedback(createDefaultSourceFeedback());
        }
      }
    };

    const applyDelta = (data: any) => {
      if (typeof data?.text !== 'string' || !data.text) return;
      setQueryCache((prev) => {
        const current = prev[queryId];
        if (!current) return prev;
        return {
          ...prev,
          [queryId]: {
            ...current,
            newHint: `${current.newHint || ''}${data.text}`,
          },
        };
      });
    };

    const applyFinal = (data: any) => {
      const nextSearchResults = transformSearchResults(data?.search_results);
      const nextInventory = normalizeInventoryItems(data?.inventory_items);
      let retained: SourceFeedback[] = [];
      setQueryCache((prev) => {
        const current = prev[queryId];
        if (!current) return prev;
        retained = current.sourceFeedbacks.filter((feedback) =>
          nextSearchResults.some((resItem) => resItem.url === feedback.url)
        );
        const updated: QueryDetails = {
          ...current,
          newHint: typeof data?.hint === 'string' ? data.hint : current.newHint,
          newScores: data?.scores ? mapScores(data.scores) : current.newScores,
          newComments: data?.comments ?? current.newComments,
          searchQuery: data?.search_query || current.searchQuery,
          searchResults: nextSearchResults,
          sourceFeedbacks: retained,
          intent: typeof data?.intent === 'string' ? data.intent : current.intent,
          inventoryItems: nextInventory.length ? nextInventory : current.inventoryItems || [],
        };
        return { ...prev, [queryId]: updated };
      });
      if (queryId === currentQueryId) {
        if (nextSearchResults.length > 0) {
          const saved = retained.find((f) => f.url === nextSearchResults[0]?.url);
          setSourceFeedback({
            isHelpful: saved ? saved.isHelpful : true,
            comment: saved?.comment || '',
          });
        } else {
          setSourceFeedback(createDefaultSourceFeedback());
        }
        setStep('improved');
      }
      setHistoryItems((prev) =>
        prev.map((i) => (i.queryId === queryId ? { ...i, hasRewrite: true } : i))
      );
    };

    const handleStatus = (data: any) => {
      const phase = typeof data?.phase === 'string' ? data.phase : null;
      const state = typeof data?.state === 'string' ? data.state : null;
      if (!phase || !state || !isRewritePhase(phase)) return;
      setRewriteProgress((prev) => ({
        ...prev,
        [phase]: state === 'start' ? 'running' : 'done',
      }));
      if (phase === 'evaluating_hint' && state === 'end') {
        scheduleProgressReset(setRewriteProgress, progressResetRef, 1500);
      }
    };

    try {
      const res = await fetch(buildApiUrl('/api/v1/suggestions/rewrite/stream'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, query_id: queryId }),
      });
      if (!res.ok) {
        const reason = await res.text();
        throw new Error(reason || 'Rewrite stream failed');
      }
      if (!res.body) throw new Error('Streaming is not supported in this browser');

      setQueryCache((prev) => {
        const current = prev[queryId];
        if (!current) return prev;
        return {
          ...prev,
          [queryId]: {
            ...current,
            newHint: '',
            newScores: null,
            newComments: null,
          },
        };
      });

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      const processBuffer = () => {
        buffer = buffer.replace(/\r/g, '');
        let boundary = buffer.indexOf('\n\n');
        while (boundary !== -1) {
          const rawEvent = buffer.slice(0, boundary).trim();
          buffer = buffer.slice(boundary + 2);
          if (rawEvent) {
            const parsed = parseSseEvent(rawEvent);
            if (parsed) {
              if (parsed.event === 'metadata') {
                applyMetadata(parsed.data);
              } else if (parsed.event === 'delta') {
                applyDelta(parsed.data);
              } else if (parsed.event === 'status') {
                handleStatus(parsed.data);
              } else if (parsed.event === 'final') {
                finalReceived = true;
                applyFinal(parsed.data);
              } else if (parsed.event === 'error') {
                throw new Error(parsed.data?.message || 'Streaming error');
              }
            }
          }
          boundary = buffer.indexOf('\n\n');
        }
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          buffer += decoder.decode();
          processBuffer();
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        processBuffer();
      }

      if (!finalReceived) {
        throw new Error('Поток завершился без итогового ответа');
      }

      await refreshStats(sessionId);
      await refreshGlobalMetrics();
    } catch (e) {
      alert('Не удалось улучшить подсказку');
      console.error(e);
    } finally {
      setIsLoading(false);
      if (!finalReceived) {
        cancelProgressReset(progressResetRef);
        resetProgressStates();
      }
      setIsRewriteInFlight(false);
    }
  };
  const submitUserFeedback = async () => {
    if (!currentSessionId || !currentQueryId) return;
    try {
      const res = await fetch(
        buildApiUrl(
          `/api/v1/sessions/${currentSessionId}/queries/${currentQueryId}/feedback/hint`
        ),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            preferred: userFeedback.preferred,
            found_helpful: userFeedback.foundHelpful,
            comment: userFeedback.comment?.trim() || null,
          }),
        }
      );
      if (!res.ok) throw new Error('Failed to submit hint feedback');
      const saved = await res.json();
      const normalized: UserFeedback = {
        preferred: normalizePreferred(saved.preferred),
        foundHelpful: Boolean(saved.found_helpful),
        comment: normalizeComment(saved.comment),
      };
      setUserFeedback(normalized);
      setQueryCache((prev) => {
        const current = prev[currentQueryId];
        if (!current) return prev;
        return {
          ...prev,
          [currentQueryId]: {
            ...current,
            userFeedback: normalized,
          },
        };
      });
      await refreshGlobalMetrics();
      alert('✅ Оценка отправлена!');
    } catch (error) {
      console.error(error);
      alert('Не удалось сохранить оценку. Попробуйте еще раз.');
    }
  };
  const submitSourceFeedback = async () => {
    if (!currentQuery?.searchResults.length) return;
    const url = currentQuery.searchResults[0]?.url;
    if (!currentSessionId || !currentQueryId || !url) return;
    try {
      const res = await fetch(
        buildApiUrl(
          `/api/v1/sessions/${currentSessionId}/queries/${currentQueryId}/feedback/source`
        ),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            url,
            is_helpful: sourceFeedback.isHelpful,
            comment: sourceFeedback.comment?.trim() || null,
          }),
        }
      );
      if (!res.ok) throw new Error('Failed to submit source feedback');
      const saved = await res.json();
      const normalized: SourceFeedback = {
        url: saved.url,
        isHelpful: Boolean(saved.is_helpful),
        comment: normalizeComment(saved.comment),
      };
      setSourceFeedback({
        isHelpful: normalized.isHelpful,
        comment: normalized.comment || '',
      });
      setQueryCache((prev) => {
        const current = prev[currentQueryId];
        if (!current) return prev;
        const filtered = current.sourceFeedbacks.filter((f) => f.url !== normalized.url);
        return {
          ...prev,
          [currentQueryId]: {
            ...current,
            sourceFeedbacks: [...filtered, normalized],
          },
        };
      });
      await refreshGlobalMetrics();
      alert('✅ Отзыв о источнике отправлен!');
    } catch (error) {
      console.error(error);
      alert('Не удалось сохранить отзыв об источнике. Повторите попытку позже.');
    }
  };

  // --- Effects ---
  useEffect(() => {
    const saved = localStorage.getItem('pharma_session_id');
    if (saved) {
      setCurrentSessionId(saved);
    } else {
      const newId = generateSessionId();
      setCurrentSessionId(newId);
      localStorage.setItem('pharma_session_id', newId);
    }
  }, []);
  useEffect(() => {
    refreshGlobalMetrics();
  }, [refreshGlobalMetrics]);
  useEffect(() => {
    if (!currentSessionId) return;
    const load = async () => {
      try {
        const res = await fetch(buildApiUrl(`/api/v1/sessions/${currentSessionId}/queries`));
        if (res.ok) {
          const items: QueryHistoryItem[] = ((await res.json()) || []).map((q: any) => ({
            queryId: q.query_id,
            hintPreview: q.hint_preview || q.hint?.substring(0, 60) || '—',
            hasRewrite: q.has_rewrite,
            lastMessage: q.last_message || '',
            createdAt: q.created_at,
          }));
          setHistoryItems(items);
          await refreshStats(currentSessionId);
        }
      } catch (e) {
        console.error('Failed to load history', e);
      }
    };
    load();
  }, [currentSessionId, refreshStats]);
  useEffect(() => {
    return () => {
      cancelProgressReset(progressResetRef);
      clearProgressPhaseTimers();
    };
  }, [clearProgressPhaseTimers]);
  useEffect(() => {
    if (!currentSessionId || historyItems.length === 0) return;
    let cancelled = false;
    const prefetch = async () => {
      const pending = historyItems.filter((item) => !queryCache[item.queryId]);
      if (pending.length === 0) return;
      const cacheUpdates: Record<string, QueryDetails> = {};
      const historyUpdates: Record<
        string,
        {
          hasRewrite: boolean;
          hintPreview?: string;
        }
      > = {};
      for (const item of pending) {
        const result = await fetchQueryDetails(currentSessionId, item.queryId);
        if (cancelled) return;
        if (result) {
          cacheUpdates[item.queryId] = result.details;
          historyUpdates[item.queryId] = {
            hasRewrite: result.hasRewrite,
            hintPreview: result.hintPreview,
          };
        }
      }
      if (cancelled) return;
      if (Object.keys(cacheUpdates).length) {
        setQueryCache((prev) => {
          const next = { ...prev };
          Object.entries(cacheUpdates).forEach(([id, details]) => {
            if (!next[id]) {
              next[id] = details;
            }
          });
          return next;
        });
      }
      if (cancelled) return;
      if (Object.keys(historyUpdates).length) {
        setHistoryItems((prev) =>
          prev.map((item) => {
            const update = historyUpdates[item.queryId];
            if (!update) return item;
            return {
              ...item,
              hasRewrite: update.hasRewrite,
              hintPreview: update.hintPreview || item.hintPreview,
            };
          })
        );
      }
    };
    prefetch();
    return () => {
      cancelled = true;
    };
  }, [currentSessionId, historyItems, queryCache, fetchQueryDetails]);

  useEffect(() => {
    REWRITE_PHASES.forEach(({ id }) => {
      const nextStatus = rewriteProgress[id];
      if (progressPhaseTimersRef.current[id]) {
        window.clearTimeout(progressPhaseTimersRef.current[id]!);
        progressPhaseTimersRef.current[id] = null;
      }
      if (nextStatus === 'done') {
        const delay = PHASE_DONE_DELAY_MS[id] ?? 0;
        if (delay > 0) {
          progressPhaseTimersRef.current[id] = window.setTimeout(() => {
            updateVisualPhase(id, 'done');
            progressPhaseTimersRef.current[id] = null;
          }, delay);
          return;
        }
      }
      updateVisualPhase(id, nextStatus);
    });
  }, [rewriteProgress, updateVisualPhase]);

  // --- UI Helpers ---
  const renderScoreBadge = (label: string, value: number) => {
    let bg = '#d1fae5',
      color = '#166534';
    if (value < 0.6) {
      bg = '#fecaca';
      color = '#991b1b';
    } else if (value < 0.8) {
      bg = '#fed7aa';
      color = '#9a3412';
    }
    return (
      <span
        style={{
          background: bg,
          padding: '6px 12px',
          borderRadius: '20px',
          fontSize: '13px',
          color,
          fontWeight: '500',
          display: 'inline-block',
        }}
      >
        {label}: {value.toFixed(2)}
      </span>
    );
  };
  const exportToCSV = () => {
    const headers = [
      'ID',
      'Дата',
      'Запрос',
      'Старая подсказка',
      'Новая подсказка',
      'Релевантность (старая)',
      'Корректность (старая)',
      'Полнота (старая)',
      'Релевантность (новая)',
      'Корректность (новая)',
      'Полнота (новая)',
      'Предпочтение',
      'Полезна',
    ].join(',');
    const rows = Object.values(queryCache).map((s) => {
      const sanitize = (str: string) => `"${(str || '').replace(/"/g, '""')}"`;
      return [
        sanitize(s.queryId),
        sanitize(s.createdAt.toLocaleString()),
        sanitize(s.lastMessage || ''),
        sanitize(s.oldHint),
        sanitize(s.newHint || ''),
        s.oldScores.relevance,
        s.oldScores.correctness,
        s.oldScores.completeness,
        s.newScores?.relevance || '',
        s.newScores?.correctness || '',
        s.newScores?.completeness || '',
        s.userFeedback?.preferred || '',
        s.userFeedback?.foundHelpful !== undefined ? (s.userFeedback.foundHelpful ? '1' : '0') : '',
      ].join(',');
    });
    const blob = new Blob([headers + '\n' + rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'pharma_sessions.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  // --- Render ---
  return (
    <div
      style={{
        display: 'flex',
        minHeight: '100vh',
        backgroundColor: bg,
        color: text,
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        overflow: 'hidden', // 1. Убираем глобальный overflow, оставляем только на нужных элементах
        width: '100vw',
      }}
    >
      {/* Header */}
      <div
        style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          height: '64px',
          backgroundColor: cardBg,
          boxShadow: darkMode ? '0 1px 3px rgba(0,0,0,0.3)' : '0 1px 3px rgba(0,0,0,0.1)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 32px',
          zIndex: 1000,
          borderBottom: `1px solid ${border}`,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '50%',
              backgroundColor: '#5b21b6',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <span style={{ color: 'white', fontSize: '20px', fontWeight: 'bold' }}>⚡</span>
          </div>
          <div style={{ fontSize: '18px', fontWeight: '600' }}>AI Challenge Pharma</div>
        </div>
        <div style={{ display: 'flex', gap: '32px' }}>
          {NAV_ITEMS.map((item) => {
            const isActive = currentPage === item.page;
            return (
              <a
                key={item.page}
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  setCurrentPage(item.page);
                }}
                style={{
                  color: isActive ? (darkMode ? '#c4b5fd' : '#5b21b6') : textSecondary,
                  textDecoration: 'none',
                  fontSize: '15px',
                  fontWeight: '500',
                }}
              >
                {item.label}
              </a>
            );
          })}
        </div>
        <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
          <button
            onClick={() => setDarkMode(!darkMode)}
            style={{
              width: '56px',
              height: '28px',
              borderRadius: '14px',
              backgroundColor: darkMode ? '#5b21b6' : '#e2e8f0',
              border: 'none',
              cursor: 'pointer',
              position: 'relative',
            }}
          >
            <div
              style={{
                width: '24px',
                height: '24px',
                borderRadius: '50%',
                backgroundColor: '#fff',
                position: 'absolute',
                top: '2px',
                left: darkMode ? '30px' : '2px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '12px',
              }}
            >
              {darkMode ? '🌙' : '☀️'}
            </div>
          </button>
          <div
            style={{
              width: '32px',
              height: '32px',
              borderRadius: '50%',
              backgroundColor: darkMode ? '#334155' : '#e2e8f0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <span>👤</span>
          </div>
        </div>
      </div>

      {/* Sidebar (Main only) */}
      {currentPage === 'main' && (
        <div
          style={{
            width: '380px',
            position: 'fixed',
            left: 0,
            top: '64px',
            bottom: 0,
            backgroundColor: cardBg,
            borderRight: `1px solid ${border}`,
            padding: '24px',
            overflowY: 'auto',
            boxSizing: 'border-box', // 2. Убедимся, что padding включается в ширину
            overflowX: 'hidden',     // 3. Добавим overflowX: hidden, чтобы предотвратить горизонтальный скролл
          }}
        >
          {/* 4. Обернём заголовок в контейнер с фиксированной шириной и выравниванием */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '24px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '18px', fontWeight: '600' }}>
              <span style={{ fontSize: '24px', color: '#5b21b6' }}>🕒</span>
              История
            </div>
          </div>

          <button onClick={resetCurrentQueryForm} style={{ width: '100%', padding: '16px 20px', textAlign: 'left', backgroundColor: '#5b21b6', color: '#fff', border: 'none', borderRadius: '16px', fontSize: '16px', fontWeight: '600', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '12px', cursor: 'pointer' }}>
            <span>+</span> Новый запрос
          </button>
          <button onClick={handleRandomQuery} style={{ width: '100%', padding: '16px 20px', textAlign: 'left', backgroundColor: darkMode ? '#064e3b' : '#d1fae5', color: darkMode ? '#6ee7b7' : '#166534', border: 'none', borderRadius: '16px', fontSize: '16px', fontWeight: '600', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '12px', cursor: 'pointer' }}>
            <span>↑↓</span> Случайный запрос
          </button>
          <button onClick={exportToCSV} style={{ width: '100%', padding: '16px 20px', textAlign: 'left', backgroundColor: darkMode ? '#4c1d95' : '#e9d5ff', color: darkMode ? '#c4b5fd' : '#6b21a8', border: 'none', borderRadius: '16px', fontSize: '16px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '12px', cursor: 'pointer' }}>
            <span>⬇️</span> Экспорт в CSV
          </button>
          {/* 5. Исправленный стиль для кнопки RAG-улучшения */}
          <div
          style={{
            width: '100%',
            boxSizing: 'border-box',
            padding: '16px 20px',
            backgroundColor: darkMode ? '#1e3a8a' : '#dbeafe',
            borderRadius: '16px',
            fontSize: '16px',
            fontWeight: '600',
            color: darkMode ? '#93c5fd' : '#1e40af',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
          }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span>📈</span> RAG-улучшение
            </div>
            <div
              style={{
                backgroundColor: '#2563eb',
                color: '#fff',
                padding: '4px 10px',
                borderRadius: '10px',
                fontSize: '14px',
                fontWeight: '600',
                flexShrink: 0,
                textAlign: 'center',
              }}
            >
              {sessionStats.improved} из {sessionStats.total}
            </div>
          </div>
          <div style={{ width: '100%', boxSizing: 'border-box', padding: '14px 18px', borderRadius: '16px', border: `1px solid ${border}`, backgroundColor: inputBg, marginBottom: '24px', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span style={{ fontSize: '20px', color: textSecondary }}>🔍</span>
            <input
              type="text"
              value={searchHistory}
              onChange={(e) => setSearchHistory(e.target.value)}
              placeholder="Поиск по истории..."
              style={{ flex: 1, border: 'none', outline: 'none', fontSize: '15px', color: text, background: 'transparent' }}
            />
          </div>
          <div>
            {filteredHistory.length === 0 ? (
              <p style={{ fontSize: '14px', color: textSecondary, textAlign: 'center', padding: '20px 0' }}>Нет сессий</p>
            ) : (
              filteredHistory.map((item) => {
                const cachedEntry = queryCache[item.queryId];
                const isCurrent = currentQueryId === item.queryId;
                const hasImproved = Boolean(cachedEntry?.newHint || item.hasRewrite);
                const isSystemIntent =
                  cachedEntry?.intent?.toLowerCase().includes('system') ?? false;
                const highlightBorder = isSystemIntent ? '#3b82f6' : '#10b981';

                const backgroundColor = isCurrent
                  ? darkMode
                    ? '#1e3a8a'
                    : '#eff6ff'
                  : 'transparent';
                const borderColor = isCurrent
                  ? '#93c5fd'
                  : hasImproved
                    ? highlightBorder
                    : '#e5e7eb';
                const textColor = isCurrent
                  ? darkMode
                    ? '#93c5fd'
                    : '#1e40af'
                  : hasImproved && isSystemIntent
                    ? (darkMode ? '#bfdbfe' : '#1e3a8a')
                    : text;

                return (
                  <div
                    key={item.queryId}
                    onClick={() => loadQueryDetails(item.queryId)}
                    style={{
                      padding: '16px',
                      cursor: 'pointer',
                      fontSize: '15px',
                      color: textColor,
                      fontWeight: isCurrent ? '600' : 'normal',
                      marginBottom: '10px',
                      borderRadius: '12px',
                      backgroundColor,
                      border: `2px solid ${borderColor}`,
                    }}
                  >
                    <div style={{ marginBottom: '6px', fontWeight: '500' }}>
                      {item.lastMessage.length > 50 ? `${item.lastMessage.substring(0, 50)}...` : item.lastMessage}
                    </div>
                    <div style={{ fontSize: '13px', color: textSecondary }}>
                      {new Date(item.createdAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                    {isSystemIntent && (
                      <div style={{ marginTop: '6px', fontSize: '11px', fontWeight: 600, color: darkMode ? '#bfdbfe' : '#1d4ed8' }}>
                        Системная заявка
                      </div>
                    )}
                    {(queryCache[item.queryId]?.userFeedback || hasImproved) && (
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '6px' }}>
                        {queryCache[item.queryId]?.userFeedback && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '11px', color: '#10b981' }}>
                            <span role="img" aria-label="rated">⭐</span> Оценено
                          </span>
                        )}
                        {hasImproved && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '11px', color: isSystemIntent ? '#2563eb' : '#059669' }}>
                            <span role="img" aria-label="improved">✨</span> Улучшено
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* Main Content */}
      <div
        style={{
          flex: 1,
          marginLeft: currentPage === 'main' ? '380px' : '0',
          marginTop: '64px',
          padding: '40px',
          backgroundColor: bg,
          height: 'calc(100vh - 64px)',
          width: currentPage === 'main' ? 'calc(100% - 380px)' : '100%', // 7. Убедимся, что ширина рассчитывается правильно
          boxSizing: 'border-box',
          overflowY: 'auto',
        }}
      >
        {/* MAIN PAGE */}
        {currentPage === 'main' && (
          <>
            {step === 'input' && (
              <form onSubmit={handleInitialSubmit}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '16px', marginBottom: '32px' }}>
                  <div style={{ width: '48px', height: '48px', borderRadius: '50%', backgroundColor: '#5b21b6', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                    <span style={{ color: 'white', fontSize: '24px', fontWeight: 'bold' }}>⚡</span>
                  </div>
                  <h1 style={{ fontSize: '28px', fontWeight: '700', margin: 0 }}>AI-Ассистент Фармацевта</h1>
                </div>
                <div style={{ marginBottom: '24px' }}>
                  <label style={{ display: 'block', fontSize: '15px', fontWeight: '600', marginBottom: '10px' }}>История диалога</label>
                  <textarea
                    value={history}
                    onChange={(e) => setHistory(e.target.value)}
                    placeholder="Пациент: У меня болит живот.
Фармацевт: Принимали что-то?"
                    style={{
                      width: '100%',
                      padding: '16px',
                      border: `1px solid ${border}`,
                      borderRadius: '12px',
                      minHeight: '120px',
                      backgroundColor: inputBg,
                      color: text,
                      fontSize: '15px',
                      fontFamily: 'inherit',
                      resize: 'vertical',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
                <div style={{ marginBottom: '24px' }}>
                  <label style={{ display: 'block', fontSize: '15px', fontWeight: '600', marginBottom: '10px' }}>Последний запрос пациента</label>
                  <input
                    type="text"
                    value={lastQuery}
                    onChange={(e) => setLastQuery(e.target.value)}
                    placeholder="Можно ли пить Но-шпу при беременности?"
                    style={{
                      width: '100%',
                      padding: '16px',
                      border: `1px solid ${border}`,
                      borderRadius: '12px',
                      backgroundColor: inputBg,
                      color: text,
                      fontSize: '15px',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
                <div style={{ marginBottom: '24px' }}>
                  <label style={{ display: 'block', fontSize: '15px', fontWeight: '600', marginBottom: '10px' }}>Подсказка AI ассистента</label>
                  <textarea
                    value={aiSuggestion}
                    onChange={(e) => setAiSuggestion(e.target.value)}
                    placeholder="AI предложит рекомендации после оценки..."
                    style={{
                      width: '100%',
                      padding: '16px',
                      border: `1px solid ${border}`,
                      borderRadius: '12px',
                      minHeight: '80px',
                      backgroundColor: inputBg,
                      color: text,
                      fontSize: '15px',
                      fontFamily: 'inherit',
                      resize: 'vertical',
                      boxSizing: 'border-box',
                    }}
                  />
                </div>
                <button
                  type="submit"
                  disabled={isLoading}
                  style={{
                    width: '100%',
                    padding: '16px',
                    backgroundColor: '#5b21b6',
                    color: '#fff',
                    border: 'none',
                    borderRadius: '12px',
                    fontSize: '16px',
                    fontWeight: '600',
                    cursor: 'pointer',
                    opacity: isLoading ? 0.7 : 1,
                  }}
                >
                  {isLoading ? 'Анализ...' : 'Оценить подсказку'}
                </button>
              </form>
            )}
            {(step === 'evaluated' || step === 'improved') && currentQuery && (
              <>
                {currentQuery.history && (
                  <div
                    style={{
                      marginBottom: '24px',
                      padding: '24px',
                      backgroundColor: cardBg,
                      borderRadius: '16px',
                      border: `1px solid ${border}`,
                      boxShadow: darkMode ? '0 1px 3px rgba(0,0,0,0.3)' : '0 1px 3px rgba(0,0,0,0.1)',
                    }}
                  >
                    <h3
                      style={{
                        fontSize: '18px',
                        fontWeight: '600',
                        marginBottom: '16px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                      }}
                    >
                      <span>💬</span> История диалога
                    </h3>
                    <div
                      style={{
                        padding: '16px',
                        backgroundColor: darkMode ? '#0f172a' : '#f8fafc',
                        borderRadius: '12px',
                        fontSize: '15px',
                        lineHeight: '1.6',
                        whiteSpace: 'pre-wrap',
                      }}
                    >
                      {currentQuery.history}
                    </div>
                  </div>
                )}
                {currentQuery.lastMessage && (
                  <div
                    style={{
                      marginBottom: '24px',
                      padding: '24px',
                      backgroundColor: cardBg,
                      borderRadius: '16px',
                      border: `1px solid ${border}`,
                      boxShadow: darkMode ? '0 1px 3px rgba(0,0,0,0.3)' : '0 1px 3px rgba(0,0,0,0.1)',
                    }}
                  >
                    <h3
                      style={{
                        fontSize: '18px',
                        fontWeight: '600',
                        marginBottom: '16px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                      }}
                    >
                      Последнее сообщение клиента
                    </h3>
                    <div
                      style={{
                        padding: '16px',
                        backgroundColor: darkMode ? '#0f172a' : '#f8fafc',
                        borderRadius: '12px',
                        fontSize: '15px',
                        lineHeight: '1.6',
                        whiteSpace: 'pre-wrap',
                      }}
                    >
                      {currentQuery.lastMessage}
                    </div>
                  </div>
                )}

                {/* Old Hint */}
                <div style={{ marginBottom: '24px', padding: '24px', backgroundColor: cardBg, borderRadius: '16px', border: `1px solid ${border}`, boxShadow: darkMode ? '0 1px 3px rgba(0,0,0,0.3)' : '0 1px 3px rgba(0,0,0,0.1)' }}>
                  <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                    Исходная подсказка
                  </h3>
                  <div style={{ padding: '16px', backgroundColor: darkMode ? '#0f172a' : '#f8fafc', borderRadius: '12px', fontSize: '15px', lineHeight: '1.6', marginBottom: '16px' }}>
                    {currentQuery.oldHint}
                  </div>
                  <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                    {renderScoreBadge('Релевантность', currentQuery.oldScores.relevance)}
                    {renderScoreBadge('Корректность', currentQuery.oldScores.correctness)}
                    {renderScoreBadge('Полнота', currentQuery.oldScores.completeness)}
                  </div>
                  <CommentsBlock comments={currentQuery.oldComments} tone="old" darkMode={darkMode} />
                </div>
                {shouldShowProgressPanel && (
                  <div
                    style={{
                      marginBottom: '24px',
                      padding: '24px',
                      backgroundColor: cardBg,
                      borderRadius: '16px',
                      border: `1px solid ${border}`,
                      boxShadow: darkMode ? '0 1px 3px rgba(0,0,0,0.3)' : '0 1px 3px rgba(0,0,0,0.1)',
                    }}
                  >
                    <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span>🛠️</span> Ход улучшения
                    </h3>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {REWRITE_PHASES.map(({ id, label, icon }) => {
                        const status = visualRewriteProgress[id];
                        const isDone = status === 'done';
                        const isRunning = status === 'running';
                        const circleColor = isDone ? '#10b981' : isRunning ? '#f59e0b' : border;
                        const textColor = isDone
                          ? '#10b981'
                          : isRunning
                            ? darkMode
                              ? '#fbbf24'
                              : '#b45309'
                            : textSecondary;
                        return (
                          <div
                            key={id}
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              gap: '12px',
                              padding: '10px 14px',
                              borderRadius: '12px',
                              backgroundColor: darkMode ? '#111827' : '#fff',
                              border: `1px solid ${isDone ? '#10b981' : border}`,
                            }}
                          >
                            <div
                              style={{
                                width: '28px',
                                height: '28px',
                                borderRadius: '14px',
                                backgroundColor: circleColor,
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                color: '#0f172a',
                                fontSize: '16px',
                              }}
                            >
                              {isDone ? '✔' : icon}
                            </div>
                            <div style={{ flex: 1 }}>
                              <div style={{ fontSize: '15px', fontWeight: 600, color: darkMode ? '#e2e8f0' : '#0f172a' }}>
                                {label}
                              </div>
                              <div style={{ fontSize: '13px', color: textColor }}>
                                {isDone ? 'Готово' : isRunning ? 'В процессе...' : 'Ожидает старта'}
                              </div>
                            </div>
                            {isRunning && (
                              <div
                                style={{
                                  width: '70px',
                                  height: '4px',
                                  borderRadius: '2px',
                                  background: darkMode ? '#1f2937' : '#e0f2fe',
                                  overflow: 'hidden',
                                }}
                              >
                                <div
                                  style={{
                                    width: '60%',
                                    height: '100%',
                                    backgroundColor: '#fbbf24',
                                  }}
                                />
                              </div>
                            )}
                            {isDone && (
                              <span role="img" aria-label="done" style={{ fontSize: '18px' }}>
                                🎉
                              </span>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* New Hint */}
                {currentQuery.newHint && (
                  <div
                    style={{
                      marginBottom: '24px',
                      padding: '24px',
                      backgroundColor: systemIntentActive ? (darkMode ? '#0f172a' : '#f0f5ff') : cardBg,
                      borderRadius: '16px',
                      border: `2px solid ${systemIntentActive ? '#3b82f6' : '#10b981'}`,
                      boxShadow: systemIntentActive
                        ? '0 1px 3px rgba(59,130,246,0.25)'
                        : '0 1px 3px rgba(16,185,129,0.15)',
                    }}
                  >
                    <h3
                      style={{
                        fontSize: '18px',
                        fontWeight: '600',
                        color: systemIntentActive ? '#1d4ed8' : '#059669',
                        marginBottom: '16px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                      }}
                    >
                      <span>{systemIntentActive ? '🛡️' : '✨'}</span>
                      {systemIntentActive ? 'Системное сообщение' : 'Улучшенная подсказка (с RAG)'}
                    </h3>
                    {systemIntentActive && (
                      <div
                        style={{
                          padding: '12px',
                          borderRadius: '10px',
                          backgroundColor: darkMode ? '#1e3a8a' : '#dbeafe',
                          color: darkMode ? '#e0f2fe' : '#1e3a8a',
                          fontSize: '14px',
                          fontWeight: 600,
                          marginBottom: '16px',
                        }}
                      >
                        Вопрос относится к внутренним системам. Ответ сформирован на основе внутренних данных —
                        не придумывайте значения вручную. Список использованных данных смотрите ниже.
                      </div>
                    )}
                    <div
                      style={{
                        padding: '16px',
                        backgroundColor: systemIntentActive ? (darkMode ? '#1e3a8a' : '#bfdbfe') : darkMode ? '#064e3b' : '#d1fae5',
                        borderRadius: '12px',
                        fontSize: '15px',
                        lineHeight: '1.6',
                        marginBottom: systemIntentActive ? '12px' : '16px',
                        color: systemIntentActive ? (darkMode ? '#e0f2fe' : '#1e3a8a') : undefined,
                      }}
                    >
                      {currentQuery.newHint}
                    </div>
                    {currentQuery.newScores && (
                      <div
                        style={{
                          display: 'flex',
                          gap: '10px',
                          flexWrap: 'wrap',
                          marginBottom: systemIntentActive ? '12px' : '0',
                        }}
                      >
                        {renderScoreBadge('Релевантность', currentQuery.newScores.relevance)}
                        {renderScoreBadge('Корректность', currentQuery.newScores.correctness)}
                        {renderScoreBadge('Полнота', currentQuery.newScores.completeness)}
                      </div>
                    )}
                    <CommentsBlock comments={currentQuery.newComments} tone="new" darkMode={darkMode} />
                    <DataSourcesBlock
                      inventoryItems={currentQuery.inventoryItems}
                      darkMode={darkMode}
                    />
                  </div>
                )}

                {/* Search Query & Results */}
                {currentQuery.searchQuery && (
                  <div style={{ marginBottom: '24px', padding: '24px', backgroundColor: cardBg, borderRadius: '16px', border: `1px solid ${border}` }}>
                    <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span>•</span> Поисковой запрос:
                    </h3>
                    <div style={{ padding: '16px', backgroundColor: darkMode ? '#0f172a' : '#f8fafc', borderRadius: '12px', fontSize: '15px', lineHeight: '1.6' }}>
                      {currentQuery.searchQuery}
                    </div>
                  </div>
                )}
                {currentQuery.searchResults.length > 0 && (
                  <div style={{ marginBottom: '24px', padding: '24px', backgroundColor: cardBg, borderRadius: '16px', border: `1px solid ${border}` }}>
                    <h3 style={{ fontSize: '18px', fontWeight: '600', color: '#2563eb', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span>📖</span> Источники:
                    </h3>
                    <ul style={{ paddingLeft: '0', margin: '0', listStyleType: 'none' }}>
                      {currentQuery.searchResults.map((res, i) => (
                        <li key={i} style={{ marginBottom: '12px', paddingLeft: '24px', position: 'relative' }}>
                          <span style={{ position: 'absolute', left: '0', color: '#2563eb', fontSize: '18px' }}>•</span>
                          <a href={res.url} target="_blank" rel="noopener noreferrer" style={{ color: '#2563eb', textDecoration: 'none', fontSize: '15px', fontWeight: '500', wordBreak: 'break-all' }}>
                            {res.url}
                          </a>
                          <div style={{ fontSize: '14px', color: textSecondary, marginTop: '4px', lineHeight: '1.5' }}>{res.snippet}</div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* User Feedback */}
                {step === 'improved' && (
                  <div style={{ marginBottom: '24px', padding: '24px', backgroundColor: cardBg, borderRadius: '16px', border: `1px solid ${border}` }}>
                    <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span>⭐</span> Ваша оценка улучшения
                    </h3>
                    <div style={{ marginBottom: '16px' }}>
                      <label style={{ display: 'block', fontWeight: '600', marginBottom: '8px' }}>Какая подсказка лучше?</label>
                      <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                        {(['new', 'old', 'equal'] as const).map((opt) => {
                          const selected = userFeedback.preferred === opt;
                          return (
                            <button
                              key={opt}
                              onClick={() => handleUserPreferenceChange(opt)}
                              style={{
                                padding: '12px 20px',
                                borderRadius: '24px',
                                backgroundColor: selected ? '#5b21b6' : inputBg,
                                color: selected ? '#fff' : text,
                                border: `2px solid ${selected ? (darkMode ? '#7c3aed' : '#7c3aed') : border}`,
                                fontSize: '16px',
                                fontWeight: '600',
                                cursor: 'pointer',
                                minWidth: '120px',
                                textAlign: 'center',
                              }}
                            >
                              {opt === 'new' ? 'Новая (с RAG)' : opt === 'old' ? 'Старая' : 'Одинаково'}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                    <div style={{ marginBottom: '16px' }}>
                      <label style={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }}>
                        <input
                          type="checkbox"
                          checked={userFeedback.foundHelpful}
                          onChange={(e) => setUserFeedback((p) => ({ ...p, foundHelpful: e.target.checked }))}
                          style={{ marginRight: '10px' }}
                        />
                        Новая подсказка была полезной
                      </label>
                    </div>
                    <div style={{ marginBottom: '16px' }}>
                      <label style={{ display: 'block', fontWeight: '600', marginBottom: '8px' }}>Комментарий (опционально)</label>
                      <textarea
                        value={userFeedback.comment ?? ''}
                        onChange={(e) => setUserFeedback((p) => ({ ...p, comment: e.target.value }))}
                        placeholder="Что можно улучшить?"
                        style={{
                          width: '100%',
                          padding: '12px',
                          borderRadius: '12px',
                          border: `1px solid ${border}`,
                          backgroundColor: inputBg,
                          color: text,
                          fontSize: '15px',
                          minHeight: '80px',
                          fontFamily: 'inherit',
                        }}
                      />
                    </div>
                    <button onClick={submitUserFeedback} style={{ width: '100%', padding: '12px', backgroundColor: '#5b21b6', color: '#fff', border: 'none', borderRadius: '12px', fontSize: '16px', fontWeight: '600', cursor: 'pointer' }}>
                      Отправить оценку
                    </button>
                  </div>
                )}

                {/* Source Feedback */}
                {step === 'improved' && currentQuery.searchResults.length > 0 && (
                  <div style={{ marginBottom: '24px', padding: '24px', backgroundColor: cardBg, borderRadius: '16px', border: `1px solid ${border}` }}>
                    <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span>📚</span> Оцените источник
                    </h3>
                    <div style={{ marginBottom: '16px' }}>
                      <label style={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }}>
                        <input
                          type="checkbox"
                          checked={sourceFeedback.isHelpful}
                          onChange={(e) => setSourceFeedback((p) => ({ ...p, isHelpful: e.target.checked }))}
                          style={{ marginRight: '10px' }}
                        />
                        Источник был полезен и актуален
                      </label>
                    </div>
                    <div style={{ marginBottom: '16px' }}>
                      <label style={{ display: 'block', fontWeight: '600', marginBottom: '8px' }}>Комментарий (опционально)</label>
                      <textarea
                        value={sourceFeedback.comment}
                        onChange={(e) => setSourceFeedback((p) => ({ ...p, comment: e.target.value }))}
                        placeholder="Например: Страница устарела..."
                        style={{
                          width: '100%',
                          padding: '12px',
                          borderRadius: '12px',
                          border: `1px solid ${border}`,
                          backgroundColor: inputBg,
                          color: text,
                          fontSize: '15px',
                          minHeight: '60px',
                          fontFamily: 'inherit',
                        }}
                      />
                    </div>
                    <button onClick={submitSourceFeedback} style={{ width: '100%', padding: '12px', backgroundColor: '#5b21b6', color: '#fff', border: 'none', borderRadius: '12px', fontSize: '16px', fontWeight: '600', cursor: 'pointer' }}>
                      Отправить отзыв об источнике
                    </button>
                  </div>
                )}

                {step === 'evaluated' && (
                  <button
                    onClick={handleImprove}
                    disabled={isLoading}
                    style={{
                      width: '100%',
                      padding: '18px',
                      backgroundColor: '#059669',
                      color: '#fff',
                      border: 'none',
                      borderRadius: '16px',
                      fontSize: '16px',
                      fontWeight: '600',
                      marginBottom: '24px',
                      cursor: 'pointer',
                      opacity: isLoading ? 0.7 : 1,
                    }}
                  >
                    {isLoading ? 'Улучшение...' : '🔄 Улучшить с медицинским контекстом (RAG)'}
                  </button>
                )}
              </>
            )}
          </>
        )}

        {/* METRICS PAGE */}
        {currentPage === 'metrics' && (
          <div style={{ padding: '24px', backgroundColor: cardBg, borderRadius: '20px', border: `1px solid ${border}`, boxShadow: darkMode ? '0 4px 12px rgba(0,0,0,0.4)' : '0 4px 12px rgba(0,0,0,0.08)' }}>
            <h2 style={{ fontSize: '28px', fontWeight: '700', marginBottom: '32px', display: 'flex', alignItems: 'center', gap: '12px' }}>
              <span>📊</span> Агрегированные метрики всех сессий
            </h2>
            {!globalMetrics ? (
              <p style={{ fontSize: '16px', color: textSecondary }}>Нет данных для отображения</p>
            ) : (
              <>
                {/* Stats Cards */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '20px', marginBottom: '32px' }}>
                  <div style={{ padding: '20px', backgroundColor: darkMode ? '#1e3a8a' : '#dbeafe', borderRadius: '16px', textAlign: 'center' }}>
                    <div style={{ fontSize: '24px', fontWeight: '700', color: darkMode ? '#93c5fd' : '#1e40af' }}>{globalMetrics.totalSessions}</div>
                    <div style={{ fontSize: '14px', color: textSecondary }}>Всего сессий</div>
                  </div>
                  <div style={{ padding: '20px', backgroundColor: darkMode ? '#065f46' : '#d1fae5', borderRadius: '16px', textAlign: 'center' }}>
                    <div style={{ fontSize: '24px', fontWeight: '700', color: darkMode ? '#6ee7b7' : '#059669' }}>{globalMetrics.improvedSessions}</div>
                    <div style={{ fontSize: '14px', color: textSecondary }}>С RAG-улучшением</div>
                  </div>
                  <div style={{ padding: '20px', backgroundColor: darkMode ? '#7e22ce' : '#e9d5ff', borderRadius: '16px', textAlign: 'center' }}>
                    <div style={{ fontSize: '24px', fontWeight: '700', color: darkMode ? '#c4b5fd' : '#6b21a8' }}>{globalMetrics.improvementRate.toFixed(1)}%</div>
                    <div style={{ fontSize: '14px', color: textSecondary }}>Доля улучшенных</div>
                  </div>
                </div>

                {/* Score Table */}
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '15px' }}>
                    <thead>
                      <tr>
                        <th style={{ padding: '12px', textAlign: 'left', color: textSecondary }}>Метрика</th>
                        <th style={{ padding: '12px', textAlign: 'center', color: textSecondary }}>Старая (среднее)</th>
                        <th style={{ padding: '12px', textAlign: 'center', color: textSecondary }}>Новая (среднее)</th>
                        <th style={{ padding: '12px', textAlign: 'center', color: textSecondary }}>Δ (изменение)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[
                        { label: 'Релевантность', old: globalMetrics.avgOldRelevance, new: globalMetrics.avgNewRelevance, delta: globalMetrics.deltaRelevance },
                        { label: 'Корректность', old: globalMetrics.avgOldCorrectness, new: globalMetrics.avgNewCorrectness, delta: globalMetrics.deltaCorrectness },
                        { label: 'Полнота', old: globalMetrics.avgOldCompleteness, new: globalMetrics.avgNewCompleteness, delta: globalMetrics.deltaCompleteness },
                      ].map((row, i) => (
                        <tr key={i} style={{ borderBottom: `1px solid ${border}` }}>
                          <td style={{ padding: '14px', fontWeight: '500' }}>{row.label}</td>
                          <td style={{ padding: '14px', textAlign: 'center' }}>{row.old.toFixed(3)}</td>
                          <td style={{ padding: '14px', textAlign: 'center' }}>{row.new.toFixed(3)}</td>
                          <td style={{ padding: '14px', textAlign: 'center', color: row.delta > 0 ? '#16a34a' : row.delta < 0 ? '#dc2626' : '#6b7280', fontWeight: '600' }}>
                            {row.delta >= 0 ? '+' : ''}{row.delta.toFixed(3)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* User Feedback Summary */}
                {globalMetrics.feedbackMetrics && (
                  <div style={{ marginTop: '40px' }}>
                    <h3 style={{ fontSize: '22px', fontWeight: '600', marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <span>⭐</span> Отзывы пользователей ({globalMetrics.feedbackMetrics.totalFeedback} оценок)
                    </h3>
                    {/* Helpful Rate Bar */}
                    <div style={{ marginBottom: '24px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                        <span>Нашли улучшение полезным</span>
                        <span style={{ fontWeight: '600' }}>{globalMetrics.feedbackMetrics.helpfulRate.toFixed(1)}%</span>
                      </div>
                      <div style={{ height: '12px', backgroundColor: darkMode ? '#334155' : '#e2e8f0', borderRadius: '6px', overflow: 'hidden' }}>
                        <div style={{ height: '100%', width: `${globalMetrics.feedbackMetrics.helpfulRate}%`, backgroundColor: '#059669', borderRadius: '6px' }} />
                      </div>
                    </div>
                    {/* Preference Bars */}
                    <div style={{ marginBottom: '24px' }}>
                      <div style={{ marginBottom: '12px' }}>Предпочтение подсказки:</div>
                      {[
                        { label: 'Новая (RAG)', count: globalMetrics.feedbackMetrics.preferredNew, color: '#059669' },
                        { label: 'Старая', count: globalMetrics.feedbackMetrics.preferredOld, color: '#dc2626' },
                        { label: 'Одинаково', count: globalMetrics.feedbackMetrics.preferredEqual, color: '#6b7280' },
                      ].map((item, i) => {
                        const pct = (item.count / globalMetrics.feedbackMetrics!.totalFeedback) * 100;
                        return (
                          <div key={i} style={{ marginBottom: '12px' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '14px', marginBottom: '4px' }}>
                              <span>{item.label} ({item.count})</span>
                              <span>{pct.toFixed(1)}%</span>
                            </div>
                            <div style={{ height: '10px', backgroundColor: darkMode ? '#334155' : '#e2e8f0', borderRadius: '5px', overflow: 'hidden' }}>
                              <div style={{ height: '100%', width: `${pct}%`, backgroundColor: item.color, borderRadius: '5px' }} />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
                <div style={{ marginTop: '32px', padding: '16px', backgroundColor: darkMode ? '#0f172a' : '#f8fafc', borderRadius: '12px' }}>
                  <p style={{ fontSize: '14px', color: textSecondary, fontStyle: 'italic' }}>
                    📈 Сводка по всем {globalMetrics.totalSessions} сессиям. Для детального анализа используйте экспорт в CSV.
                  </p>
                </div>
              </>
            )}
          </div>
        )}
        {currentPage === 'about' && <AboutPage darkMode={darkMode} />}
      </div>
    </div>
  );
}

export default App;
