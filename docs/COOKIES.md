# Cookie Policy

Nexus Data uses **no analytics/tracking cookies**. No third-party advertising.

## Cookies used

| Name | Purpose | HttpOnly | Notes |
|------|---------|----------|-------|
| `nexus_token` | Auth session (JWT) | **Yes** | `Secure` in production, `SameSite=Lax`. Cleared on logout; token revoked server-side. |
| `nexus_csrf` | CSRF double-submit | No | Read by frontend to send `X-CSRF-Token`. Not sensitive. `SameSite=Lax`. |

Names configurable (`COOKIE_NAME`, `CSRF_COOKIE_NAME`). No persistent analytics. `sessionStorage`
holds a non-sensitive cached user profile (not a token).

## Consent

Essential authentication/CSRF cookies only; no consent banner required for essential cookies.
If you add analytics, add a consent mechanism.
