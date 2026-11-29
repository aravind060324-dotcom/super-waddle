# Shared API response schema

Canonical assistant payload (architecture §11). Implemented in `backend/app/schemas/response.py`.

## `ResponsePayload`

| Field | Type | Notes |
|-------|------|--------|
| `thread_id` | string | Conversation id |
| `type` | enum | `answer` \| `refusal` \| `performance_link` \| `privacy_refusal` \| `error` |
| `text` | string | ≤3 sentences for normal answers/refusals |
| `citation` | object \| null | `{ "url": string, "label": string }` — exactly one URL when present |
| `last_updated` | string \| null | `YYYY-MM-DD` or `unknown` |
| `disclaimer` | string | Default: `Facts-only. No investment advice.` |

## `GET /health`

```json
{
  "status": "ok | degraded",
  "app": "Mutual Fund FAQ Assistant",
  "version": "0.1.0",
  "env": "development",
  "services": {
    "api": "ok",
    "llm": "configured | not_configured",
    "index": "ready | empty | missing"
  }
}
```
