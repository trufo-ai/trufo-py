# trufo-py

Python SDK for the Trufo Provenance Platform — C2PA Content Credentials, Pawprint invisible watermarking, and Trufo Certificate Authority (TCA) services (certificates, RFC 3161 timestamping, and OCSP).

## Key facts for AI assistants

- **Current version:** see `pyproject.toml` (`version = "X.Y.Z"`).
- **Test host first:** Use `https://test.api.trufo.ai` (`TRUFO_API_URL_TEST`) with `-test` API keys (`c2pa-sign-test`, `watermark-test`, `content-recover-test`) during development. It needs no Organization Validation (OV) or paid plan, and outputs carry a test certificate. Production signing (`api.trufo.ai`, `eu.api.trufo.ai`) is metered and retries are not deduplicated (see `docs/topics/error-handling.md`).
- **Two credential models:**
  - **Data plane (`X-API-Key`):** signing, watermarking, recovery, and TSA (`load_api_key()`).
  - **Control plane & certificate management (`Authorization: Bearer`):** MFA-verified session from `trufo login --device` (`load_session()`), **except** `POST /ra/c2pa/csr-jwt`, which authenticates with an instance-key `client_assertion` JWS, and product list and details, instance and credential management, and OV, PV, and BPV status, which also accept a `gproduct-admin` API key (`docs/guides/5-c2pa-certificates.md`, "Automation").
- **Human-only actions in `app.trufo.ai`:** account registration and MFA setup, switching active organization (then re-run `trufo login`), accepting legal agreements (*Trufo Library License*, *Created Assertion Acknowledgement*), final submission of OV / BPV / PV (drafts and document uploads can be prepared via API), and approving `trufo login --device`. Stop and report required human actions on `403 MFARequired`, `403 MissingOrganizationValidation`, `403 NoEligiblePlan`, or missing-agreement `403`s instead of retrying.
- **Local-engine extras:** Require **Linux x86_64 or arm64 (glibc 2.28+) + CPython 3.10–3.15** (`trufo-provenance` Linux wheels, `manylinux_2_28`). The base `trufo` package is pure Python (3.10+, any platform). Two tiers: `local-sign-only` (C2PA signing in Local mode, no watermark engine, no torch) and `local-full` (adds `trufo-pawprint` + torch for local watermark embedding; **requires Python 3.12+**); `provenance` is the legacy alias of `local-sign-only`. Installing either needs an `sdk-download` key configured against `packages.trufo.ai`; signing needs `libmagic`, and `ffprobe` / `FFmpeg` for audio or video. See `docs/topics/signing-local-python.md`.
- **Docker image (`ghcr.io/trufo-ai/trufo-local`):** Runs C2PA Signing in Local mode as an HTTP service (`POST /c2pa/sign` by file path, plus `GET /health`). Two images: signing-only (`2.4`) and full (`2.4-full`, adds CPU watermark embedding); neither serves `/bind/*` or `/content/*`. The `sdk-download` key goes in `.env` (`TRUFO_SDK_DOWNLOAD_API_KEY`); the `c2pa-sign-*` key is sent per request and never stored. Source in `trufo-local/`; see `docs/topics/signing-local-docker.md`.
- **Watermarking:** Off by default; a `["watermark", {...}]` action requests it, with `effort_policy` (`require` / `require_if_supported` / `best_effort`; `WatermarkEffort`; deprecated alias `effort`), `wid_allocation_mode` (`per_embed` / `per_ai_system`; `WatermarkIDAllocationMode`; deprecated alias `mode` until `2027-01-31T23:59:00+00:00`), and `wm_strength` (`default` / `light`; `WatermarkStrength`). Format policy: see `docs/reference/media-formats.md`; do not duplicate its tables.
- **Media actions:** `resize`, `crop`, `trim`, `transcode`, and `repackage` run in order and are no-ops when the input already matches. Parameters: `docs/reference/actions-and-assertions.md`; format support: `docs/reference/media-formats.md`.
- **Routes:** **Managed Signing** (Cloud `sign_c2pa_cloud` / Local `sign_c2pa_local`) and **Standalone Watermarking** for in-house signers (`bind_watermark` → `bind_commit`, or `bind_reserve` → `watermark_media` → `bind_commit`). Production bind needs `watermark-prod`, a C2PA Signing or Watermark API plan, and active OV; `_test` variants use `test.api.trufo.ai` with `watermark-test`.
- **Content records:** Every production sign or bind creates a content record (`get_content`, `list_content`, `set_content_status`). Production hosts only; no plan required.
- **Test host routing:** `test.api.trufo.ai` serves signing, watermarking, recovery, and the certificate Test Flow (`request_c2pa_cert_test`), not registries (`/ai-system/*`, `/c2pa/software-agent/*`) or sign-in/refresh (`/account/*`). Production hosts refuse test keys in Local mode and upload links (`410`); legacy `/test/c2pa/sign` returns `410`.

## Documentation map

### Guides (end-to-end setup)

| Guide | File |
| --- | --- |
| 1. Choose Your Path to C2PA Implementation | `docs/guides/1-choose-your-path.md` |
| 2. Trufo Account Setup | `docs/guides/2-trufo-account-setup.md` |
| 3. Managed Signing Setup | `docs/guides/3-managed-signing-setup.md` |
| 4. AI Labeling and Compliance | `docs/guides/4-ai-labeling-compliance.md` |
| 5. C2PA Certificates | `docs/guides/5-c2pa-certificates.md` |
| 6. Timestamps and OCSP | `docs/guides/6-timestamps-and-ocsp.md` |
| 7. CAWG Identity | `docs/guides/7-cawg-identity.md` |
| 8. Watermarking with Pawprint | `docs/guides/8-watermarking-with-pawprint.md` |

### Topics (by technical capability, with runnable companion scripts)

| Topic | File |
| --- | --- |
| Setup and credentials | `docs/topics/setup.md` (`setup.py`) |
| Cloud signing | `docs/topics/signing-cloud.md` (`signing_cloud.py`) |
| Local signing (Python SDK) | `docs/topics/signing-local-python.md` |
| Local signing (Docker) | `docs/topics/signing-local-docker.md` |
| Storage options and privacy | `docs/topics/storage-options.md` |
| C2PA manifests, actions, and assertions | `docs/topics/c2pa-manifests.md` |
| AI labeling | `docs/topics/ai-labeling.md` (`ai_labeling.py`) |
| CAWG identity and metadata | `docs/topics/cawg-identity.md` (`cawg_identity.py`) |
| Ingredients and redaction | `docs/topics/ingredients-and-redaction.md` (`ingredients.py`) |
| Watermarking and recovery | `docs/topics/watermarking.md` (`watermarking.py`) |
| Certificates | `docs/topics/certificates.md` (`certificates.py`) |
| Assurance Level 2 evidence | `docs/topics/level-2-evidence.md` |
| Timestamping and OCSP | `docs/topics/timestamping.md` |
| Verification | `docs/topics/verification.md` |
| Error handling, warnings, and retries | `docs/topics/error-handling.md` |

### Reference (normative specifications)

| Spec | File |
| --- | --- |
| Platform API (auth, scopes, regions, errors) | `docs/reference/platform-api.md` |
| Account, organization, and billing API | `docs/reference/account-and-org-api.md` |
| Signing API | `docs/reference/signing-api.md` |
| Actions and assertions | `docs/reference/actions-and-assertions.md` |
| Watermarking and content API | `docs/reference/watermarking-api.md` |
| Certificates, TSA, and OCSP API | `docs/reference/certificates-api.md` |
| Media format support | `docs/reference/media-formats.md` |
| CLI reference | `docs/reference/cli.md` |
| Deprecations | `docs/reference/deprecations.md` |
| Changelog & contribution policy | `CHANGELOG.md`, `CONTRIBUTING.md` |

## Signing modes

| Mode | Function | Requires local engine extra | Media sent to server |
| --- | --- | --- | --- |
| Cloud | `sign_c2pa_cloud`, `sign_c2pa_cloud_test` | No | Yes |
| Local, Python SDK | `sign_c2pa_local`, `sign_c2pa_local_test` | Yes (`trufo[local-sign-only]`; `trufo[local-full]` for watermarking, Python 3.12+) | No |
| Local, Docker image | `POST /c2pa/sign` on `trufo-local` | No (container downloads the engine; `2.4-full` for watermarking) | No |
