import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronUp,
  Code2,
  History,
  MessageSquarePlus,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Trash2,
  User,
} from 'lucide-react';
import AssistantChart from '../components/AssistantChart';
import DataTable from '../components/DataTable';
import { Badge } from '../components/StateWidgets';
import { api } from '../services/api';

const STORAGE_KEY = 'zippto_ai_conversations_v1';

const WELCOME_CARDS = [
  {
    title: 'Night Profitability',
    question: 'Are night orders profitable?',
    tag: 'Unit Economics',
  },
  {
    title: 'Best City Performance',
    question: 'Which city has the best performance?',
    tag: 'City Ranking',
  },
  {
    title: 'Night vs. Day Comparison',
    question: 'Compare night and day orders.',
    tag: 'Performance',
  },
  {
    title: 'Free-Delivery Experiment',
    question: 'Did free delivery improve customer behavior?',
    tag: 'Causal ITT',
  },
  {
    title: 'Margin Waterfall',
    question: 'Show the contribution margin breakdown.',
    tag: 'Cost Structure',
  },
  {
    title: 'Executive Takeaways',
    question: 'What are the major business insights?',
    tag: 'Summary',
  },
];

function createConversation() {
  const id = `conv_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
  return {
    id,
    title: 'New Conversation',
    updatedAt: new Date().toISOString(),
    messages: [],
  };
}

function loadConversations() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [createConversation()];
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) return parsed;
  } catch {
    // ignore storage errors
  }
  return [createConversation()];
}

function formatTime(iso) {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return '';
  }
}

function renderBoldText(text) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-[var(--text-main)]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

export default function AskDataPage() {
  const [conversations, setConversations] = useState(loadConversations);
  const [activeId, setActiveId] = useState(() => loadConversations()[0]?.id);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [lastFailedQuestion, setLastFailedQuestion] = useState(null);
  const [historySearch, setHistorySearch] = useState('');
  const [showHistoryMobile, setShowHistoryMobile] = useState(false);
  const [expandedSql, setExpandedSql] = useState({});
  const scrollRef = useRef(null);

  const activeConv = useMemo(
    () => conversations.find((c) => c.id === activeId) || conversations[0],
    [conversations, activeId]
  );

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations.slice(0, 30)));
    } catch {
      // ignore storage quota errors
    }
  }, [conversations]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [activeConv?.messages?.length, loading]);

  const filteredHistory = useMemo(() => {
    const q = historySearch.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) =>
      c.title.toLowerCase().includes(q)
    );
  }, [conversations, historySearch]);

  const handleNewConversation = () => {
    const fresh = createConversation();
    setConversations((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setLastFailedQuestion(null);
    setShowHistoryMobile(false);
  };

  const handleClearCurrent = () => {
    if (!activeConv) return;
    setConversations((prev) =>
      prev.map((c) =>
        c.id === activeConv.id
          ? { ...c, title: 'New Conversation', messages: [], updatedAt: new Date().toISOString() }
          : c
      )
    );
    setLastFailedQuestion(null);
  };

  const handleDeleteConversation = (id, e) => {
    e.stopPropagation();
    setConversations((prev) => {
      const next = prev.filter((c) => c.id !== id);
      if (next.length === 0) {
        const fresh = createConversation();
        setActiveId(fresh.id);
        return [fresh];
      }
      if (id === activeId) {
        setActiveId(next[0].id);
      }
      return next;
    });
  };

  const sendQuestion = async (rawQuestion, { isRetry = false } = {}) => {
    const trimmed = String(rawQuestion || '').trim();
    if (!trimmed || loading || !activeConv) return;

    const targetId = activeConv.id;
    const nowIso = new Date().toISOString();
    setLastFailedQuestion(null);

    if (!isRetry) {
      setInput('');
      setConversations((prev) =>
        prev.map((c) => {
          if (c.id !== targetId) return c;
          const nextTitle =
            c.messages.length === 0
              ? trimmed.slice(0, 44) + (trimmed.length > 44 ? '…' : '')
              : c.title;
          return {
            ...c,
            title: nextTitle,
            updatedAt: nowIso,
            messages: [
              ...c.messages,
              { role: 'user', text: trimmed, timestamp: nowIso },
            ],
          };
        })
      );
    }

    setLoading(true);
    try {
      const historyPayload = activeConv.messages
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .slice(-6)
        .map((m) => ({ role: m.role, content: String(m.text || '').slice(0, 300) }));

      const resp = await api.askData(trimmed, targetId, historyPayload);
      const assistantMsg = {
        role: 'assistant',
        intent: resp.intent,
        text: resp.summary || resp.answer,
        kpis: resp.kpis || [],
        table: resp.table || null,
        chart: resp.chart || null,
        insights: resp.insights || [],
        clarification: resp.clarification || null,
        followups: resp.followups || [],
        sql: resp.sql || '',
        columns: resp.columns || [],
        rows: resp.rows || [],
        timestamp: new Date().toISOString(),
      };
      setConversations((prev) =>
        prev.map((c) =>
          c.id === targetId
            ? { ...c, updatedAt: assistantMsg.timestamp, messages: [...c.messages, assistantMsg] }
            : c
        )
      );
    } catch (err) {
      setLastFailedQuestion(trimmed);
      const errMsg = {
        role: 'assistant',
        intent: 'error',
        errorMessage: err.message || 'Unable to reach analytics API.',
        text: err.message || 'Unable to answer question right now.',
        timestamp: new Date().toISOString(),
      };
      setConversations((prev) =>
        prev.map((c) =>
          c.id === targetId
            ? { ...c, updatedAt: errMsg.timestamp, messages: [...c.messages, errMsg] }
            : c
        )
      );
    } finally {
      setLoading(false);
    }
  };

  const sentimentStyle = {
    positive: 'border-[#22C55E]/35 bg-[#22C55E]/10 text-[#22C55E]',
    negative: 'border-[#EF4444]/35 bg-[#EF4444]/10 text-[#EF4444]',
    warning: 'border-[#F59E0B]/35 bg-[#F59E0B]/10 text-[#F59E0B]',
    neutral: 'border-[var(--border-subtle)] bg-[var(--bg-inset)] text-[var(--text-muted)]',
  };

  const historySidebarContent = (
    <div className="flex flex-col h-full">
      <div className="p-3 border-b border-[var(--border-subtle)] space-y-2.5">
        <button
          type="button"
          onClick={handleNewConversation}
          className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold bg-[#8B5CF6] hover:bg-[#7C3AED] text-white transition-colors"
        >
          <MessageSquarePlus className="w-3.5 h-3.5" />
          New Conversation
        </button>
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={historySearch}
            onChange={(e) => setHistorySearch(e.target.value)}
            placeholder="Search history..."
            className="w-full bg-[var(--bg-inset)] border border-[var(--border-subtle)] rounded-lg pl-8 pr-2.5 py-1.5 text-xs text-[var(--text-main)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[#8B5CF6]"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {filteredHistory.length === 0 ? (
          <p className="text-[11px] text-[var(--text-muted)] text-center py-6">No matching chats</p>
        ) : (
          filteredHistory.map((conv) => {
            const isActive = conv.id === activeConv?.id;
            return (
              <div
                key={conv.id}
                role="button"
                tabIndex={0}
                onClick={() => {
                  setActiveId(conv.id);
                  setShowHistoryMobile(false);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    setActiveId(conv.id);
                    setShowHistoryMobile(false);
                  }
                }}
                className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-xs cursor-pointer transition-colors ${
                  isActive
                    ? 'bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 text-[var(--text-main)]'
                    : 'hover:bg-[var(--bg-inset)] border border-transparent text-[var(--text-secondary)]'
                }`}
              >
                <div className="min-w-0">
                  <p className="truncate font-medium">{conv.title}</p>
                  <p className="text-[10px] text-[var(--text-muted)] tabular-nums">
                    {conv.messages.length} msgs · {formatTime(conv.updatedAt)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={(e) => handleDeleteConversation(conv.id, e)}
                  aria-label={`Delete ${conv.title}`}
                  className="opacity-60 group-hover:opacity-100 p-1 rounded hover:bg-[#EF4444]/15 hover:text-[#EF4444] transition-opacity shrink-0"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );

  const hasMessages = (activeConv?.messages?.length || 0) > 0;

  return (
    <div className="flex gap-4 h-[calc(100vh-7.5rem)] min-h-[560px]">
      {/* Desktop Conversation History Sidebar */}
      <aside className="hidden lg:flex flex-col w-64 shrink-0 panel overflow-hidden">
        {historySidebarContent}
      </aside>

      {/* Mobile History Drawer */}
      {showHistoryMobile && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/55" onClick={() => setShowHistoryMobile(false)} />
          <div className="relative w-72 max-w-[85vw] h-full z-10 panel rounded-none">
            {historySidebarContent}
          </div>
        </div>
      )}

      {/* Main Chat Column */}
      <div className="flex-1 min-w-0 flex flex-col gap-3">
        {/* Assistant Header */}
        <div className="panel px-4 py-3 flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 flex items-center justify-center shrink-0">
              <Bot className="w-5 h-5 text-[#8B5CF6]" />
            </div>
            <div className="min-w-0">
              <h2 className="text-sm sm:text-base font-bold text-[var(--text-main)] truncate">
                Zippto AI Assistant
              </h2>
              <p className="text-xs text-[var(--text-muted)] truncate">
                Your intelligent Night Delivery Analytics Assistant.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setShowHistoryMobile(true)}
              className="lg:hidden inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-[var(--border-subtle)] bg-[var(--bg-inset)] text-[var(--text-secondary)]"
            >
              <History className="w-3.5 h-3.5" />
              History
            </button>
            {hasMessages && (
              <button
                type="button"
                onClick={handleClearCurrent}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-[var(--border-subtle)] bg-[var(--bg-inset)] hover:border-[var(--border-strong)] text-[var(--text-secondary)]"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear
              </button>
            )}
            <button
              type="button"
              onClick={handleNewConversation}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 text-[#8B5CF6] hover:bg-[#8B5CF6]/25"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">New Chat</span>
            </button>
          </div>
        </div>

        {/* Scrollable Thread or Welcome Screen */}
        <div ref={scrollRef} className="panel flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
          {!hasMessages ? (
            <div className="max-w-3xl mx-auto py-4 sm:py-8 space-y-6">
              <div className="text-center space-y-2">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-[#8B5CF6]/15 text-[#8B5CF6] border border-[#8B5CF6]/30">
                  <Sparkles className="w-3.5 h-3.5" />
                  100% Grounded in DuckDB & Validated Analytics
                </div>
                <h3 className="text-lg sm:text-xl font-bold text-[var(--text-main)]">
                  Ask anything about Zippto Night Delivery
                </h3>
                <p className="text-xs sm:text-sm text-[var(--text-muted)] max-w-xl mx-auto">
                  Every metric, chart, and table is computed live from the audited DuckDB warehouse—never guessed.
                  Pick a prompt below or ask your own follow-up question.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {WELCOME_CARDS.map((card) => (
                  <button
                    key={card.question}
                    type="button"
                    onClick={() => sendQuestion(card.question)}
                    className="text-left p-3.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-inset)] hover:border-[#8B5CF6]/60 hover:bg-[#8B5CF6]/5 transition-all space-y-1.5 group"
                  >
                    <span className="inline-block text-[10px] font-semibold uppercase tracking-wider text-[#8B5CF6]">
                      {card.tag}
                    </span>
                    <p className="text-xs font-semibold text-[var(--text-main)] group-hover:text-[#8B5CF6] transition-colors">
                      {card.question}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            activeConv.messages.map((msg, idx) => {
              const sqlKey = `${activeConv.id}_${idx}`;
              const isUser = msg.role === 'user';
              return (
                <div
                  key={idx}
                  className={`flex items-start gap-3 ${isUser ? 'justify-end' : ''}`}
                >
                  {!isUser && (
                    <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-4 h-4 text-[#8B5CF6]" />
                    </div>
                  )}

                  <div
                    className={`max-w-[90%] sm:max-w-[85%] rounded-xl px-4 py-3 text-sm space-y-3 ${
                      isUser
                        ? 'bg-[#8B5CF6]/20 border border-[#8B5CF6]/40 text-[var(--text-main)]'
                        : msg.intent === 'error'
                        ? 'bg-[#EF4444]/10 border border-[#EF4444]/40 text-[var(--text-main)]'
                        : 'bg-[var(--bg-inset)] border border-[var(--border-subtle)] text-[var(--text-secondary)]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {!isUser && msg.intent && (
                          <Badge
                            tone={
                              msg.intent === 'error'
                                ? 'danger'
                                : msg.intent === 'fallback' || msg.intent === 'clarification'
                                ? 'warning'
                                : 'accent'
                            }
                          >
                            {msg.intent.replace(/_/g, ' ')}
                          </Badge>
                        )}
                      </div>
                      {msg.timestamp && (
                        <span className="text-[10px] text-[var(--text-muted)] tabular-nums">
                          {formatTime(msg.timestamp)}
                        </span>
                      )}
                    </div>

                    {msg.intent === 'error' ? (
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div className="flex items-start gap-2 text-xs">
                          <AlertTriangle className="w-4 h-4 text-[#EF4444] shrink-0 mt-0.5" />
                          <span>{msg.errorMessage || msg.text}</span>
                        </div>
                        {lastFailedQuestion && (
                          <button
                            type="button"
                            onClick={() => sendQuestion(lastFailedQuestion, { isRetry: true })}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[var(--bg-card)] border border-[var(--border-subtle)] hover:border-[var(--border-strong)] shrink-0"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                            Retry
                          </button>
                        )}
                      </div>
                    ) : (
                      <p className="leading-relaxed text-[13px] whitespace-pre-line">
                        {renderBoldText(msg.text)}
                      </p>
                    )}

                    {/* Inline KPI Cards */}
                    {msg.kpis && msg.kpis.length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                        {msg.kpis.map((kpi, kIdx) => (
                          <div
                            key={kIdx}
                            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] p-2.5 space-y-1"
                          >
                            <p className="text-[10px] uppercase tracking-wider text-[var(--text-muted)] truncate">
                              {kpi.label}
                            </p>
                            <p className="text-sm font-bold text-[var(--text-main)] tabular-nums">
                              {kpi.value}
                            </p>
                            {kpi.delta && (
                              <span
                                className={`inline-block text-[10px] px-1.5 py-0.5 rounded border ${
                                  sentimentStyle[kpi.sentiment] || sentimentStyle.neutral
                                }`}
                              >
                                {kpi.delta}
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Inline Interactive Chart */}
                    {msg.chart && <AssistantChart chart={msg.chart} />}

                    {/* Inline Structured Table */}
                    {msg.table && msg.table.rows && msg.table.rows.length > 0 && (
                      <DataTable
                        caption="Assistant query results"
                        searchable={false}
                        pageSize={8}
                        rows={msg.table.rows}
                        columns={msg.table.columns.map((c, ci) => ({
                          key: c.key,
                          label: c.label,
                          isRowHeader: ci === 0,
                          align: ci === 0 ? 'left' : 'right',
                          render: (v) =>
                            typeof v === 'number'
                              ? Number.isInteger(v)
                                ? v.toLocaleString('en-IN')
                                : v.toFixed(2)
                              : v,
                        }))}
                      />
                    )}

                    {/* Bulleted Insights */}
                    {msg.insights && msg.insights.length > 0 && (
                      <ul className="list-disc pl-4 space-y-1 text-xs text-[var(--text-muted)]">
                        {msg.insights.map((ins, iIdx) => (
                          <li key={iIdx}>{ins}</li>
                        ))}
                      </ul>
                    )}

                    {/* Clarification / Follow-up Chips */}
                    {msg.clarification?.options && (
                      <div className="flex flex-wrap gap-2 pt-1">
                        {msg.clarification.options.map((opt) => (
                          <button
                            key={opt.query}
                            type="button"
                            onClick={() => sendQuestion(opt.query)}
                            className="px-3 py-1.5 rounded-full text-xs font-medium bg-[#8B5CF6]/15 hover:bg-[#8B5CF6]/25 text-[#8B5CF6] border border-[#8B5CF6]/35 transition-colors"
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    )}

                    {!msg.clarification && msg.followups && msg.followups.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {msg.followups.map((fq) => (
                          <button
                            key={fq}
                            type="button"
                            onClick={() => sendQuestion(fq)}
                            className="px-2.5 py-1 rounded-full text-[11px] bg-[var(--bg-card)] hover:border-[#8B5CF6]/50 border border-[var(--border-subtle)] text-[var(--text-secondary)] transition-colors"
                          >
                            {fq}
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Collapsible DuckDB SQL */}
                    {msg.sql && (
                      <div>
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedSql((prev) => ({ ...prev, [sqlKey]: !prev[sqlKey] }))
                          }
                          className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#38BDF8] hover:opacity-80"
                        >
                          <Code2 className="w-3.5 h-3.5" />
                          {expandedSql[sqlKey] ? 'Hide SQL' : 'Show Executed DuckDB SQL'}
                          {expandedSql[sqlKey] ? (
                            <ChevronUp className="w-3 h-3" />
                          ) : (
                            <ChevronDown className="w-3 h-3" />
                          )}
                        </button>
                        {expandedSql[sqlKey] && (
                          <pre className="mt-2 p-3 rounded-lg bg-[var(--bg-card)] border border-[var(--border-subtle)] text-[11px] text-[#38BDF8] overflow-x-auto">
                            {msg.sql}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>

                  {isUser && (
                    <div className="w-8 h-8 rounded-lg bg-[#38BDF8]/15 border border-[#38BDF8]/35 flex items-center justify-center shrink-0 mt-0.5">
                      <User className="w-4 h-4 text-[#38BDF8]" />
                    </div>
                  )}
                </div>
              );
            })
          )}

          {loading && (
            <div className="flex items-center gap-3 text-xs text-[var(--text-muted)]">
              <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 flex items-center justify-center">
                <Bot className="w-4 h-4 text-[#8B5CF6] animate-pulse" />
              </div>
              Querying validated DuckDB analytics…
            </div>
          )}
        </div>

        {/* Fixed Bottom Input Composer (Enter to send, Shift+Enter for newline) */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="panel p-2.5 flex items-end gap-2 shrink-0"
        >
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendQuestion(input);
              }
            }}
            placeholder="Ask about profitability, cities, night vs. day, experiment lift, or 4-week forecast... (Shift+Enter for newline)"
            className="flex-1 resize-none bg-transparent px-3 py-2 text-sm text-[var(--text-main)] placeholder-[var(--text-muted)] focus:outline-none max-h-28"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#8B5CF6] hover:bg-[#7C3AED] disabled:opacity-40 text-white transition-colors shrink-0"
          >
            <Send className="w-3.5 h-3.5" />
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
