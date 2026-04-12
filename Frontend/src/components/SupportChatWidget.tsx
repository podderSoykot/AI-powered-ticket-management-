import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { assistantChat, type ChatMessage, type TravelAdviceCard } from "../api/assistant";
import type { TripListItem } from "../api/types";
import { ApiError } from "../api/http";
import { renderAssistantMarkdown } from "../lib/supportChatMarkdown";

const WELCOME: ChatMessage = {
  role: "assistant",
  content:
    "Hi — ask about **buses** (e.g. Faridpur to Madhukhali), **weather / best time** to travel, or support. " +
    "Open the **full assistant** for ticket scan and filing complaints.",
};

/**
 * Fixed bottom-right launcher: click to expand a chat panel and type. Mounted at app root so it appears on every route.
 * Hidden only on `/support-assistant` (full assistant page) to avoid duplicate UI.
 */
export function SupportChatWidget() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [adviceCards, setAdviceCards] = useState<TravelAdviceCard[] | null>(null);
  const [busTrips, setBusTrips] = useState<TripListItem[] | null>(null);
  const threadRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = useCallback(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading, open, scrollToBottom]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;
    setLoading(true);
    setError(null);
    const next = [...messages, { role: "user" as const, content: text }];
    setMessages(next);
    setInput("");
    try {
      const res = await assistantChat({ messages: [...messages, { role: "user", content: text }] });
      setMessages([...next, { role: "assistant", content: res.reply }]);
      setAdviceCards(res.travel_advice_cards ?? null);
      setBusTrips(res.bus_trips ?? null);
    } catch (e) {
      setMessages(next.slice(0, -1));
      setInput(text);
      setError(e instanceof ApiError ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }, [input, loading, messages]);

  if (pathname === "/support-assistant") {
    return null;
  }

  return (
    <div className="support-chat-widget-root" aria-live="polite">
      {open && (
        <button
          type="button"
          className="support-chat-widget-backdrop"
          aria-label="Close assistant"
          onClick={() => setOpen(false)}
        />
      )}

      <div
        id="support-chat-widget-dialog"
        className={`support-chat-widget-panel ${open ? "is-open" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="support-chat-widget-heading"
        aria-label="Travel assistant chat"
      >
        {open && (
          <>
            <header className="support-chat-widget-header">
              <div className="support-chat-widget-header-brand">
                <div className="support-chat-widget-header-avatar" aria-hidden>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                </div>
                <div className="support-chat-widget-header-text">
                  <div className="support-chat-widget-header-title-row">
                    <h2 id="support-chat-widget-heading" className="support-chat-widget-title">
                      Travel assistant
                    </h2>
                    <span className="support-chat-widget-status" title="Assistant is available">
                      <span className="support-chat-widget-status-dot" aria-hidden />
                      Online
                    </span>
                  </div>
                  <p className="support-chat-widget-sub">Buses, weather, and support — ask anything.</p>
                </div>
              </div>
              <div className="support-chat-widget-header-actions">
                <Link to="/support-assistant" className="support-chat-widget-link" onClick={() => setOpen(false)}>
                  Expand
                </Link>
                <button type="button" className="support-chat-widget-icon-btn" onClick={() => setOpen(false)} aria-label="Close chat">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
                    <path d="M18 6L6 18M6 6l12 12" />
                  </svg>
                </button>
              </div>
            </header>

            {!!adviceCards?.length && (
              <div className="support-chat-widget-advice-strip">
                {adviceCards.slice(0, 2).map((c) => (
                  <div key={c.kind + c.title} className="support-chat-widget-advice-chip" title={c.body.replace(/\*\*/g, "")}>
                    {c.icon ? <span>{c.icon}</span> : null}
                    <span>{c.title}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="support-chat-widget-thread" ref={threadRef}>
              {messages.map((m, i) => (
                <div key={i} className={`support-chat-widget-turn support-chat-widget-turn--${m.role}`}>
                  <div className="support-chat-widget-avatar" aria-hidden>
                    {m.role === "user" ? (
                      "You"
                    ) : (
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 8V4H8" />
                        <rect width="16" height="12" x="4" y="8" rx="2" />
                        <path d="M2 14h2" />
                        <path d="M20 14h2" />
                        <path d="M15 13v2" />
                        <path d="M9 13v2" />
                      </svg>
                    )}
                  </div>
                  <div className={`support-chat-widget-bubble support-chat-widget-bubble--${m.role}`}>
                    {m.role === "assistant" ? renderAssistantMarkdown(m.content) : <p className="support-chat-prose support-chat-prose--plain">{m.content}</p>}
                  </div>
                </div>
              ))}
              {loading && (
                <div className="support-chat-widget-turn support-chat-widget-turn--assistant">
                  <div className="support-chat-widget-avatar" aria-hidden>
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M12 8V4H8" />
                      <rect width="16" height="12" x="4" y="8" rx="2" />
                      <path d="M2 14h2" />
                      <path d="M20 14h2" />
                      <path d="M15 13v2" />
                      <path d="M9 13v2" />
                    </svg>
                  </div>
                  <div className="support-chat-widget-bubble support-chat-widget-bubble--assistant support-chat-widget-bubble--typing">
                    <span className="support-typing-dot" />
                    <span className="support-typing-dot" />
                    <span className="support-typing-dot" />
                  </div>
                </div>
              )}
            </div>

            {!!busTrips?.length && (
              <div className="support-chat-widget-trips">
                <span className="support-chat-widget-trips-label">Trips</span>
                <div className="support-chat-widget-trips-scroll">
                  {busTrips.slice(0, 6).map((t) => (
                    <Link key={t.id} to={`/trips/${t.id}`} className="support-chat-widget-trip-chip" onClick={() => setOpen(false)}>
                      {new Date(t.departs_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · {t.bus_name.slice(0, 18)}
                      {t.bus_name.length > 18 ? "…" : ""}
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {error && <p className="support-chat-widget-error">{error}</p>}

            <footer className="support-chat-widget-footer">
              <div className="support-chat-widget-composer">
                <textarea
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      void send();
                    }
                  }}
                  placeholder="Write a message…"
                  className="support-chat-widget-input"
                  aria-label="Message"
                />
                <button
                  type="button"
                  className="support-chat-widget-send"
                  disabled={loading || !input.trim()}
                  onClick={() => void send()}
                  aria-label="Send message"
                >
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden>
                    <path
                      d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
              </div>
              <p className="support-chat-widget-composer-hint">
                <kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> for a new line
              </p>
            </footer>
          </>
        )}
      </div>

      <button
        type="button"
        className={`support-chat-widget-fab ${open ? "is-open" : ""}`}
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls="support-chat-widget-dialog"
      >
        <span className="support-chat-widget-fab-icon" aria-hidden>
          {open ? (
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          ) : (
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
            </svg>
          )}
        </span>
        {!open && <span className="support-chat-widget-fab-label">Help</span>}
      </button>
    </div>
  );
}
