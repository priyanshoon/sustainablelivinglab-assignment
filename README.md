# SkillBridge API

## Monitoring Officer Additional Access Control

### Endpoints

- `POST /auth/monitoring-token`
  - Requires a valid **standard login JWT** for a user with role `monitoring_officer`
  - Body:
    ```json
    { "key": "<api_key>" }
    ```
  - Returns a short-lived scoped token for monitoring read access

- `GET /monitoring/attendance`
  - Requires the **scoped monitoring token** (not a standard login token)
  - Rejects with `401` when token is missing, expired, wrong type/scope, or wrong role

### Token Payload Structures

#### 1) Standard login token (`/auth/login`, `/auth/signup`)

```json
{
  "token_use": "login",
  "user_id": 123,
  "role": "student | trainer | institution | programme_manager | monitoring_officer",
  "iat": 1714620000,
  "exp": 1714706400
}
```

#### 2) Monitoring scoped token (`/auth/monitoring-token`)

```json
{
  "token_use": "monitoring_readonly",
  "scope": "monitoring:read",
  "user_id": 456,
  "role": "monitoring_officer",
  "iat": 1714620000,
  "exp": 1714623600
}
```

## Environment Variables

Use `.env` for local testing:

```env
MONITORING_API_KEY=monitoring-local-test-key
MONITORING_TOKEN_EXPIRE_MINUTES=60
```

## Token Rotation / Revocation Strategy (Production)

With more production hardening, token management should include:

1. **Signing key rotation with key IDs (`kid`)**
   - Issue tokens with a `kid` header and keep multiple active keys during rotation.
   - Rotate keys on a schedule and retire old keys after a grace period.

2. **Revocation list / token versioning**
   - Add `jti` (token id) and maintain a denylist for revoked tokens.
   - Alternatively store a per-user `token_version`; incrementing it invalidates all old tokens for that user.

3. **API key rotation**
   - Store hashed API keys in a secure secret store.
   - Support overlapping active keys so clients can roll without downtime.

## Known Security Gap in Current Implementation

Current issue: the monitoring API key is static and stored directly in local `.env`, and token revocation is not implemented (tokens remain valid until `exp`).

Fix with more time:

- Move secrets to a secret manager (AWS Secrets Manager / Vault / GCP Secret Manager).
- Store only hashed API keys, not plaintext.
- Add `jti` + denylist and/or token version checks to support immediate revocation.
