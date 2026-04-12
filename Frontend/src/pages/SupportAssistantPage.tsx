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

function renderInlineMarkdown(segment: string): ReactNode[] {
  const out: ReactNode[] = [];
  const parts = segment.split(/(\*\*[^*]+\*\*)/g);
  parts.forEach((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) {
      out.push(<strong key={i}>{p.slice(2, -2)}</strong>);
    } else if (p) {
      out.push(<span key={i}>{p}</span>);
    }
  });
  return out;
}

function renderAssistantMarkdown(text: string): ReactNode {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let buf: string[] = [];
  let key = 0;

  const flush = () => {
    if (!buf.length) return;
    const joined = buf.join("\n").trimEnd();
    buf = [];
    if (!joined) return;
    blocks.push(
      <p key={`p-${key++}`} className="support-chat-prose">
        {renderInlineMarkdown(joined)}
      </p>
    );
  };

  for (const line of lines) {
    if (line.startsWith("### ")) {
      flush();
      blocks.push(
        <h4 key={`h-${key++}`} className="support-chat-subheading">
          {line.replace(/^###\s+/, "")}
        </h4>
      );
      continue;
    }
    if (line.trim() === "") {
      flush();
      continue;
    }
    buf.push(line);
  }
  flush();
  return <>{blocks}</>;
}

export function SupportAssistantPage() {
  const { user } = useAuth();
  const [pastedTicket, setPastedTicket] = useState("");
  const [ticketId, setTicketId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "I can help with **support issues**, **live bus search** in plain language (e.g. Faridpur to Madhukhali), and **weather / timing** tips for choosing a departure. " +
        "Ask naturally — I will show structured tips and trips when I can.",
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
      setError("Paste at least 10 characters of ticket or confirmation text to scan.");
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
      setError("Chat once to generate a draft, or edit title (3+) and description (10+) below.");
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
      setFileOk("Ticket created. Our team will use the AI routing fields on the server.");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not create ticket");
    } finally {
      setFileLoading(false);
    }
  }

  return (
    <div className="page support-assistant-page">
      <header className="support-assistant-hero-shell">
        <div className="support-assistant-hero-inner">
          <div>
            <p className="support-assistant-badge">Smart support</p>
            <h1 className="support-assistant-title">Travel assistant</h1>
            <p className="support-assistant-lead">
              Natural language for buses, timing, and weather-aware planning — plus ticket scan and formal complaints.
            </p>
            {!user && (
              <p className="muted small">
                <Link to="/login">Log in</Link> to file tickets and link a ticket ID for context.
              </p>
            )}
          </div>
          <div className="support-assistant-hero-meta card">
            <p className="muted small" style={{ margin: 0 }}>
              Powered by the same NLP stack as support tickets. With <code>OPENAI_API_KEY</code> on the API, replies
              are conversational; otherwise you get clear rule-based guidance.
            </p>
          </div>
        </div>
      </header>

      <div className="support-assistant-layout">
        <main className="support-assistant-main">
          {!!adviceCards?.length && (
            <section className="support-assistant-advice-deck" aria-label="Travel timing and weather tips">
              {adviceCards.map((c) => (
                <article key={c.kind + c.title} className={`support-advice-card support-advice-card--${c.kind}`}>
                  <h3 className="support-advice-card-title">
                    {c.icon ? <span className="support-advice-card-icon">{c.icon}</span> : null}
                    {c.title}
                  </h3>
                  <p className="support-advice-card-body">{renderInlineMarkdown(c.body)}</p>
                </article>
              ))}
            </section>
          )}

          <section className="card support-assistant-chat-card">
            <div className="support-assistant-chat-head">
              <h2 className="support-assistant-h2">Conversation</h2>
              <span className="support-assistant-chat-hint">Shift+Enter for newline</span>
            </div>
            {user && (
              <label className="support-assistant-field support-assistant-field--inline">
                <span className="muted small">Linked ticket ID</span>
                <input
                  type="text"
                  inputMode="numeric"
                  value={ticketId}
                  onChange={(e) => setTicketId(e.target.value)}
                  placeholder="Optional — your tickets only"
                />
              </label>
            )}
            <div className="support-assistant-thread">
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={`support-assistant-turn support-assistant-turn--${m.role}`}
                >
                  <div className="support-assistant-avatar" aria-hidden>
                    {m.role === "user" ? "You" : "AI"}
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
                    AI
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
                placeholder="e.g. Good time to travel when weather is clear — or Faridpur to Madhukhali tomorrow…"
              />
              <div className="support-assistant-composer-actions">
                <button type="submit" className="btn primary" disabled={loading}>
                  {loading ? "Sending…" : "Send"}
                </button>
              </div>
            </form>
          </section>

          <section className="card support-assistant-draft">
            <h2 className="support-assistant-h2">Complaint draft</h2>
            <p className="muted small">Pre-filled from your last turn; edit before submitting.</p>
            <label className="support-assistant-field">
              <span className="muted small">Title</span>
              <input value={draftTitle} onChange={(e) => setDraftTitle(e.target.value)} maxLength={255} />
            </label>
            <label className="support-assistant-field">
              <span className="muted small">Description</span>
              <textarea rows={6} value={draftDescription} onChange={(e) => setDraftDescription(e.target.value)} />
            </label>
            <button type="button" className="btn primary" disabled={fileLoading} onClick={() => void onFileComplaint()}>
              {fileLoading ? "Submitting…" : "File support ticket"}
            </button>
          </section>
        </main>

        <aside className="support-assistant-sidebar">
          <section className="card support-assistant-side-block">
            <h2 className="support-assistant-h2">Scan ticket</h2>
            <p className="muted small">Paste confirmation text for NLP signals.</p>
            <textarea
              className="support-assistant-paste"
              rows={5}
              value={pastedTicket}
              onChange={(e) => setPastedTicket(e.target.value)}
              placeholder="PNR, route, seats, amount…"
            />
            <button type="button" className="btn ghost" disabled={scanLoading} onClick={() => void onScan()}>
              {scanLoading ? "Analyzing…" : "Analyze paste"}
            </button>
            {scanSummary && <p className="support-assistant-scan-summary">{scanSummary}</p>}
          </section>

          <section className="card support-assistant-side-block">
            <h2 className="support-assistant-h2">NLP signals</h2>
            {!analysis && <p className="muted small">Send a message or scan to populate.</p>}
            {analysis && (
              <dl className="support-assistant-dl">
                <dt>Category</dt>
                <dd>{analysis.primary_category}</dd>
                <dt>Priority</dt>
                <dd>{analysis.priority}</dd>
                <dt>Sentiment</dt>
                <dd>{analysis.sentiment}</dd>
                <dt>Queue</dt>
                <dd>{analysis.department.replace(/_/g, " ")}</dd>
                <dt>Model</dt>
                <dd className="mono small">{analysis.model_used}</dd>
                <dt>Confidence</dt>
                <dd>{(analysis.confidence * 100).toFixed(0)}%</dd>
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
                    <dt>Actions</dt>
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
          </section>

          {parsedBusSearch && (
            <section className="card support-assistant-side-block support-assistant-bus-panel">
              <h2 className="support-assistant-h2">Live buses</h2>
              <p className="muted small">
                <strong>{parsedBusSearch.origin}</strong> → <strong>{parsedBusSearch.destination}</strong>
                <br />
                <span className="mono">{parsedBusSearch.date}</span>
                {parsedBusSearch.date_inferred ? " · date inferred" : ""}
              </p>
              {!busTrips?.length && <p className="muted small">No trips that day for this stop order.</p>}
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
            </section>
          )}
        </aside>
      </div>

      {error && <p className="error-banner support-assistant-error">{error}</p>}
      {fileOk && <p className="success-banner">{fileOk}</p>}
    </div>
  );
}
