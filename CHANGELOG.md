# Changelog

## Unreleased

### Added

- `konnect.utcp.json`, a UTCP 1.x manual for the Konnect API v2 with two tools: `create_payment` (`POST /payments/init-payment`) and `get_payment` (`GET /payments/{payment_id}`).
- JSON Schema inputs for every documented Konnect field, with amounts in minor units, the three currencies and the payment methods. Deprecated fields are rejected.
- Sandbox and production through the `konnect_BASE_URL` variable, and the API key through `konnect_API_KEY`.
- Python and TypeScript examples, and tests that run both UTCP clients against a fake Konnect API.
