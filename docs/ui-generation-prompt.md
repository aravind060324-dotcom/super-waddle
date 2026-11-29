# UI Generation Prompt — Phase 5 Minimal Chat UI

Copy everything inside the **PROMPT** block below into a design/codegen agent (or use it as the brief for implementing the frontend). It is derived from [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) Phase 5, [`architecture.md`](./architecture.md) §9 / §11, [`api-schema.md`](./api-schema.md), and the existing Vite + React shell under `frontend/`.

---

## PROMPT

```text
You are building the production UI for “Mutual Fund FAQ Assistant” — a facts-only Q&A product for selected HDFC mutual fund schemes.

CONTEXT
- Backend Phases 0–3 are done. The UI is Phase 5 only.
- Phase 4 (multi-thread chat API / thread sidebar / conversation persistence) is SKIPPED and OUT OF SCOPE.
- The product is a single-session chat in the browser that calls POST /ask on every user message.
- Existing stack: React + Vite under `frontend/` (App.jsx, styles.css, main.jsx, index.html). Vite already proxies /health; extend the proxy for /ask.
- API base: `import.meta.env.VITE_API_BASE` or default `http://127.0.0.1:8000`.
- Do not invent new backend endpoints. Do not add thread CRUD, history APIs, auth, or account features.

PRODUCT PURPOSE
Retail investors and support/content teams ask objective FAQ questions (expense ratio, exit load, min SIP, riskometer, benchmark, statements process, etc.). The assistant never gives investment advice. The UI must make that compliance posture obvious and trustworthy.

REPLACE THE CURRENT PHASE-0 SHELL
Today App.jsx only shows a disclaimer banner, a welcome line, and /health JSON. Replace that shell with the full Phase 5 chat experience. Keep the project structure (Vite + React). You may refactor App.jsx into a few small components if clarity improves; avoid over-engineering.

═══════════════════════════════════════
FUNCTIONAL REQUIREMENTS (MUST)
═══════════════════════════════════════

1) Persistent disclaimer banner
- Always visible at the top of the viewport (sticky or fixed header strip).
- Exact copy: “Facts-only. No investment advice.”
- Do not hide it on scroll into chat. It is a compliance surface, not decorative chrome.

2) Initial / empty state (before any messages)
Must show on first load:
- Product name / brand as a clear hero-level signal (not just tiny nav text).
- One short welcome message explaining this is a facts-only FAQ for selected HDFC Direct Growth schemes.
- Exactly three clickable example questions:
  a) What is the expense ratio of HDFC Large Cap Fund Direct Growth?
  b) What is the exit load for HDFC Mid Cap Fund Direct Growth?
  c) What is the minimum SIP amount for HDFC Small Cap Fund Direct Growth?
- Clicking an example should SEND it immediately as a user message (preferred) OR prefill the input and focus send — pick one behavior and make it obvious.
- Chat input + send control visible in this state.
- No thread list, “New chat” sidebar, or conversation switcher.

3) Single-session chat pane
- All messages live in browser memory for this page session only (React state is fine).
- No localStorage/sessionStorage of message content that might contain PII; do not persist chats.
- Render a chronological list of turns:
  - User bubble: the question text
  - Assistant bubble: response text + citation + last-updated footer (when present)
- Optional ephemeral client-side id for the session is fine; the API accepts `thread_id` (default `"ask"`) but the server does not store history. You may omit sending a custom thread_id or send `"ask"`.

4) Wire to POST /ask
Request:
POST {API_BASE}/ask
Content-Type: application/json
Body:
{
  "text": "<user message>",
  "thread_id": "ask"   // optional; default on server is "ask"
}

Response envelope:
{
  "response": {
    "thread_id": "ask",
    "type": "answer" | "refusal" | "performance_link" | "privacy_refusal" | "error",
    "text": "… ≤ 3 sentences …",
    "citation": { "url": "https://…", "label": "Official source" } | null,
    "last_updated": "YYYY-MM-DD" | "unknown" | null,
    "disclaimer": "Facts-only. No investment advice."
  },
  "disclaimer": "Facts-only. No investment advice."
}

Rendering rules for assistant messages:
- Always show `response.text`.
- If `citation` is present: render as a single clickable link (use `label` as link text; open in new tab with rel="noopener noreferrer").
- If `last_updated` is present and not null: show footer line exactly in spirit of
  “Last updated from sources: <date>” (use the API value; if value is "unknown", still show it clearly).
- Visually distinguish response types lightly (not loud badges):
  - answer → normal factual reply
  - refusal / privacy_refusal → calm notice tone
  - performance_link → factual reply emphasizing the official link
  - error → clear error treatment
- Do not invent a second citation. Do not invent numbers. Do not add advisory copy in the UI chrome (e.g. “Top picks”, “Recommended for you”).

5) Input behavior
- Textarea or input for the question; Enter to send (Shift+Enter for newline if textarea).
- Disable send while a request is in-flight.
- Clear the input after a successful send (or on send — either is fine if UX is consistent).
- Trim whitespace; ignore empty submits.
- Soft client max length ~4000 chars (matches API).

6) Loading / empty / error states (minimal, clear)
- Loading: show a subtle in-chat pending indicator on the assistant side (e.g. “Looking up facts…”) while /ask is pending. Do not block the whole page with a modal.
- Network / HTTP failure: show a clear inline error in the chat or under the composer (“Couldn’t reach the assistant. Check that the API is running.”). Allow retry by sending again.
- Do not dump raw stack traces. Optional: show HTTP status in a subdued way for debugging in development only.
- After the first message, the welcome + examples can collapse/hide so the chat pane becomes the focus; keep the disclaimer banner forever. Provide a light way to see examples again only if it doesn’t clutter (e.g. small “Show examples” link) — optional.

7) Responsive
- Usable on desktop and narrow mobile widths (~360px+).
- Composer stays reachable (sticky bottom composer is preferred).
- Touch-friendly tap targets for examples and send.
- No horizontal overflow.

8) Accessibility
- Banner uses an appropriate role/landmark (e.g. role="note" or complementary).
- Chat region with aria-live="polite" for new assistant messages.
- Links keyboard-focusable; sufficient contrast.
- Labels on the input (“Ask a factual question” or similar).

═══════════════════════════════════════
EXPLICIT NON-GOALS (DO NOT BUILD)
═══════════════════════════════════════

- Thread sidebar, multi-conversation list, rename/delete threads
- Server-side message history or “continue previous chat” across reloads
- Login, KYC, portfolio, SIP calculators, charts of returns
- Performance comparison UI, “which fund is better” helpers
- Forms that ask for PAN, Aadhaar, account numbers, OTP, email, or phone
- Admin / ingest dashboards
- Dark-mode toggle unless needed for contrast; prefer a clear light editorial look
- Marketing fluff: stats strips, promo badges, floating stickers on the hero

═══════════════════════════════════════
INFORMATION ARCHITECTURE / LAYOUT
═══════════════════════════════════════

One composition, not a dashboard.

Suggested structure (single column):

┌─────────────────────────────────────────────┐
│  STICKY BANNER: Facts-only. No investment…  │
├─────────────────────────────────────────────┤
│                                             │
│  Brand / product name (hero-level)          │
│  One short welcome sentence                 │
│  Three example question actions             │
│                                             │
│  ── message list (grows) ──                 │
│  [user] …                                   │
│  [assistant] text                           │
│             Source: <link>                  │
│             Last updated from sources: …    │
│                                             │
├─────────────────────────────────────────────┤
│  [ Ask a factual question…        ] [Send]  │
└─────────────────────────────────────────────┘

First viewport should usually contain only:
- brand
- one welcome line
- three examples
- one CTA/composer
Do not pack stats, scheme grids, schedules, or secondary marketing blocks into the first viewport.

═══════════════════════════════════════
VISUAL DESIGN DIRECTION
═══════════════════════════════════════

Tone: calm, trustworthy, compliance-first fintech FAQ — editorial clarity over “AI chat toy” aesthetics.

Hard design rules:
- One composition for the first viewport (not a multi-widget dashboard).
- Brand / product name must be a hero-level signal.
- Prefer expressive, purposeful typography — avoid default Inter / Roboto / Arial / system-only stacks. Example direction: a distinctive humanist sans for UI + a restrained serif or alternate sans for the product title (load via Google Fonts or similar).
- Do not rely on a flat single-color background. Use a subtle gradient, soft paper texture, or quiet pattern that suggests calm institutional finance — not neon tech.
- No card-heavy UI. Avoid wrapping every section in bordered/shadowed cards. Cards only if they clearly aid an interaction (e.g. composer). If removing border/shadow/radius doesn’t hurt understanding, remove them.
- No detached floating badges, promo chips, or stickers overlaid on hero media.
- Avoid AI-default looks: purple-on-white / purple-indigo gradients; warm cream (#F4F1EA) + terracotta + serif broadsheet; dense newspaper columns with hairline rules; heavy glow effects; rounded-full pill clusters; multi-layer shadows; emoji decoration.
- Define CSS variables for color, type, spacing, radius.
- Prefer a clear accent (e.g. deep forest / ink / slate teal) with high-contrast text — not purple.
- Assistant vs user: differentiate with alignment and subtle background, not loud chat bubbles with drop shadows.
- Citation link should look like a real source attribution (underline / quiet link color), not a big CTA button.
- Motion: 2–3 intentional, restrained motions only (e.g. banner present, message fade/slide-in, send button press). No confetti, no perpetual shimmer spam.

Existing CSS tokens in styles.css can be evolved; replace the cream/green Phase-0 palette if needed to satisfy the design rules above while keeping readability.

═══════════════════════════════════════
COPY GUIDELINES
═══════════════════════════════════════

Welcome (suggested; you may refine for clarity, keep the meaning):
“Welcome. Ask factual questions about selected HDFC mutual fund schemes. I share verified facts with a source link — never investment advice.”

Empty input placeholder:
“Ask about expense ratio, exit load, SIP minimums…”

In-flight:
“Looking up facts…”

Generic API error:
“Something went wrong reaching the assistant. Please try again.”

Do not add UI copy that implies advice (“Best funds”, “Invest now”, “Recommended”).

Supported schemes (for welcome/help microcopy only — not a filter UI unless tiny text):
- HDFC Mid Cap Fund – Direct Growth
- HDFC Small Cap Fund – Direct Growth
- HDFC Large Cap Fund – Direct Growth
- HDFC Silver ETF FoF – Direct Growth
- HDFC Multi Cap Fund – Direct Growth

═══════════════════════════════════════
TECHNICAL IMPLEMENTATION NOTES
═══════════════════════════════════════

- Update `frontend/vite.config.js` proxy to forward `/ask` to `http://127.0.0.1:8000` (same as /health), so local dev can call `/ask` relative to the Vite origin if desired.
- Prefer relative `/ask` when using the proxy, or absolute `API_BASE + "/ask"`.
- Keep TypeScript optional; existing code is JSX. Matching JSX is fine.
- No new heavy dependencies (no Redux, no UI kit required). Plain React state + CSS is preferred.
- Semantic HTML: header/main/footer or equivalent; button for send; list or articles for messages.
- Sanitize display: render assistant `text` as text (not raw HTML). Citation URL must be http(s) before rendering as href.

═══════════════════════════════════════
ACCEPTANCE CHECKLIST (PHASE 5 EXIT)
═══════════════════════════════════════

- [ ] Welcome + 3 examples + disclaimer visible on load
- [ ] Single-session Q&A works in the browser via POST /ask
- [ ] Citations are clickable links; last-updated footer visible when API returns it
- [ ] Footer / citation also show on refusals and performance_link replies when the API includes them
- [ ] Send disabled while in-flight; loading and error states are clear
- [ ] No thread sidebar or multi-thread UI
- [ ] Usable on desktop and narrow mobile width
- [ ] Persistent banner always shows: “Facts-only. No investment advice.”

═══════════════════════════════════════
DELIVERABLES
═══════════════════════════════════════

1. Updated frontend source implementing the above (App + styles; optional small components).
2. Brief note in a short comment or README snippet only if needed for how to run UI against the API (do not create unsolicited long docs).
3. Manual walkthrough ready:
   - Factual example → answer + citation + last updated
   - Advisory question (“Should I invest…?”) → refusal UI
   - Performance question (“5-year returns…”) → performance_link UI
   - API down → error state

Implement now. Match the existing frontend folder conventions. Prefer a polished minimal product over a feature-rich chat framework.
```

---

## How to use

1. Paste the **PROMPT** block into Cursor / another agent with the `frontend/` folder in context.
2. Ensure the backend is running (`scripts/dev` or equivalent) so `/ask` and `/health` respond.
3. Verify against the Phase 5 exit checklist at the end of the prompt.
4. Optional Phase 6 polish (disable-send hardening, refusal copy consistency) can follow after this UI lands.
