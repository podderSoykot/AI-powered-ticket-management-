import { FormEvent, useCallback, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  analyzePastedTicketText,
  assistantChat,
  type AssistantAnalysis,
  type ChatMessage,
  type ParsedBusSearchMeta,
  type TravelAdviceCard,
} from "../api/assistant";
import type { TripListItem } from "../api/types";
import { createSupportTicket } from "../api/tickets";
import { ApiError } from "../api/http";
import { useAuth } from "../context/AuthContext";
import { renderAssistantMarkdown, renderInlineMarkdown } from "../lib/supportChatMarkdown";

function ToolsSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="support-tools-section">
      <h3 className="support-tools-label">{title}</h3>
      {children}
    </div>
  );
}

export function SupportAssistantPage() {
  const { user } = useAuth();
  const [pastedTicket, setPastedTicket] = useState("");
  const [ticketId, setTicketId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "Ask about **buses** (e.g. Faridpur to Madhukhali), **weather and timing**, or support. " +
        "Use the **Help** button on other pages for the same assistant in a compact window.",
    },
  ]);
  const [input, setInput] = useState("");
  const [analysis, setAnalysis] = useState<AssistantAnalysis | null>(null);
  const [scanSummary, setScanSummary] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftDescription, setDraftDescription] = useState("");
  const [loading, setLoading] = useState(false);
  const [scanLoading, setScanLoading] = useState(false);
  const [fileLoading, setFileLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileOk, setFileOk] = useState<string | null>(null);
  const [busTrips, setBusTrips] = useState<TripListItem[] | null>(null);
  const [parsedBusSearch, setParsedBusSearch] = useState<ParsedBusSearchMeta | null>(null);
  const [adviceCards, setAdviceCards] = useState<TravelAdviceCard[] | null>(null);

  const onScan = useCallback(async () => {
    const t = pastedTicket.trim();
    if (t.length < 10) {
      setError("Paste at least 10 characters to scan.");
      return;
    }
    setScanLoading(true);
    setError(null);
    setScanSummary(null);
    try {
      const res = await analyzePastedTicketText(t);
      setAnalysis(res.analysis);
      setScanSummary(res.summary_for_user);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Scan failed");
    } finally {
      setScanLoading(false);
    }
  }, [pastedTicket]);

  const submitChat = useCallback(async () => {
    const text = input.trim();
    if (!text) return;
    setLoading(true);
    setError(null);
    setFileOk(null);
    const next: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setInput("");
    try {
      const tid = ticketId.trim() ? Number(ticketId.trim()) : undefined;
      const res = await assistantChat({
        messages: [...messages, { role: "user", content: text }],
        ticket_id: tid && Number.isFinite(tid) ? tid : undefined,
        pasted_ticket_text: pastedTicket.trim() || null,
      });
      setMessages([...next, { role: "assistant", content: res.reply }]);
      setAnalysis(res.analysis);
      setBusTrips(res.bus_trips ?? null);
      setParsedBusSearch(res.parsed_bus_search ?? null);
      setAdviceCards(res.travel_advice_cards ?? null);
      if (res.draft_ticket_title) setDraftTitle(res.draft_ticket_title);
      if (res.draft_ticket_description) setDraftDescription(res.draft_ticket_description);
    } catch (err) {
      setMessages(next.slice(0, -1));
      setInput(text);
      setError(err instanceof ApiError ? err.message : "Chat request failed");
    } finally {
      setLoading(false);
    }
  }, [input, messages, pastedTicket, ticketId]);

  const onSend = (e: FormEvent) => {
    e.preventDefault();
    void submitChat();
  };

  async function onFileComplaint() {
    if (!user) {
      setError("Sign in to file a support ticket.");
      return;
    }
    if (draftTitle.trim().length < 3 || draftDescription.trim().length < 10) {
      setError("Chat once for a draft, or edit title (3+) and description (10+).");
      return;
    }
    setFileLoading(true);
    setError(null);
    setFileOk(null);
    try {
      await createSupportTicket({
        title: draftTitle.trim(),
        description: draftDescription.trim(),
      });
      setFileOk("Ticket created. Staff will see AI routing on the server.");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not create ticket");
    } finally {
      setFileLoading(false);
    }
  }

  return (
    <div className="page support-assistant-page">
      <div className="support-assistant-shell">
        <header className="support-assistant-hero">
          <div className="support-assistant-hero-main">
            <p className="support-assistant-kicker">Assistant</p>
            <h1 className="support-assistant-page-title">Travel & support</h1>
            <p className="support-assistant-page-lead">
              Buses in plain language, timing tips, and ticket help — same NLP as your support queue.
              {!user && (
                <>
                  {" "}
                  <Link to="/login" className="support-assistant-inline-link">
                    Log in
                  </Link>{" "}
                  to file tickets or link a ticket ID.
                </>
              )}
            </p>
          </div>
          <p className="support-assistant-hero-note">
            Optional <code>OPENAI_API_KEY</code> on the API enables richer replies; otherwise replies stay rule-based and
            predictable.
          </p>
        </header>

        <div className="support-assistant-grid">
          <div className="support-assistant-workspace">
            {!!adviceCards?.length && (
              <div className="support-assistant-advice-rail" aria-label="Tips">
                {adviceCards.map((c) => (
                  <article key={c.kind + c.title} className={`support-advice-chip support-advice-chip--${c.kind}`}>
                    <span className="support-advice-chip-title">
                      {c.icon ? <span className="support-advice-chip-ico">{c.icon}</span> : null}
                      {c.title}
                    </span>
                    <p className="support-advice-chip-text">{renderInlineMarkdown(c.body)}</p>
                  </article>
                ))}
              </div>
            )}

            <div className="support-assistant-chat-zone">
              <div className="support-assistant-chat-toolbar">
                <div className="support-assistant-chat-toolbar-main">
                  <span className="support-assistant-chat-title">Messages</span>
                  <span className="support-assistant-chat-meta">Assistant</span>
                </div>
              </div>
              {user && (
                <div className="support-assistant-ticket-row">
                  <label className="support-assistant-ticket-label">
                    <span>Ticket ID</span>
                    <input
                      type="text"
                      inputMode="numeric"
                      value={ticketId}
                      onChange={(e) => setTicketId(e.target.value)}
                      placeholder="Optional"
                    />
                  </label>
                </div>
              )}
              <div className="support-assistant-thread">
                {messages.map((m, i) => (
                  <div key={i} className={`support-assistant-turn support-assistant-turn--${m.role}`}>
                    <div className="support-assistant-avatar" aria-hidden>
                      {m.role === "user" ? (
                        "You"
                      ) : (
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M12 8V4H8" />
                          <rect width="16" height="12" x="4" y="8" rx="2" />
                          <path d="M2 14h2" />
                          <path d="M20 14h2" />
                          <path d="M15 13v2" />
                          <path d="M9 13v2" />
                        </svg>
                      )}
                    </div>
                    <div className={`support-assistant-bubble support-assistant-bubble--${m.role}`}>
                      {m.role === "assistant" ? (
                        renderAssistantMarkdown(m.content)
                      ) : (
                        <p className="support-chat-prose support-chat-prose--plain">{m.content}</p>
                      )}
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="support-assistant-turn support-assistant-turn--assistant">
                    <div className="support-assistant-avatar" aria-hidden>
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 8V4H8" />
                        <rect width="16" height="12" x="4" y="8" rx="2" />
                        <path d="M2 14h2" />
                        <path d="M20 14h2" />
                        <path d="M15 13v2" />
                        <path d="M9 13v2" />
                      </svg>
                    </div>
                    <div className="support-assistant-bubble support-assistant-bubble--assistant support-assistant-bubble--typing">
                      <span className="support-typing-dot" />
                      <span className="support-typing-dot" />
                      <span className="support-typing-dot" />
                    </div>
                  </div>
                )}
              </div>
              <form className="support-assistant-composer" onSubmit={onSend}>
                <div className="support-assistant-composer-box">
                  <textarea
                    rows={3}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        void submitChat();
                      }
                    }}
                    placeholder="Ask about routes, weather, or paste trip details…"
                    className="support-assistant-composer-input"
                    aria-label="Message"
                  />
                  <button type="submit" className="support-assistant-send-btn" disabled={loading || !input.trim()} aria-label="Send message">
                    {loading ? (
                      <span className="support-assistant-send-spinner" aria-hidden />
                    ) : (
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
                        <path
                          d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    )}
                  </button>
                </div>
                <p className="support-assistant-composer-hint">
                  <kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> new line
                </p>
              </form>
            </div>
          </div>

          <aside className="support-assistant-tools" aria-label="Tools and context">
            <div className="support-assistant-tools-panel">
              <ToolsSection title="Scan confirmation">
                <p className="support-tools-hint">Paste SMS, email, or app text (10+ characters).</p>
                <textarea
                  className="support-tools-textarea"
                  rows={4}
                  value={pastedTicket}
                  onChange={(e) => setPastedTicket(e.target.value)}
                  placeholder="PNR, route, seats…"
                />
                <button type="button" className="btn ghost support-tools-btn" disabled={scanLoading} onClick={() => void onScan()}>
                  {scanLoading ? "Analyzing…" : "Run scan"}
                </button>
                {scanSummary && <p className="support-tools-summary">{scanSummary}</p>}
              </ToolsSection>

              <ToolsSection title="Signals">
                {!analysis && <p className="support-tools-empty">Chat or scan to see category, priority, and intents.</p>}
                {analysis && (
                  <dl className="support-assistant-dl support-assistant-dl--compact">
                    <dt>Category</dt>
                    <dd>{analysis.primary_category}</dd>
                    <dt>Priority</dt>
                    <dd>{analysis.priority}</dd>
                    <dt>Sentiment</dt>
                    <dd>{analysis.sentiment}</dd>
                    <dt>Queue</dt>
                    <dd>{analysis.department.replace(/_/g, " ")}</dd>
                    <dt>Confidence</dt>
                    <dd>{(analysis.confidence * 100).toFixed(0)}%</dd>
                    <dt>Model</dt>
                    <dd className="mono support-tools-mono">{analysis.model_used}</dd>
                    {analysis.labels.length > 0 && (
                      <>
                        <dt>Labels</dt>
                        <dd>{analysis.labels.join(" · ")}</dd>
                      </>
                    )}
                    {analysis.intents_detected.length > 0 && (
                      <>
                        <dt>Intents</dt>
                        <dd className="support-assistant-tags">
                          {analysis.intents_detected.map((x) => (
                            <span key={x} className="tag">
                              {x}
                            </span>
                          ))}
                        </dd>
                      </>
                    )}
                    {analysis.suggested_actions.length > 0 && (
                      <>
                        <dt>Next</dt>
                        <dd>
                          <ul className="support-assistant-actions">
                            {analysis.suggested_actions.map((a) => (
                              <li key={a}>{a}</li>
                            ))}
                          </ul>
                        </dd>
                      </>
                    )}
                  </dl>
                )}
              </ToolsSection>

              {parsedBusSearch && (
                <ToolsSection title="Matching trips">
                  <p className="support-tools-route">
                    <strong>{parsedBusSearch.origin}</strong>
                    <span className="support-tools-route-arrow">→</span>
                    <strong>{parsedBusSearch.destination}</strong>
                  </p>
                  <p className="support-tools-date mono">
                    {parsedBusSearch.date}
                    {parsedBusSearch.date_inferred ? " · inferred" : ""}
                  </p>
                  {!busTrips?.length && <p className="support-tools-empty">No trips that day for this stop order.</p>}
                  {!!busTrips?.length && (
                    <ul className="support-assistant-bus-list">
                      {busTrips.map((t) => (
                        <li key={t.id} className="support-assistant-bus-row">
                          <div className="support-assistant-bus-row-text">
                            <strong>{t.bus_name}</strong>
                            <span className="muted small">
                              {" "}
                              {t.bus_number} · {t.available_seats} seats · {String(t.ticket_price)}
                            </span>
                            <div className="muted small mono">{new Date(t.departs_at).toLocaleString()}</div>
                          </div>
                          <Link to={`/trips/${t.id}`} className="btn ghost small">
                            Open
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </ToolsSection>
              )}

              <ToolsSection title="File a ticket">
                <p className="support-tools-hint">Uses your last reply as a draft when signed in.</p>
                <label className="support-tools-field">
                  <span>Title</span>
                  <input value={draftTitle} onChange={(e) => setDraftTitle(e.target.value)} maxLength={255} />
                </label>
                <label className="support-tools-field">
                  <span>Description</span>
                  <textarea rows={5} value={draftDescription} onChange={(e) => setDraftDescription(e.target.value)} />
                </label>
                <button
                  type="button"
                  className="btn primary support-tools-btn"
                  disabled={fileLoading}
                  onClick={() => void onFileComplaint()}
                >
                  {fileLoading ? "Submitting…" : "Submit ticket"}
                </button>
              </ToolsSection>
            </div>
          </aside>
        </div>

        {error && <p className="error-banner support-assistant-toast support-assistant-toast--err">{error}</p>}
        {fileOk && <p className="success-banner support-assistant-toast">{fileOk}</p>}
      </div>
    </div>
  );
}
