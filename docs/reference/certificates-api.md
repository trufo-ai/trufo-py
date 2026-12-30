# Certificates, TSA, and OCSP API Reference

Normative specification for Trufo Certificate Authority (EST), OCSP responder (RFC 6960), Timestamp Authority (RFC 3161), and Registration Authority (RA) endpoints.

- **Certificate Authority (EST):** `https://ca.trufo.ai` (test: `https://test.ca.trufo.ai`)
- **OCSP Responder:** `https://ocsp.trufo.ai` (test: `https://test.ocsp.trufo.ai`)
- **Timestamp Authority (TSA):** `https://tsa.trufo.ai` (test: `https://test.tsa.trufo.ai`)
- **Registration Authority (RA):** `https://api.trufo.ai` / `https://eu.api.trufo.ai` (test: `https://test.api.trufo.ai`)

CA, OCSP, and TSA are standards-based services with their own auth headers (HTTP Basic with CSR JWT, unauthenticated OCSP, `X-API-Key` for TSA). RA endpoints live on the Trufo API and follow [Platform API](platform-api.md) conventions.

---

## Certificate Types and Accepted Keys

| Leaf type | Purpose | Max validity | Notes |
| --- | --- | --- | --- |
| `c2pa-l1` | Production C2PA claim signing, Assurance Level 1 | 366 days | Also on `test.ca.trufo.ai` (Test Flow) |
| `c2pa-l2` | Production C2PA claim signing, Assurance Level 2 (hardware-backed keys) | 90 days | Issued for a registered [version](#versions-gproductversion) of the product, on [attestation evidence](#assurance-level-2-evidence). Also on `test.ca.trufo.ai` (Test Flow). Same issuing CA (`/c2pa-ca.crt`) and OCSP path (`/c2pa`) as `c2pa-l1` |
| `cawg-interim` | Production CAWG identity signing | 366 days | Organization-level |
| `c2pa-l1-test` | Dummy C2PA L1 certificate (conformance drafts) | 366 days | Enrolled on `ca.trufo.ai` (not `test.ca.trufo.ai`); chains to TCA Test Root CA; no account required |
| `cawg-interim-test` | Dummy CAWG identity certificate | 366 days | Enrolled on `ca.trufo.ai`; chains to TCA Test Root CA via the TCA Test CAWG Interim Issuing CA; no account required |
| `c2pa-l2-test` | Disabled | — | Returns `401 LeafTypeDisabled` on `ca.trufo.ai` |

- **CSR public keys:** Use **EC P-384** (recommended) or **EC P-256**. RSA, Ed25519, and P-521 return `400 KeyTypeNotAllowed`.
- **Enrollment flow:** `Instance credential (client_assertion JWS)` → `POST /ra/c2pa/csr-jwt` → `csr_jwt` (300s lifetime, single-use) → `POST /.well-known/est/{leaf_type}/simpleenroll` with PKCS#10 CSR (`c2pa-l2`: and attestation evidence) → PKCS#7 chain (leaf + issuing CA chain, root omitted).

---

## Certificate Authority (EST — RFC 7030)

### `GET /.well-known/est/{leaf_type}/cacerts`

Returns the CA certificate chain for `{leaf_type}`: on `ca.trufo.ai`, `c2pa-l1`, `c2pa-l2`, `cawg-interim`, `ctsa`, or the dummy `-test` equivalents; on `test.ca.trufo.ai`, `c2pa-l1` and `c2pa-l2` only (every other leaf type returns `404 UnknownLeafType`).

- **Auth:** None.
- **Response (200):** `Content-Type: application/pkcs7-mime; smime-type=certs-only` — base64-encoded DER PKCS#7 containing the issuing CA and the root CA (an unordered set; see [wire notes](#wire-notes-for-rust-go-and-c-clients)).
- **Errors:** `404 UnknownLeafType`.

### `POST /.well-known/est/{leaf_type}/simpleenroll`

Submit a PKCS#10 CSR and receive an issued certificate chain.

- **Auth:** HTTP Basic with empty username and the CSR JWT as password: `Authorization: Basic base64(":" + csr_jwt)`.
- **Headers:** `Content-Type: application/pkcs10` (`c2pa-l2`: `application/json`).
- **Body:** Base64-encoded DER PKCS#10 CSR (no PEM headers). The CSR subject DN is ignored; the CA builds the subject strictly from the CSR JWT's `distinguished_name` (and prepends `[TESTING] ` for dummy leaf types and all `test.ca.trufo.ai` certificates). `c2pa-l2`: `{"csr": "<the same base64>", "evidence": {...}}`, see [Assurance Level 2 evidence](#assurance-level-2-evidence).
- **Response (200):** `Content-Type: application/pkcs7-mime; smime-type=certs-only` — base64-encoded DER PKCS#7 containing the issued leaf certificate and its issuing CA chain (**root CA is not included**; fetch from `cacerts` if needed). Order the certificates yourself (see [wire notes](#wire-notes-for-rust-go-and-c-clients)).
- **Errors** (`detail` is one of these codes, a colon and an explanation):
  - `400`: `InvalidContentType`, `InvalidCSR`, `InvalidCSRSignature`, `KeyTypeNotAllowed`; `c2pa-l2`: `InvalidEvidence`
  - `401`: `MissingAuth`, `MalformedJWT`, `JWTExpired`, `InvalidSignature`, `InvalidAudience`, `MissingClaim`, `JWTDecodeError`, `UnknownLeafType`, `LeafTypeDisabled`, `LeafTypeMismatch`, `JTIAlreadyUsed`, `InvalidDistinguishedName`, `InvalidValidityDays`, `ValidityExceedsMax`, `InvalidRecordId`, `InvalidInstanceId`, `InvalidAttestation`, `InvalidIssuer`, `InvalidIat`
  - `403` (`c2pa-l2`): `EvidenceRejected: <the check that failed>`, `KMSKeyUnreadable`, `VersionNotActive`
  - `404`: `UnknownLeafType`
  - `409`: `PublicKeyAlreadyUsed` (generate a fresh leaf key pair)
  - `503` (`c2pa-l2`): `UpstreamUnavailable`, AWS or Google could not be reached; try again
- A refused enrollment does not use up the CSR JWT, which works until it expires.

### CSR JWT Format (HS256, 300s lifetime)

Minted by Trufo's RA for production and Test Flow. For **dummy enrollment** (`c2pa-l1-test`, `cawg-interim-test`) with no account, sign your own HS256 JWT with secret `hello-trufo` and `sub: "test-account"`, and enroll at `https://ca.trufo.ai/.well-known/est/{leaf_type}/simpleenroll` — `test.ca.trufo.ai` serves the Test Flow only. JTI replay prevention is skipped; dummy certs are issued by the TCA Test issuing CAs (root: TCA Test Root CA, the same root served at `https://test.ca.trufo.ai/root-ca.crt`), are not listed or revocable, and have no OCSP status to staple.

| Claim | Type | Required | Description |
| --- | --- | --- | --- |
| `iss` | string | Yes | `"trufo"` |
| `sub` | string | Yes | Subscriber organization ID (or `"test-account"` for dummy) |
| `aud` | string | Yes | `"tca-est"` |
| `jti` | string | Yes | Unique token ID (single-use except dummy leaf types) |
| `iat`, `exp` | integer | Yes | Issued-at and expiry (Unix seconds) |
| `leaf_type` | string | Yes | Must match endpoint path segment |
| `distinguished_name` | object | Yes | `{"C": "US", "O": "...", "CN": "...", "ST"?: "...", "L"?: "...", "OU"?: "..."}` |
| `validity_days` | integer | No | `1` to leaf-type max; omitted uses max |
| `record_id` | string | C2PA only | Product record UUID (36-char format) |
| `attestation` | object | `c2pa-l2` only | `method`, `challenge`, and `version_id`, set by the RA |
| `instance_id` | string | C2PA only | Generator product instance ID; the part after the last `_` (e.g. the UUID in `gpi_<uuid>`) must be a 36-character UUID (`401 InvalidInstanceId`) |

### CA Certificate Downloads

Unauthenticated `GET` endpoints returning single DER certificates (`application/pkix-cert`):

| Path | Production (`ca.trufo.ai`) | Test (`test.ca.trufo.ai`) |
| --- | --- | --- |
| `/root-ca.crt` | Trufo C2PA Root CA (trust anchor) | TCA Test Root CA |
| `/c2pa-ca.crt` | C2PA Claim Signing CA | TCA Test C2PA Issuing CA |
| `/ctsa-ca.crt` | C2PA Timestamping CA | — |
| `/temp-cawg-ca.crt` | Interim CAWG Identity CA | — |

---

## OCSP Responder (RFC 6960)

Unauthenticated revocation status at `https://ocsp.trufo.ai` (`https://test.ocsp.trufo.ai` for test certs). Covers Trufo CA-issued certificates only.

- **Endpoints:** `POST /` (DER `OCSPRequest` body, `Content-Type: application/ocsp-request`), `GET /{base64_or_base64url_request}`, plus optional issuer-pinned variants `POST`/`GET` on `/c2pa`, `/cawg`, `/ctsa`, and `/root` (status of Trufo's intermediate CAs, issued by `/root-ca.crt`). `test.ocsp.trufo.ai` answers for the Test Flow C2PA issuing CA (`/c2pa`) only.
- **Issuer mapping:** `c2pa-l1` and `c2pa-l2` leaves are both issued by the C2PA Claim Signing CA (`/c2pa-ca.crt`) and answered on `/c2pa`; `cawg-interim` on `/cawg` (`/temp-cawg-ca.crt`); `ctsa` on `/ctsa` (`/ctsa-ca.crt`). Build requests against the certificate's **direct issuing CA**, not the root.
- **Response (200):** `Content-Type: application/ocsp-response` — status `GOOD`, `REVOKED` (with `revocationTime` and optional reason), `UNKNOWN`, `UNAUTHORIZED`, or `TRY_LATER`. Malformed requests return `400` plain text.
- **Signing key:** `/`, `/c2pa`, `/cawg`, and `/ctsa` use Trufo's default, currently P-256 and moving to P-384. Add `/p384` or `/p256` (for example `/p384` or `/c2pa/p384`) to select one explicitly. `/root` uses P-384.
- **Validity, caching & nonces:** Each signed response is valid for **7 days** (`thisUpdate` to `nextUpdate`) so it can be stapled; responses are cached and shared, and request nonces are not echoed.
- **Revocation propagation:** The responder refreshes its cached responses against CA revocation state roughly **every 60 seconds**, so a revocation appears in newly fetched responses within about a minute. Responses fetched before the revocation stay valid until their own `nextUpdate`.

---

## Timestamp Authority (RFC 3161)

### `POST https://tsa.trufo.ai/` (or dedicated `https://{host}.tsa.trufo.ai/`)

- **Auth:** `X-API-Key: tsa:<key>`.
- **Headers:** `Content-Type: application/timestamp-query`.
- **Body:** DER `TimeStampReq`, max **1,024 bytes**.
- **Signing key:** `POST /` uses Trufo's default, currently P-256 and moving to P-384. `POST /p384` and `POST /p256` select one explicitly.
- **Response (200):** `Content-Type: application/timestamp-reply` — DER `TimeStampResp` (RFC 3161 v2 with `signingCertificateV2`). Accepted digest algorithms: **SHA-256**, **SHA-384**, **SHA-512**. Malformed/unsupported requests return HTTP 200 with RFC 3161 `badDataFormat` / `badAlg`.
- **Policy discovery:** `GET /policy` (unauthenticated; also on dedicated and test endpoints) returns:
  ```json
  {
    "status": "ok",
    "policy_oid": "<TSA policy OID>",
    "supported_hash_algorithms": ["SHA-256", "SHA-384", "SHA-512"],
    "timestamp_version": "v2",
    "specification": "RFC 3161"
  }
  ```
  `policy_oid` is the production C2PA timestamp policy (`1.3.6.1.4.1.62558.1.1`) on `tsa.trufo.ai` and the test policy (`1.3.6.1.4.1.62524.2.1`) on `test.tsa.trufo.ai`.
- **HTTP errors:** `400` (`InvalidContentType`, `EmptyRequestBody`), `401` (`MissingAPIKey`, `InvalidAPIKey`, `APIKeyRevoked`, `APIKeyExpired`, `InvalidAPIKeyScope`), `403` (`OrgNotAllowed` on dedicated endpoints), `413` (`RequestTooLarge`).

### Test TSA (`https://test.tsa.trufo.ai/`)

- `POST https://test.tsa.trufo.ai/` — no API key required; signs with a self-signed test certificate outside the production chain and outside `https://test.ca.trufo.ai/root-ca.crt` (OID `1.3.6.1.4.1.62524.2.1`, untrusted by validators).
- `POST https://test.tsa.trufo.ai/api-key` — identical test response, requires the literal header `X-API-Key: test-api-key-header` (otherwise `401 MissingAPIKey` / `401 InvalidAPIKey`) for testing header wiring.

---

## Registration Authority (Trufo API)

All RA endpoints run on `api.trufo.ai` / `eu.api.trufo.ai`. For Test Flow, `test.api.trufo.ai` serves `/gproduct/list`, `/gproduct/info`, the instance and credential endpoints, `/cert/list`, `/cert/revoke`, the version endpoints, and `/ra/c2pa/csr-jwt`, with OV, PV, and subscription checks skipped; it has no PV, BPV, or OV endpoints.

**Test Flow sign-in:** `test.api.trufo.ai` has no sign-in or token-refresh routes. Obtain and refresh the Bearer access token for RA routes called with a session on `test.api.trufo.ai` from `https://api.trufo.ai` (device authorization `/account/device/*` and `/account/refresh`), then send it to `test.api.trufo.ai`. `TrufoSession(base_api_url=TRUFO_API_URL_TEST)` does this automatically.

### Generator products

| Endpoint | Auth | Request | Response |
| --- | --- | --- | --- |
| `POST /gproduct/list` | MFA, member+, or `gproduct-admin` key | `{"oid": "..."}` (required; `{}` returns `422`) | `gproducts[]`: `gp_id`, `name`, `implementation`, `attestation_method`, `pv_status`, `pv_active`, `branded`, `bpv_status`, `validated_expires_at`, `cancel_at` |
| `POST /gproduct/info` | MFA, member+, or `gproduct-admin` key | `{"gp_id": "..."}` | `gp_id`, `oid`, `name`, `created_by`, `created_at` |
| `POST /gproduct/info/edit` | MFA, owner/admin | `{"gp_id": "...", "name": "..."}` | `status` |
| `POST /gproduct/cancel` | MFA, owner/admin | `{"gp_id": "..."}` | `gp_id`, `cancel_at`, `removed` |

A `gproduct-admin` key always reads its own organization: on `POST /gproduct/list` and [`POST /org/ov/status`](account-and-org-api.md#organization-validation-ov-status-and-uploads) the `oid` in the body does not select the organization. For a walkthrough of provisioning and status polling with the key, see [Automation](../guides/5-c2pa-certificates.md#automation).

### Product Validation (PV) and Branded Product Validation (BPV) drafts, uploads, and status

Drafts can be read, saved, and discarded programmatically, and supporting documents can be uploaded ahead of time. Once a draft is ready, an owner or admin reviews and submits the final application in [app.trufo.ai](https://app.trufo.ai).

| Endpoint | Auth | Request | Response |
| --- | --- | --- | --- |
| `GET /gproduct/pv/draft` | MFA, member+ | Query param `assurance_level` | `{"draft": {<PV draft fields>} \| null}` |
| `POST /gproduct/pv/draft/save` | MFA, owner/admin | Any subset of the PV draft fields below | `{"status": "ok"}` |
| `POST /gproduct/pv/draft/discard` | MFA, owner/admin | `{"assurance_level"?: "..."}` | `{"status": "ok"}` |
| `POST /gproduct/pv/status` | MFA, member+, or `gproduct-admin` key | `{"gp_id": "..."}` | `gp_id`, `status` (`"none"` \| `"pending"` \| `"reviewing"` \| `"approved"` \| `"rejected"`), `application_id`, the submitted PV fields, `submitted_at`, `approved_at`, `validated_expires_at`, `has_validated_info`, `pv_active`, `reviewer_notes` |
| `POST /gproduct/pv/upload` | MFA, owner/admin | `multipart/form-data`: `file` + optional `gp_id` form field | `{"s3_key": "..."}` |
| `GET /gproduct/bpv/draft` | MFA, member+ | *(no body)* | `{"draft": {<BPV draft fields>} \| null}` |
| `POST /gproduct/bpv/draft/save` | MFA, owner/admin | Any subset of the BPV draft fields below | `{"status": "ok"}` |
| `POST /gproduct/bpv/draft/discard` | MFA, owner/admin | `{}` | `{"status": "ok"}` |
| `POST /gproduct/bpv/status` | MFA, member+, or `gproduct-admin` key | `{"gp_id": "..."}` | `gp_id`, `status`, `application_id`, the submitted BPV fields, `submitted_at`, `approved_at`, `validated_expires_at`, `has_validated_info`, `bpv_active`, `reviewer_notes` |
| `POST /gproduct/bpv/upload` | MFA, owner/admin | `multipart/form-data`: `file` + optional `gp_id` form field | `{"s3_key": "..."}` |

**Drafts:** One PV draft per assurance level (`assurance_level`: `"level_1"`, the default, or `"level_2"`) and one BPV draft per organization. Every field is optional and nullable; `draft/save` updates only the fields present in the body and leaves the rest unchanged.

**Uploads (`/gproduct/pv/upload`, `/gproduct/bpv/upload`):** One file per request, max **50 MB** (`400 FileTooLarge` above that). Omit `gp_id` before the product exists (first draft); when supplied it must belong to your organization. The returned `s3_key` is an opaque reference — add it to the matching list field (`supporting_files` for PV; `trademark_evidence_files`, `sec_arch_diagram_files`, or `security_certification_files` for BPV) and save the draft.

**PV draft fields:**

| Field | Type | Notes |
| --- | --- | --- |
| `product_name`, `org_unit` | string | Product name and optional organizational unit (`OU`) for the certificate subject |
| `record_id` | string | C2PA conformance product record ID; locked once PV is approved |
| `assurance_level`, `spec_version` | string | Assurance level must match the product's plan; locked once PV is approved |
| `implementation` | string | Level 1: `"backend"`, `"distributed"`, or `"edge"` (see [Certificates](../topics/certificates.md#production-certificate-enrollment)) |
| `attestation_method` | string | Level 2: the product's setup, `"aws_nitro_enclave"`, `"google_confidential_space"`, or `"android_key_attestation"`; locked once PV is approved |
| `sample_serial_number` | string | Level 2: serial number of a Test Flow `c2pa-l2` certificate with the same setup |
| `contact_first_name`, `contact_last_name`, `contact_email`, `contact_phone_country_code`, `contact_phone` | string | Product contact |
| `security_key_storage`, `security_vuln_patching`, `security_tls`, `security_no_key_export` | boolean | Security practice attestations (`security_tls` not for `android_key_attestation`) |
| `security_key_in_program` | boolean | Level 2, `aws_nitro_enclave` and `google_confidential_space`: the attested program creates the signing key and the CSR itself |
| `security_content_in_program` | boolean | Level 2: all software in the C2PA Target of Evaluation (TOE) that processes or modifies content or C2PA assertions runs only in the attested enclave, container, or app |
| `att_conformance`, `att_sec_arch_doc`, `att_level_1`, `att_level_2` | boolean | Conformance, security architecture, and Assurance Level attestations |
| `att_backend`, `att_distributed`, `att_edge` | boolean | Level 1 architecture attestation; the one matching the product's implementation type is required at submission |
| `agree_terms`, `agree_authorized` | boolean | Agreements; required at submission |
| `supporting_files` | string[] | `s3_key` values from `/gproduct/pv/upload`; required at Level 2 |

**BPV draft fields:**

| Field | Type | Notes |
| --- | --- | --- |
| `c2pa_organization` | `"own"` \| `"trufo"` | Self-serve submissions in `app.trufo.ai` always set `"trufo"` (certificate carries your Product Name as `CN`, with `O=Trufo Inc.`, `C=US`, and `org_unit` cleared). Contact [support@trufo.ai](mailto:support@trufo.ai) to list under your own organization (`"own"`, which requires `att_c2pa_agreement` and sets `O`/`C` from your OV) |
| `att_c2pa_agreement` | boolean | C2PA agreement attestation (with `"own"`) |
| `org_unit`, `product_name`, `product_url` | string | Product identity; `org_unit` is plain ASCII ≤ 64 characters; `product_url` must start with `https://` |
| `name_has_trademarks`, `att_trademark_clearance` | boolean | Trademark declarations |
| `trademark_evidence_files` | string[] | `s3_key` values from `/gproduct/bpv/upload` (with `name_has_trademarks`) |
| `earliest_public_disclosure` | string | ISO 8601 date |
| `product_description`, `product_architecture`, `product_assertions` | string | Free-text product description, system architecture, and the assertions it declares |
| `att_created_gathered`, `att_all_actions_included` | boolean | Manifest-accuracy attestations |
| `external_clients` | boolean | Part of the product runs on apps or devices you do not operate |
| `external_direct_api` | boolean | Those apps or devices call Trufo directly rather than through your servers (with `external_clients`) |
| `external_credential_storage` | string | How those apps or devices authenticate and protect credentials (with `external_direct_api`) |
| `declares_captured_media`, `declares_non_genai_creation` | boolean | Whether the product declares captured media or non-GenAI digital creation |
| `capture_workflows` | string | Capture and creation workflows (with either `declares_*` field) |
| `sec_arch_diagram_files` | string[] | `s3_key` values from `/gproduct/bpv/upload` (with `external_clients` or either `declares_*` field) |
| `security_scanning_tools`, `security_api_reviews`, `security_access_controls`, `security_runtime_protections` | string | Security program descriptions (vulnerability scanning & remediation, API/OWASP security reviews, IAM/access controls, runtime protections & host patching) |
| `att_vuln_remediation_software`, `att_vuln_remediation_hosting` | boolean | Vulnerability remediation attestations |
| `security_certification` | `"iso_27001"` \| `"soc_2"` \| `"none"` | Security certification held |
| `security_certification_files` | string[] | `s3_key` values from `/gproduct/bpv/upload` (cleared when `security_certification` is `"none"`) |
| `att_certification_scope` | boolean | Certification covers the systems described (with `"iso_27001"` or `"soc_2"`) |
| `contact_first_name`, `contact_last_name`, `contact_email`, `contact_phone_country_code`, `contact_phone` | string | Product contact |
| `agree_terms`, `agree_authorized` | boolean | Agreements |

### Instances (`/gproduct/instance/*`)

| Endpoint | Auth | Request | Response |
| --- | --- | --- | --- |
| `POST /gproduct/instance/create` | MFA, owner/admin, or `gproduct-admin` key | `{"gp_id": "...", "name": "..."}` | `{"gpi_id": "..."}` (201) |
| `POST /gproduct/instance/list` | MFA, member+, or `gproduct-admin` key | `{"gp_id": "...", "search"?: "<name or ID>"}` | `{"instances": [{"gpi_id", "name", "record_id"}], "total": <number>}` |
| `POST /gproduct/instance/info` | MFA, member+, or `gproduct-admin` key | `{"gpi_id": "..."}` | `{"gpi_id", "gp_id", "oid", "name", "record_id", "created_by", "created_at"}` (`created_at` ISO 8601 or `null`) |
| `POST /gproduct/instance/edit` | MFA, owner/admin, or `gproduct-admin` key | `{"gpi_id": "...", "name": "..."}` | `{"status": "ok"}` |
| `POST /gproduct/instance/delete` | MFA, owner/admin, or `gproduct-admin` key | `{"gpi_id": "..."}` | `{"status": "ok"}` |

`record_id` is the product's C2PA conformance record ID (from PV).

**Errors** (`create`: followed by a colon and an explanation): `400 ProductNotValidated`, `403 PVNotActive`, `403 OVNotActive`, `403 SubscriptionRequired`, `403 BillingNotActive`, `403 BillingItemNotFound`, `403 ContractAllowanceReached`, `403 GPCancelled`, `404 GProductNotFound`, `404 InstanceNotFound`.

### Instance credentials (`/gproduct/instance/credential/*`)

At most **2 active credentials per instance** (enables zero-downtime key rotation). Accepted algorithms: **EC P-256 (`ES256`)** or **Ed25519 (`EdDSA`)** — P-384, RSA, and other keys return `400 UnsupportedKeyAlgorithm`.

| Endpoint | Auth | Request | Response |
| --- | --- | --- | --- |
| `POST /gproduct/instance/credential/register` | MFA, owner/admin, or `gproduct-admin` key | `{"gpi_id": "...", "public_key_pem": "...", "key_algorithm": "ES256" \| "EdDSA", "label"?: "..."}` | `{"gpic_id": "..."}` (201) |
| `POST /gproduct/instance/credential/list` | MFA, member+, or `gproduct-admin` key | `{"gpi_id": "..."}` | `{"credentials": [{"gpic_id", "gpi_id", "key_algorithm", "label", "created_at", "revoked", "revoked_at"}]}` (revoked credentials included, with `revoked: true`) |
| `POST /gproduct/instance/credential/edit` | MFA, owner/admin, or `gproduct-admin` key | `{"gpic_id": "...", "label": "..."}` | `{"status": "ok"}` |
| `POST /gproduct/instance/credential/revoke` | MFA, owner/admin, or `gproduct-admin` key | `{"gpic_id": "..."}` | `{"status": "ok"}` |

**Errors:** `400 InvalidPublicKey` (unparseable PEM), `400 UnsupportedKeyAlgorithm`, `400 AlgorithmMismatch` (`key_algorithm` does not match the key), `400` with a sentence detail when the instance already has 2 active credentials (revoke one first; revoked credentials do not count), `400 AlreadyRevoked` (revoke), `404 InstanceNotFound`, `404 CredentialNotFound` (edit, revoke).

### Versions (`/gproduct/version/*`)

Assurance Level 2 certificates are issued for a version of the product, registered with the values its evidence is compared with. **Auth:** MFA, owner/admin (`list`: member+).

| Endpoint | Request | Response |
| --- | --- | --- |
| `POST /gproduct/version/create` | `gp_id`, `version_name`, the values below, and in production `confirm_not_material_change` and `confirm_no_overdue_vulnerability` (`true`) | `{"gpv_id", "status"}` (201) |
| `POST /gproduct/version/list` | `gp_id` | `{"versions": [...]}`, newest first |
| `POST /gproduct/version/resubmit` | `gpv_id`, and as for `create`; only `pending` or `rejected` versions | `{"status"}` |
| `POST /gproduct/version/set-vulnerability-date` | `gpv_id`, `vulnerability_found_at` (ISO 8601 date or `null`) | `{"status": "ok"}` |
| `POST /gproduct/version/withdraw` | `gpv_id`, `revoke_certificates` (boolean) | `{"status": "ok"}` |
| `POST /gproduct/version/revoke-certificates` | `gpv_id`; only `ended` or `withdrawn` versions | `{"status": "ok"}` |

| `attestation_method` | Build, one or more | Owner |
| --- | --- | --- |
| `aws_nitro_enclave` | `aws_builds`: `[{"pcr0", "pcr1", "pcr2"}]`, 96 lowercase hexadecimal characters each | `aws_account_ids`, `aws_pcr8s` (as the builds) |
| `google_confidential_space` | `google_builds`: `[{"image_digest", "env_override", "cmd_override"}]` | `google_vm_project_numbers`, `google_key_project_ids` |
| `android_key_attestation` | `android_version_codes` (integers) | `android_package_name`, `android_signing_digests` (SHA-256 in lowercase hexadecimal), `android_devices` (`[{"brand", "manufacturer", "model"}]`, `model` may be `null`; empty: any device) |

For example, one version for each setup, with hexadecimal values shortened:

```json
{
  "gp_id": "gp_...",
  "version_name": "1.4.0",
  "aws_builds": [{"pcr0": "3f9a...", "pcr1": "4b4d...", "pcr2": "c17e..."}],
  "aws_account_ids": ["111122223333"],
  "aws_pcr8s": ["9d02..."]
}
```

```json
{
  "gp_id": "gp_...",
  "version_name": "1.4.0",
  "google_builds": [{"image_digest": "sha256:5e1c...", "env_override": {"LOG_LEVEL": "info"}, "cmd_override": []}],
  "google_vm_project_numbers": ["123456789012"],
  "google_key_project_ids": ["example-signing"]
}
```

```json
{
  "gp_id": "gp_...",
  "version_name": "1.4.0",
  "android_version_codes": [10400],
  "android_package_name": "com.example.camera",
  "android_signing_digests": ["a84f..."],
  "android_devices": [{"brand": "google", "manufacturer": "Google", "model": null}]
}
```

On Google, take the three values from `submods.container` in the token of your build. The token leaves out `env_override` and `cmd_override` when nothing is overridden; they are then `{}` and `[]`.

- **`status`:** `"active"` at once when PV is active and every owner value was approved before on this product; otherwise `"pending"` until we approve it. `"rejected"` comes with `reviewer_notes`. In Test Flow every version is active at once.
- **Vulnerabilities:** a version gets certificates through the 90th day (UTC) after a critical or high-severity vulnerability in it was found (`eligible_until`), then it is `"ended"`. The earliest date of a build applies to every version that has it.
- **Withdrawing** stops new certificates at once and cannot be undone. Issued certificates keep working unless `revoke_certificates` is `true`. After `502 RevocationFailed` the version is withdrawn, but some certificates may not be revoked: repeat with `/gproduct/version/revoke-certificates`.

**Errors:** `400 Level2ProductRequired`, `400 VersionValuesRequired`, `400 VersionConfirmationsRequired`, `400 InvalidVersionStatus`, `404 GProductNotFound`, `404 VersionNotFound`, `409 VersionAlreadyExists`, `502 RevocationFailed`.

### `POST /ra/c2pa/csr-jwt`

Exchange a signed `client_assertion` JWS for a single-use `csr_jwt`. **Auth:** `client_assertion` only (no API key or Bearer token). In Test Flow, call `https://test.api.trufo.ai/ra/c2pa/csr-jwt`.

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `client_assertion` | string | Yes | Compact JWS (`ES256` or `EdDSA`, max 300s lifetime; 60s recommended) signed by the registered instance private key |
| `leaf_type` | string | Yes | `"c2pa-l1"` or `"c2pa-l2"`, the product's assurance level |
| `version` | string | `c2pa-l2` only | `version_name` of the running version |
| `validity_days` | integer | No | `1..366` (`c2pa-l1`) or `1..90` (`c2pa-l2`) |

**`client_assertion` JWT payload:** `{"iss": "<gpi_id>", "sub": "<gpic_id>", "aud": "trufo-ra", "iat": <unix>, "exp": <unix>}` (JOSE header `alg`: `"ES256"` or `"EdDSA"`).

**Response (200):** `{"csr_jwt": "<hs256-jwt>"}`; `c2pa-l2`: also `"challenge"`, 43 characters that go into the evidence as they are.

**Cap:** At most **3 active certificates per instance**; revoked and expired certificates do not count. At the cap, the request fails with `403` and a sentence detail ("There are already 3 active certificates for this GP instance. If you would like to issue a new one, please revoke one of the existing ones, or wait until one of the existing ones has expired.").

**Errors** (`detail` is one of these codes, a colon and an explanation; the cap has no code): `400 InvalidLeafType`, `400 InvalidValidityDays`, `400 VersionRequired`, `400 VersionNotAllowed`, `401 ClientAssertionFailed`, `403 LeafTypeNotAllowed`, `403 ProductNotValidated`, `403 PVNotActive`, `403 OVNotActive`, `403 BillingNotActive`, `403 GPCancelled`, `403 VersionNotActive`, `403` active-certificate cap (above), `404 InstanceNotFound`, `404 ProductNotFound`, `404 VersionNotFound`.

### Assurance Level 2 evidence

The `evidence` object of a `c2pa-l2` enrollment. On AWS and Google, the attested program creates a new key, the CSR, and then the evidence. On Android, the challenge is set before the key is created. For code, see [Assurance Level 2 Evidence](../topics/level-2-evidence.md).

| `attestation_method` | `evidence` | Challenge | Tied to the CSR by |
| --- | --- | --- | --- |
| `aws_nitro_enclave` | `attestation_document` (base64), `enclave_role_arn`, `kms_key_arn` | `nonce` | `user_data`: SHA-256 of the CSR (DER), 32 bytes |
| `google_confidential_space` | `attestation_token` (OIDC, audience `https://ca.trufo.ai` or `https://test.ca.trufo.ai`), `kms_key_version` (resource name), `hsm_attestation` (`format`, `content`, `certChains`, as Cloud KMS returns them) | `eat_nonce`, first value | `eat_nonce`, second value: SHA-256 of the CSR (DER) in lowercase hexadecimal |
| `android_key_attestation` | `attestation_chain` (base64 DER certificates, leaf first) | `setAttestationChallenge` | The attested key is the CSR's |

- **AWS KMS:** the key policy must include the `statement` returned by `GET /gproduct/aws-key-policy` (`403 KMSKeyUnreadable` otherwise). It lets Trufo's AWS account call `kms:DescribeKey` and `kms:GetPublicKey`. **Auth:** MFA-verified access token, member+, or a `gproduct-admin` API key. In Test Flow, call `https://test.api.trufo.ai/gproduct/aws-key-policy`.

The CA also checks:

**`aws_nitro_enclave`**

- AWS signed the attestation document. The enclave image is signed and does not run in debug mode (PCR0, PCR1, PCR2, and PCR8 are not zero).
- `enclave_role_arn` is the ARN of the parent instance's IAM role (PCR3), and `kms_key_arn` that of the key, not of an alias.
- The KMS key is the CSR's, created in KMS (`Origin` `AWS_KMS`), for `SIGN_VERIFY`, enabled, and not multi-Region.
- **From the version:** PCR0, PCR1, and PCR2 are those of one build, PCR8 is in `aws_pcr8s`, and the accounts of the role and the key are in `aws_account_ids`.

**`google_confidential_space`**

- Google signed the token, and it has not expired. `swname` is `CONFIDENTIAL_SPACE`, `secboot` is `true`, `dbgstat` is `disabled-since-boot`, `hwmodel` is `GCP_AMD_SEV` or `GCP_INTEL_TDX`, and `support_attributes` includes `STABLE`.
- `hsm_attestation` is for `kms_key_version`: the CSR's key, generated in the HSM and not extractable. Its `format` is `CAVIUM_V2_COMPRESSED` or `CAVIUM_V209`, by name, not by number.
- **From the version:** `image_digest`, `env_override`, and `cmd_override` are those of one build, the VM's project number is in `google_vm_project_numbers`, and the key's project ID is in `google_key_project_ids`.

**`android_key_attestation`**

- The chain ends with Google's root certificate, and Google has not revoked or suspended any of its certificates. Expired ones are accepted only from the factory.
- The key was generated in the Trusted Execution Environment or StrongBox (`attestationSecurityLevel` and `keyMintSecurityLevel`), for signing, on P-256 or P-384 with SHA-2.
- The bootloader is locked (`deviceLocked`), and `verifiedBootState` is `Verified`.
- `osPatchLevel` is at most 4 months ago. `vendorPatchLevel` and `bootPatchLevel` are dates in the last 90 days.
- **From the version:** the version code, the package name (exactly one), and every signing certificate are registered. If `android_devices` is not empty, so is the device; the attestation then needs device properties.

#### Wire notes for Rust, Go, and C clients

- **`ES256` JWS signatures** use the raw 64-byte `r || s` encoding (RFC 7518 §3.4), not the DER `ECDSA-Sig-Value` most crypto libraries return — convert before base64url-encoding. AWS and Google Cloud KMS return DER signatures.
- **EST `simpleenroll` request:** the body is the base64 encoding of the DER CSR (no PEM armor; line breaks are tolerated) with `Content-Type: application/pkcs10`; for `c2pa-l2` it goes into the JSON body. No `Content-Transfer-Encoding` header is needed.
- **EST responses** (`simpleenroll`, `cacerts`) are base64-encoded DER PKCS#7 bodies sent without a `Content-Transfer-Encoding` header; base64-decode the body unconditionally.
- **Certificate order:** a PKCS#7 `certificates` field is an unordered SET. Do not assume the leaf comes first: pick the certificate without `basicConstraints cA=TRUE` as the leaf, then order the CA certificates by following issuer → subject, leaf → intermediate, and exclude the self-signed root from the chain you sign with.

### `POST /ra/cawg-interim/csr-jwt`

**Auth:** MFA-verified access token, owner/admin (`request_cawg_cert`). **Request:** `{"validity_days"?: 1..366}`. **Response (200):** `{"csr_jwt": "..."}` (for `leaf_type: "cawg-interim"`). **Errors** (followed by a colon and an explanation, except `NoEligiblePlan`): `400 InvalidValidityDays`, `403 NoEligiblePlan`, `403 OVNotActive`, `403 OrgNotValidated`. The Python SDK wraps this flow as `request_cawg_interim_cert()`.

### Domain Validation (`/domain/dv/*`)

Proves your organization controls a domain so you can use reverse-DNS names under it in C2PA requests. One validated domain covers all three uses:

- `custom` assertion labels (for example `com.example.review`),
- custom `redact` reasons (for example `com.example.legal-hold`), and
- custom action names in `action_history`.

Validating `example.com` authorizes every value equal to `com.example` or starting with `com.example.` — including names for subdomains (`com.example.sub.*`). Values in the `c2pa.*` namespace need no validation. Without an active validation covering a value, signing returns `403 InvalidC2PACustomDomain`; a `custom` entry without a `label` returns `400 MissingC2PACustomDomain`.

**Plan:** `/domain/dv/submit` and `/domain/dv/check` require the `c2pa_custom_domain` plan (`403 NoEligiblePlan` otherwise).

**Flow:** `submit` returns a `CNAME` challenge (`challenge_name` → `record_value`); publish it in your DNS, then call `check`. On success `status` becomes `"validated"` and `expires_at` is set 100 days out.

| Endpoint | Auth | Request | Response |
| --- | --- | --- | --- |
| `POST /domain/dv/submit` | MFA, owner/admin | `{"oid": "...", "domain": "example.com", "scope"?: "c2pa-custom-assertion"}` | DV record |
| `POST /domain/dv/check` | MFA, owner/admin | `{"dv_id": "..."}` | DV record + `dns_evidence` |
| `POST /domain/dv/status` | MFA, member+ | `{"dv_id": "..."}` | DV record |
| `POST /domain/dv/list` | MFA, member+ | `{"oid": "..."}` | `{"domains": [<DV record>, ...]}` |
| `POST /domain/dv/cancel` | MFA, owner/admin | `{"dv_id": "..."}` | `{"dv_id", "removed", "cancel_at"}` |
| `POST /domain/dv/uncancel` | MFA, owner/admin | `{"dv_id": "..."}` | `{"dv_id"}` |

- **`scope`:** `"c2pa-custom-assertion"` (the only scope; the default).
- **DV record:** `dv_id`, `oid`, `domain`, `scope`, `status` (`"pending"` \| `"validated"`), `challenge_name`, `record_type` (`"CNAME"`), `record_value`, `submitted_at`, `validated_at`, `last_checked_at`, `expires_at`, `last_error`, `cancel_at` (timestamps ISO 8601 or `null`). Resubmitting the same domain returns the existing record.
- **Cancel:** a validated, billed domain stays active until `cancel_at` (`removed: false`); any other record (for example one still `"pending"`) is removed immediately (`removed: true`, `cancel_at: null`). `uncancel` clears a scheduled cancellation.
- **Errors:** `403 NoEligiblePlan`, `404 DomainDVNotFound`, `400 DomainDVAlreadyCancelled` (cancel), `400 DomainDVNotCancelled` (uncancel).

### Certificates (`/cert/list`, `/cert/revoke`)

**`POST /cert/list`** (MFA, member+, `{"leaf_type"?: "...", "search"?: "<name or ID>"}`) returns `{"certs": [...], "total": <number>}` covering every certificate issued to your organization (active, expired, and revoked):

| Field | Type | Description |
| --- | --- | --- |
| `serial_number` | string | Certificate serial (hex) |
| `leaf_type` | string | `c2pa-l1`, `c2pa-l2`, `cawg-interim`, ... |
| `issue_time`, `expiry_time` | string | ISO 8601 |
| `revocation_status` | string | `"good"` or `"revoked"` (expiry is not reflected here; compare `expiry_time`) |
| `revocation_reason`, `revocation_time` | string \| null | Set when revoked |
| `revocable` | boolean | Whether `/cert/revoke` accepts this certificate (not whether it is still live) |
| `trufo_managed` | boolean | Trufo holds the key (Trufo-hosted CAWG certificates and Trufo-operated instances) |
| `gpi_id`, `gpi_name`, `gp_id`, `gp_name` | string \| null | Instance and product the certificate was issued for; `null` for organization-level CAWG certificates or when the instance has since been deleted |
| `attestation_method`, `version_name` | string \| null | Setup and version of a `c2pa-l2` certificate |

**`POST /cert/revoke`** (MFA, owner/admin):

```json
{
  "serial_number": "<hex-serial>",
  "revocation_reason": "key_compromise",
  "revocation_time": "2026-09-10T18:30:00Z"
}
```

- **Response (200):** `{"status": "ok"}`. Revocation is permanent and reaches the OCSP responder within about a minute.
- `revocation_reason`: `"unspecified"`, `"key_compromise"`, `"affiliation_changed"`, `"superseded"`, `"cessation_of_operation"`.
- `revocation_time` (optional): RFC 3339 timestamp with `Z` or UTC offset, not in the future; backdates the revocation cutoff.
- **Already-revoked certificates:** resubmitting **without** `revocation_time` returns `400 AlreadyRevoked`. Resubmitting **with** `revocation_time` adjusts the existing cutoff; if a concurrent revocation of the same certificate wins, the call returns `409 RevocationConflict` — re-read `/cert/list` before retrying.
- Trufo-managed CAWG interim certificates (`revocable: false`) return `400 NotRevocable`.
- **Errors:** `400` (`NotRevocable`, `InvalidRevocationReason`, `AlreadyRevoked`), `404 NotFound`, `409 RevocationConflict`, `422` invalid timestamp, `502 RevocationFailed` (do not retry blindly — check `/cert/list` first).
