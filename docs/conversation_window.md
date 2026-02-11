# Conversation Window (24h)

Rules enforced by the runtime:

- A conversation window is opened by **inbound user messages** only.
- `window_expires_at = last_inbound_at + 24h`.
- Outbound messages do **not** extend the window.
- When sending:
  - If `now <= window_expires_at`, free-form messages are allowed.
  - If `now > window_expires_at`, only template messages are allowed.

Errors:
- `WindowClosedError` is raised for non-template outbound messages outside the window.
- API maps this to HTTP 409/422.
