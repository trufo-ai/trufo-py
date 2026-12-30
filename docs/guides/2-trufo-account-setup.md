# 2. Trufo Account Setup

Set up the account, organization, Organization Validation (OV), billing, API keys, and CLI sign-in that the other guides depend on.

| Environment | Required steps |
| --- | --- |
| **Test host** (`test.api.trufo.ai`) | Steps 1, 2, and 5 |
| **Production** (`api.trufo.ai` / `eu.api.trufo.ai`) | Steps 1–5 *(add Step 6 for CLI/agent automation, validation drafts, or certificate management)* |

Most steps can be completed in [app.trufo.ai](https://app.trufo.ai) or through the [Account, Organization, and Billing API](../reference/account-and-org-api.md) with a signed-in session (Step 6).

---

## 1. Register and Enable MFA

1. Register at [app.trufo.ai/register](https://app.trufo.ai/register), verify your email address, and create or join an organization (Step 2).
2. Enable MFA (passkey or authenticator app) at [app.trufo.ai/settings/user](https://app.trufo.ai/settings/user).

MFA is required for API key management, most billing changes, member and organization administration, validation drafts, and certificate endpoints. Without an MFA-verified session these return `403 MFARequired`.

---

## 2. Set Up the Organization

After verifying your email, you land on a single onboarding form in [app.trufo.ai](https://app.trufo.ai) where you can either accept a pending invitation or create a new organization (organization/team or personal/solo).

An organization (`org_...`) holds members, API keys, OV, products, certificates, agreements, and billing. API keys belong to the organization, not to the person who created them. Keep at least one `admin` in addition to the `owner` so revocations, key rotation, and administration are not blocked by one person's absence.

- **Processing region:** New organizations start with the **Global** default processing region for **dashboard workflows only** (changeable later in Organization Settings). API calls are never auto-routed by this setting — the host you call (`https://api.trufo.ai` vs. `https://eu.api.trufo.ai`) always determines where Cloud-mode media is processed.
- **Invitations, roles, and multi-brand groups:** Most teams use a single standalone organization. See [Advanced Organization Management](#advanced-organization-management) below for roles, switching organizations via invitations, and multi-entity organization groups.

---

## 3. Start Organization Validation Early

OV confirms your organization's legal identity. It is required for production signing, standalone watermark binding, and production certificates (`403 MissingOrganizationValidation` or `403 OVNotActive` until active). Once active, your validated legal name appears in the automatic `ai.trufo.identity` assertion and in production certificate subjects.

Review typically takes 2–5 business days, so submit OV while you build on the test host:

1. Open [app.trufo.ai/settings/org/ov](https://app.trufo.ai/settings/org/ov) as an owner or admin.
2. Name an authorized representative who can sign the agreements. If that is someone else, Trufo emails them a signing link valid for 7 days (`POST /org/ov/rep-signing/resend` issues a new one).
3. Provide a publicly listed company phone number; Trufo confirms the request by calling it.
4. Submit in the dashboard.

Supporting documents can be uploaded ahead of time with `POST /org/ov/upload` (`multipart/form-data`, max 50 MB), and progress can be read with `POST /org/ov/status` (`status`, `ov_active`, `validated_expires_at`). See [Organization Validation (OV) status and uploads](../reference/account-and-org-api.md#organization-validation-ov-status-and-uploads).

### Agreements

An owner or admin accepts these once per organization at [Organization Settings → Agreements](https://app.trufo.ai/settings/org#agreements):

- **Trufo Library License:** required before creating `sdk-download` keys, which install the Local mode engine (Python extras and Docker image).
- **Created Assertion Acknowledgement:** required before registering a first-party AI system, one your organization operates and whose outputs Trufo records as created by it (`c2pa_first_party_attestable: true`).

---

## 4. Add Billing and Plans

Add a payment method or credits in the dashboard, then subscribe to the plans you need. In an organization group, do this on the management organization.

| Plan (`tp`) | Enables |
| --- | --- |
| `c2pa_signing_api` | Production Managed Signing (**Starter**, Cloud and Local) with `c2pa-sign-prod`; also covers standalone watermark binding and recovery |
| `c2pa_signing_api_branded` | Everything in `c2pa_signing_api`, plus Managed Signing (**Branded**) with a Branded Generator Product (see [3. Managed Signing Setup](3-managed-signing-setup.md#4-branded-product-validation-bpv)) |
| `watermark_api` | Standalone watermark binding and recovery (`watermark-prod`, `content-recover-prod`) |
| `c2pa_custom_domain` | Domain Validation for custom assertion labels, redaction reasons, and action names |
| `c2pa_cert_lv1_backend`, `c2pa_cert_lv1_distributed`, `c2pa_cert_lv1_edge` | Assurance Level 1 certificates for an in-house Generator Product, by where signing runs (see [5. C2PA Certificates](5-c2pa-certificates.md)) |
| `c2pa_cert_lv2` | Assurance Level 2 certificates for an in-house Generator Product (see [Assurance Level 2](5-c2pa-certificates.md#5-assurance-level-2)) |
| `c2pa_tsa_api` | RFC 3161 timestamping (`tsa` key; see [6. Timestamps and OCSP](6-timestamps-and-ocsp.md)) |
| `cawg_cert_organization` | Your organization's CAWG certificate, for `cawg.identity` assertions in Managed Signing or in an in-house signer (see [7. CAWG Identity](7-cawg-identity.md)) |

An organization can hold at most one of `c2pa_signing_api`, `c2pa_signing_api_branded`, and `watermark_api`; self-serve checkout of a second returns `409`. To switch between them, contact [support@trufo.ai](mailto:support@trufo.ai).

Subscriptions, usage, and credit balance can be read with `POST /billing/subscriptions`, `POST /billing/usage`, and `POST /billing/credits/balance`. See [Billing, Plans, and Usage](../reference/account-and-org-api.md#billing-plans-and-usage).

---

## 5. Create API Keys

Trufo uses two credential models:

- **Data plane (`X-API-Key`):** signing, watermarking, recovery, and RFC 3161 timestamping (`c2pa-sign-*`, `watermark-*`, `content-recover-*`, `tsa`).
- **Control plane (`Authorization: Bearer` via `trufo login`):** account, organization, billing, validation drafts, and certificate management (Step 6) — except `POST /ra/c2pa/csr-jwt`, which uses an instance-key `client_assertion` JWS. A `gproduct-admin` key can stand in for the session on product list and info, instance and credential management, and PV, BPV, and OV status.

An MFA-verified owner or admin creates keys at [Organization Settings → API Access](https://app.trufo.ai/settings/org#api-access) or with `POST /apikey/create` (`scope`, `label`, optional `duration_days` from 1 to 390). The full key, formatted `{scope}:{key}`, is shown once.

| Scope | Used for | Requires |
| --- | --- | --- |
| `trufo-api` | CLI and agent sign-in (`trufo login`) | — |
| `c2pa-sign-test` / `c2pa-sign-prod` | C2PA signing on the test host / production hosts; AI system and software agent registration | Production: a C2PA Signing plan |
| `watermark-test` / `watermark-prod` | Standalone watermark binding | Production: C2PA Signing or Watermark API plan |
| `content-recover-test` / `content-recover-prod` | Watermark recovery | Production: C2PA Signing or Watermark API plan |
| `tsa` | RFC 3161 timestamping | C2PA TSA plan |
| `gproduct-admin` | Generator product instances and their credentials, and product, PV, BPV, and OV status, for automation without an MFA sign-in ([Automation](5-c2pa-certificates.md#automation)) | — |
| `sdk-download` | Installing the Local mode engine (Python extras and Docker image) | C2PA Signing or Watermark API plan, or test SDK access from [support@trufo.ai](mailto:support@trufo.ai); plus the *Trufo Library License* |

[Platform API — API Keys](../reference/platform-api.md#api-keys) lists the exact endpoints each scope grants.

- Keys expire after at most **390 days**. To rotate, create the replacement, deploy it, then revoke the old key. Revocation propagates within one hour.
- Store keys in environment variables or a secret manager. `load_api_key()` reads `TRUFO_<SCOPE>_API_KEY` variables (`TRUFO_API_KEY` for `trufo-api`) first, then `~/.trufo/credentials/`; `sdk-download` is configured separately for `pip` (`~/.netrc`) or Docker (`TRUFO_SDK_DOWNLOAD_API_KEY`). See [Setup and Credentials](../topics/setup.md#storing-api-keys). Send a `gproduct-admin` key directly in the `X-API-Key` header; `load_api_key()` and `trufo set-api-key` do not handle this scope.

---

## 6. Sign In From the CLI and Agents

Install the SDK and store your `trufo-api` key:

```bash
pip install trufo
trufo set-api-key trufo-api <your-trufo-api-key>   # or export TRUFO_API_KEY
```

Sign in:

```bash
trufo login           # opens a browser on this machine; falls back to the device flow
trufo login --device  # device flow for SSH, containers, and headless hosts
```

With `--device`, the CLI prints a URL and a code. Open the URL in any browser signed in to [app.trufo.ai](https://app.trufo.ai) with MFA, check the code, and approve. The session is saved to `~/.trufo/session`.

Use the saved session in Python:

```python
from trufo.util.credentials import load_session

session = load_session()  # refreshes on 401 and saves the new token pair
org = session.make_request("/org/info", {})
print(org["oid"], org["name"])
```

- **Token lifetimes & concurrency:** access tokens last about 2 hours; refresh tokens last 7 days and rotate on every use (single-use), so a session stays active while used at least weekly. `load_session()` persists rotated tokens automatically; because refresh tokens are single-use, give each parallel worker its own session (`trufo login` per worker) or serialize refreshes (see [Error Handling](../topics/error-handling.md#retry-policy-by-http-status)).
- **`make_request()`** sends `POST` with a JSON body. For the `GET` draft endpoints and `multipart/form-data` uploads, use any HTTP client with `Authorization: Bearer <session.access_token>`.
- **Organization binding:** each session is bound to one organization. Switching the active organization in [app.trufo.ai](https://app.trufo.ai) updates the dashboard session only; existing `trufo login` tokens stay bound to their original organization (even after refresh), so run `trufo login` again after switching.

### Session hosts

`load_session()` targets `https://api.trufo.ai` by default; set `session.base_api_url` to use another host. `test.api.trufo.ai` does not serve sign-in or token refresh, so a `TrufoSession` that targets it signs in and refreshes on `api.trufo.ai`. See [Setup and Credentials — Hosts](../topics/setup.md#hosts) and [Platform API — Regions](../reference/platform-api.md#regions).

---

## Advanced Organization Management

### Roles

| Role | Can do |
| --- | --- |
| `owner` | Everything an admin can do, plus change roles, transfer ownership, create an organization group, and delete the organization |
| `admin` | Manage members (other than admins) and invitations, API keys, billing, validation drafts and uploads, products, instances, and certificates |
| `member` | View members, activity, agreements, OV status, products, certificates, plans, and usage |

An organization has only one `owner`. Promoting another member to `owner` transfers ownership and demotes the prior owner to `admin`. Only the owner can change roles or create an organization group, and an `admin` cannot remove other admins.

### Changing organizations via invitations

Pending invitations addressed to your email appear on your Home page in [app.trufo.ai](https://app.trufo.ai), where you can accept, dismiss, or report them:

- **Non-owner members** of a standalone organization can accept an invitation to join another organization directly.
- **Sole owners** of a standalone organization must cancel any ongoing billing items (and have no other remaining members) before leaving to join another standalone organization.
- **Organization groups** are isolated: accepting an invitation to another organization within your group adds it without removing your existing group memberships, and organizations outside the group cannot invite accounts that belong to a group.

### Standalone organization or organization group

Most companies need one **standalone organization**. Use an **organization group** when separate legal entities or business units each need their own OV, API keys, and signing identity under central billing.

```text
Management organization     Billing and plans for the whole group
├── Sub-organization A      Members, API keys, OV, products, signing records
└── Sub-organization B      Members, API keys, OV, products, signing records
```

- **Creating a group** (dashboard, or `POST /org/group/create` as the MFA-verified owner of a standalone organization) is a permanent conversion. The existing organization becomes the first sub-organization and keeps its ID, members, keys, and history.
- **The management organization owns billing.** Its plans apply to every sub-organization; if a plan ends there, it ends for the whole group.
- **Working organizations** (standalone organizations and sub-organizations) own API keys, OV, products, and signing records. A management organization cannot hold API keys (`403 WorkingOrgRequired`).

See [Organization Groups and Sub-Organizations](../reference/account-and-org-api.md#organization-groups-and-sub-organizations) for the endpoints.

---

## Next Steps

- Sign assets through Trufo (Cloud or Local): [3. Managed Signing Setup](3-managed-signing-setup.md)
- Label AI-generated or AI-edited media: [4. AI Labeling and Compliance](4-ai-labeling-compliance.md)
- Enroll C2PA certificates for an in-house Generator Product: [5. C2PA Certificates](5-c2pa-certificates.md)
- Add RFC 3161 timestamps and OCSP stapling: [6. Timestamps and OCSP](6-timestamps-and-ocsp.md)
- Attach CAWG organization identities: [7. CAWG Identity](7-cawg-identity.md)
- Add Pawprint invisible watermarks: [8. Watermarking with Pawprint](8-watermarking-with-pawprint.md)

## Reference

- Install, credentials, and hosts: [Setup and Credentials](../topics/setup.md)
- Account, organization, API key, and billing endpoints: [Account, Organization, and Billing API](../reference/account-and-org-api.md)
- Auth, scopes, regions, and error envelope: [Platform API](../reference/platform-api.md)
- CLI commands: [CLI Reference](../reference/cli.md)
