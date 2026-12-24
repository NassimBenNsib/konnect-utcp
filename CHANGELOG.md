# Changelog

## Unreleased

### Added

- `konnect.utcp.json`, a UTCP 1.x manual for the Konnect API v2 with two tools: `create_payment` (`POST /payments/init-payment`) and `get_payment` (`GET /payments/{payment_id}`).
- JSON Schema inputs for every documented Konnect field, with amounts in minor units, the three currencies and the payment methods. Deprecated fields are left out, and webhooks must use HTTPS.
- Sandbox and production through the `konnect_BASE_URL` variable, and the API key through `konnect_API_KEY`.
- `examples/python/konnect_guard.py`, which validates tool arguments against the manual and refuses a wallet or webhook that is not yours. UTCP clients do not check arguments themselves.
- `examples/typescript/hide-secrets.mjs`, which keeps the API key out of the console: `@utcp/http` prints request headers when a call fails.
- Python and TypeScript examples, and tests that run both UTCP clients against a fake Konnect API.
