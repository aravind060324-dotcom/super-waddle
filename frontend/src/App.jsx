import { useEffect, useRef, useState } from "react";

const DISCLAIMER = "Facts-only. No investment advice.";

/** Normalize Vercel VITE_API_BASE (allow host-only values; strip trailing slash). */
function resolveApiBase(raw) {
  let base = String(raw || "").trim().replace(/\/$/, "");
  if (!base) return "";
  if (!/^https?:\/\//i.test(base)) {
    base = `https://${base}`;
  }
  return base.replace(/\/$/, "");
}

const API_BASE = resolveApiBase(import.meta.env.VITE_API_BASE);

const EXAMPLES = [
  {
    label: "Expense Ratio (TER)",
    prompt:
      "What is the expense ratio of HDFC Large Cap Fund Direct Growth?",
  },
  {
    label: "Exit Load & Redemption",
    prompt: "What is the exit load for Bajaj Finserv Flexi Cap Fund Direct Growth?",
  },
  {
    label: "SIP Thresholds",
    prompt:
      "What is the minimum SIP amount for Navi Nifty 50 Index Fund Direct Growth?",
  },
];

const TYPE_META = {
  answer: {
    title: "Statutory Fact Check",
    badge: "Verified KIM/SID",
    tone: "ok",
    icon: "check_circle",
    citeIcon: "verified",
    citeFallback: "Official Scheme Document (KIM/SID)",
  },
  refusal: {
    title: "Statutory Scope Limit • Refusal",
    badge: "SEBI RA Reg. 2013",
    tone: "caution",
    icon: "gavel",
    citeIcon: "policy",
    citeFallback: "Regulatory Disclosure",
  },
  privacy_refusal: {
    title: "Privacy Boundary • Refusal",
    badge: "PII Guard",
    tone: "caution",
    icon: "gavel",
    citeIcon: "policy",
    citeFallback: "Privacy Policy Notice",
  },
  performance_link: {
    title: "Performance Data Directive",
    badge: "Daily Factsheet",
    tone: "ok",
    icon: "query_stats",
    citeIcon: "trending_up",
    citeFallback: "Official Fund Factsheet & Performance Disclosures",
  },
  error: {
    title: "Delivery Error",
    badge: "Retry",
    tone: "error",
    icon: "error",
    citeIcon: "link_off",
    citeFallback: null,
  },
};

function formatTime(date) {
  try {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

function isSafeHttpUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "http:" || u.protocol === "https:";
  } catch {
    return false;
  }
}

function Icon({ name, className = "", fill = false }) {
  return (
    <span
      className={`material-symbols-outlined ${fill ? "filled" : ""} ${className}`}
      aria-hidden="true"
    >
      {name}
    </span>
  );
}

function UserBubble({ text, at }) {
  return (
    <div className="turn turn-user">
      <div className="bubble-user">
        <p>{text}</p>
      </div>
      <div className="turn-stamp">User Query • {formatTime(at)}</div>
    </div>
  );
}

function AssistantCard({ message }) {
  if (message.pending) {
    return (
      <div className="loading-card" aria-live="polite">
        <div className="loading-icon">
          <Icon name="autorenew" className="spin" />
        </div>
        <div className="loading-copy">
          <div className="loading-title">
            <span>Looking up facts…</span>
            <Icon name="check" fill className="icon-sm teal" />
          </div>
          <span className="loading-sub">Scanning KIM / SID documents</span>
        </div>
      </div>
    );
  }

  const meta = TYPE_META[message.type] || TYPE_META.answer;
  const citation = message.citation;
  const showCite = citation?.url && isSafeHttpUrl(citation.url);
  const citeLabel =
    citation?.label && citation.label !== "Official source"
      ? citation.label
      : meta.citeFallback;

  return (
    <article
      className={`answer-card tone-${meta.tone}`}
      aria-live="polite"
    >
      <header className="answer-head">
        <div className={`answer-label tone-${meta.tone}`}>
          <Icon name={meta.icon} fill={meta.tone === "ok"} className="icon-md" />
          <span>{meta.title}</span>
        </div>
        <span className={`answer-badge tone-${meta.tone}`}>{meta.badge}</span>
      </header>

      <div className={meta.tone === "caution" ? "answer-body caution-body" : "answer-body"}>
        <p>{message.text}</p>
      </div>

      {(showCite || message.last_updated != null) && (
        <footer className="answer-foot">
          {showCite ? (
            <a
              className="cite-link"
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Icon name={meta.citeIcon} className="icon-sm" />
              <span>{citeLabel}</span>
              <Icon name="open_in_new" className="icon-xs" />
            </a>
          ) : (
            <span />
          )}
          {message.last_updated != null && message.last_updated !== "" && (
            <div className="updated">
              <Icon name="calendar_today" className="icon-xs" />
              <span>Last updated from sources: {message.last_updated}</span>
            </div>
          )}
        </footer>
      )}
    </article>
  );
}

async function askApi(text) {
  // Empty API_BASE (common Vercel misconfig) posts to the static host /ask → 405.
  if (!API_BASE && import.meta.env.PROD) {
    const err = new Error(
      "VITE_API_BASE is not set. In Vercel set it to your Railway HTTPS URL and redeploy.",
    );
    err.status = 0;
    throw err;
  }
  const res = await fetch(`${API_BASE}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, thread_id: "ask" }),
  });
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  const data = await res.json();
  const response = data.response || {};
  // Prefer server disclaimer when present (keeps UI copy aligned with API)
  if (data.disclaimer || response.disclaimer) {
    response.disclaimer = data.disclaimer || response.disclaimer;
  }
  return response;
}

export default function App() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [composerError, setComposerError] = useState(null);
  const [showExamples, setShowExamples] = useState(true);
  const endRef = useRef(null);
  const inputRef = useRef(null);

  const hasChat = messages.length > 0;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, sending]);

  async function sendQuestion(raw) {
    const text = (raw ?? input).trim();
    if (!text || sending) return;
    if (text.length > 4000) {
      setComposerError("Please keep questions under 4000 characters.");
      return;
    }

    setComposerError(null);
    setShowExamples(false);
    setInput("");
    setSending(true);

    const userMsg = {
      id: `u-${Date.now()}`,
      role: "user",
      text,
      at: new Date(),
    };
    const pendingId = `a-pending-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: pendingId, role: "assistant", pending: true },
    ]);

    try {
      const response = await askApi(text);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId
            ? {
                id: `a-${Date.now()}`,
                role: "assistant",
                pending: false,
                type: response.type || "answer",
                text: response.text || "",
                citation: response.citation || null,
                last_updated: response.last_updated ?? null,
              }
            : m,
        ),
      );
    } catch (err) {
      const detail =
        err?.message && String(err.message).includes("VITE_API_BASE")
          ? String(err.message)
          : "Couldn’t reach the assistant. Check VITE_API_BASE (Vercel) and that the Railway API is up.";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId
            ? {
                id: `a-${Date.now()}`,
                role: "assistant",
                pending: false,
                type: "error",
                text: detail,
                citation: null,
                last_updated: null,
              }
            : m,
        ),
      );
      setComposerError(detail);
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  function onSubmit(e) {
    e.preventDefault();
    sendQuestion(input);
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendQuestion(input);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="stat-strip" role="note">
          <div className="stat-inner">
            <div className="stat-left">
              <Icon name="verified_user" className="icon-accent" />
              <span className="stat-mode">Statutory Verification Mode</span>
              <span className="stat-sep">•</span>
              <span className="stat-disclaimer">{DISCLAIMER}</span>
            </div>
            <span className="stat-right">SID/KIM Grounded</span>
          </div>
        </div>

        <div className="brand-row">
          <div className="brand-inner">
            <div className="brand-text">
              <span className="brand-name">Mutual Fund FAQ Assistant</span>
              <div className="brand-sub">
                <span className="live-dot" aria-hidden="true" />
                <span>Curated Direct Growth Schemes • Facts Only</span>
              </div>
            </div>

            <nav className="top-nav" aria-label="Primary">
              <a href="#assistant" className="nav-link active" aria-current="page">
                Scheme Q&amp;A
              </a>
              <span className="nav-link disabled" title="Not available in this release">
                Regulatory Basis
              </span>
              <span className="nav-link disabled" title="Not available in this release">
                Filings
              </span>
            </nav>
          </div>
        </div>
      </header>

      <main className="main" id="assistant">
        <div className="compliance-banner">
          <div className="compliance-left">
            <Icon name="shield" fill className="icon-accent" />
            <span>{DISCLAIMER}</span>
          </div>
          <div className="compliance-right">
            <span className="ping" aria-hidden="true" />
            <span>SEBI Disclosures Bound</span>
          </div>
        </div>

        {(!hasChat || showExamples) && (
          <section className="hero-card">
            <div className="hero-glow" aria-hidden="true" />
            <div className="hero-kicker">
              <span className="kicker-accent">Audited Knowledge Base</span>
              <span className="kicker-sep">•</span>
              <span>Statutory Filings</span>
            </div>
            <h1 className="hero-title">Mutual Fund FAQ Assistant</h1>
            <p className="hero-welcome">
              Welcome. Ask factual questions about curated Direct Growth mutual
              fund schemes. I share verified facts with a source link — never
              investment advice.
            </p>

            <div className="scope-box">
              <Icon name="verified" className="icon-sm teal" />
              <div>
                <span className="scope-label">Scope of Schemes Covered</span>
                <p>
                  <strong>5 HDFC</strong> Direct Growth schemes plus full Direct
                  Growth catalogs for{" "}
                  <strong>Carnelian</strong>, <strong>Choice</strong>,{" "}
                  <strong>Bajaj Finserv</strong>, <strong>Navi</strong>,{" "}
                  <strong>DSP</strong>, <strong>ABSL</strong>, <strong>UTI</strong>,{" "}
                  <strong>Canara Robeco</strong>, <strong>WhiteOak Capital</strong>,
                  and <strong>ITI</strong>.
                </p>
              </div>
            </div>

            <div className="examples" role="region" aria-label="Suggested queries">
              <span className="examples-label">
                Select or query verified parameters:
              </span>
              <div className="example-grid">
                {EXAMPLES.map((ex) => (
                  <button
                    key={ex.prompt}
                    type="button"
                    className="example-chip"
                    disabled={sending}
                    onClick={() => sendQuestion(ex.prompt)}
                  >
                    <span className="example-label">{ex.label}</span>
                    <span className="example-prompt">“{ex.prompt}”</span>
                    <Icon name="arrow_forward" className="example-arrow" />
                  </button>
                ))}
              </div>
            </div>
          </section>
        )}

        {hasChat && !showExamples && (
          <button
            type="button"
            className="show-examples"
            onClick={() => setShowExamples(true)}
          >
            Show example questions
          </button>
        )}

        <section className="chat" aria-label="Conversation thread">
          {messages.map((m) =>
            m.role === "user" ? (
              <UserBubble key={m.id} text={m.text} at={m.at} />
            ) : (
              <div key={m.id} className="turn turn-assistant">
                <AssistantCard message={m} />
              </div>
            ),
          )}
          <div ref={endRef} />
        </section>

        <section className="composer-panel" aria-label="Query composer">
          <div className="composer-head">
            <div className="composer-title">
              <Icon name="edit_note" className="icon-sm teal" />
              <span>Verified Query Composer</span>
            </div>
            <span className="char-count">
              {input.length} / 4000
            </span>
          </div>
          <form onSubmit={onSubmit}>
            <label className="sr-only" htmlFor="query-input">
              Ask a factual mutual fund question
            </label>
            <textarea
              id="query-input"
              ref={inputRef}
              rows={2}
              maxLength={4000}
              disabled={sending}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Ask about expense ratio, exit load, SIP minimums…"
            />
            <div className="composer-foot">
              <p className="composer-hint">
                Enter to send • Shift+Enter for new line • Responses are strictly
                derived from official KIM &amp; SID filings.
              </p>
              <button
                type="submit"
                className="send-btn"
                disabled={sending || !input.trim()}
              >
                <span>Send</span>
                <Icon name="send" className="icon-sm" />
              </button>
            </div>
          </form>
          {composerError && (
            <p className="composer-err" role="alert">
              {composerError}
            </p>
          )}
        </section>
      </main>

      <footer className="sticky-footer">
        <div className="footer-inner">
          <div className="footer-meta">
            <div className="footer-scope">
              <Icon name="corporate_fare" className="icon-sm teal" />
              <span>Scope: Curated Direct Growth Schemes (11 AMCs)</span>
            </div>
            <span className="footer-refusal">
              Refusal active on forward projections
            </span>
          </div>
          <form className="footer-composer" onSubmit={onSubmit}>
            <Icon name="search" className="footer-search" />
            <input
              type="text"
              maxLength={4000}
              disabled={sending}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask statutory questions (e.g. TER, exit load, risk-o-meter)…"
              aria-label="Ask a statutory question"
            />
            <button
              type="submit"
              className="footer-send"
              disabled={sending || !input.trim()}
              aria-label="Submit inquiry"
            >
              <span className="footer-send-label">Query SID</span>
              <Icon name="arrow_upward" className="icon-sm" />
            </button>
          </form>
          <p className="legal-line">
            Mutual Fund investments are subject to market risks, read all scheme
            related documents carefully. SEBI Regulated Facts Only Interface.
          </p>
        </div>
      </footer>
    </div>
  );
}
