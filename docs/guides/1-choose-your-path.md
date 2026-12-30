# 1. Choose Your Path to C2PA Implementation

Trufo provides broad support for implementing C2PA — including managed signing, certificates, timestamping, CAWG identity, and watermarking, whether Trufo signs for you or you run your own Generator Product (GP).

---

## Pathway Comparison

Deciding how to implement C2PA is like getting a house: you can **rent** (Managed Signing — Starter), **buy** (Managed Signing — Branded), or **build** (In-House Generator Product).

With a **Branded Generator Product**, it is your registered C2PA product, your product name on the signing certificate, and your assertion policy — Trufo handles the signing infrastructure, conformance, and specification updates on your behalf. You can start on Starter and move to a Branded Generator Product later without changing your manifest structure.

| | Managed Signing — Starter *(rent)* | Managed Signing — Branded *(buy)* | In-House Generator Product *(build)* |
| --- | --- | --- | --- |
| Product ownership | Trufo's shared generator product | Your product, registered and operated with Trufo | Your product, built and operated in-house |
| Who integrates / builds | You + Trufo SDK | You + Trufo SDK | You (`c2pa-rs`, `c2patool`, or custom) |
| Who signs | Trufo | Trufo (on behalf of your product) | You (in your KMS / HSM) |
| Certificate | Trufo (shared) | Dedicated to your product | Dedicated to your product (your keys) |
| C2PA conformance | Not required | Trufo handles (via BPV) | You handle (C2PA Conformance + PV) |
| Ongoing spec updates | Trufo handles | Trufo handles | You handle |
| AI labels | Yes (`ai_generated` only) | Yes (`ai_generated` and `ai_modified`) | Yes |
| External parents & edit history | No *(existing C2PA parents preserved)* | Yes | Yes |
| Execution | Cloud or Local (your infrastructure) | Cloud or Local (your infrastructure) | Your infrastructure |
| Cost | [Low](https://app.trufo.ai/products) | [Medium](https://app.trufo.ai/products) | Internal C2PA team + [certificates / TSA](https://app.trufo.ai/products) |
| Setup guide | [3. Managed Signing Setup](3-managed-signing-setup.md) | [3. Managed Signing Setup](3-managed-signing-setup.md) | [5. C2PA Certificates](5-c2pa-certificates.md), [6. Timestamps and OCSP](6-timestamps-and-ocsp.md) |

---

## I Want To...

Start with one of the end-to-end guides below. For feature-specific details, see [`../topics/`](../topics/); for normative specifications, see [`../reference/`](../reference/).

*Times below are typical integration or setup times; Organization Validation (OV) review runs in parallel and typically takes 2–5 business days.*

| Goal | Guide | Est. Time | OV Required? |
| --- | --- | --- | --- |
| Get your account set up and your systems connected to Trufo | [2. Trufo Account Setup](2-trufo-account-setup.md) | 10 minutes | No |
| Complete Organization Validation (prerequisite for most production services) | [2. Trufo Account Setup — OV](2-trufo-account-setup.md#3-start-organization-validation-early) | 2–5 business days | — |
| Test Trufo APIs/SDKs (managed signing, certificates, and timestamps) | [Setup and Credentials](../topics/setup.md) | 1 hour | No |
| Fastest and lowest-cost way to trusted C2PA (Starter tier) | [3. Managed Signing Setup](3-managed-signing-setup.md) | 10 minutes | Yes |
| Declare edit history, asset creation, or your brand name in C2PA | [3. Managed Signing Setup (Branded)](3-managed-signing-setup.md#4-branded-product-validation-bpv) | 3 days *(incl. BPV)* | Yes |
| Keep media on your own infrastructure while Trufo signs | [3. Managed Signing Setup (Local)](3-managed-signing-setup.md#2-choose-an-execution-mode-and-region) | 3 hours | Yes |
| Implement AI labeling for regulatory disclosure | [4. AI Labeling and Compliance](4-ai-labeling-compliance.md) | 1–3 days | Yes |
| Build your own conformant C2PA Generator Product (GP) in-house | [C2PA Conformance Program](https://c2pa.org/conformance/) · [5. C2PA Certificates](5-c2pa-certificates.md) | 6 weeks | No |
| Get a trusted C2PA certificate for your in-house GP | [5. C2PA Certificates](5-c2pa-certificates.md) | 1 day *(after Conformance)* | Yes |
| Add trusted timestamps and OCSP stapling for compliance and LTV | [6. Timestamps and OCSP](6-timestamps-and-ocsp.md) | 1 hour | No |
| Get trusted CAWG identities for your brand or users | [7. CAWG Identity](7-cawg-identity.md) | 1 hour | Yes |
| Add invisible watermarks to your content for durable provenance | [8. Watermarking with Pawprint](8-watermarking-with-pawprint.md) | 1 day | Yes *(embedding)* |
| Check your signed C2PA files against Trufo's reference validator | [verify.trufo.ai](https://verify.trufo.ai) · [Verification](../topics/verification.md) | 10 minutes | No |
| Learn what types of assertions to make in C2PA | [C2PA Manifests, Actions, and Assertions](../topics/c2pa-manifests.md) | 1 day | No |

---

## What Are the Most Important Things to Know About C2PA?

- **PKI and C2PA Conformance:** C2PA uses X.509 certificates in a PKI to establish trust in signing software and hardware. Certificate Authorities (including Trufo) issue certificates after validation, and the signing software or hardware itself must pass the [C2PA Conformance Program](https://c2pa.org/conformance/) — covering secure key storage (such as KMS/HSM) and software/hardware security controls.
- **CAWG identity:** In contrast, the Creator Assertions Working Group (CAWG) focuses on trusted identity (individual, organization, agentic) and verifiable ownership. Because CAWG is still maturing, its current trust model is interim (which is why Trufo's current CAWG certificates use `cawg-interim` / `org_interim`), with broader adoption expected in early 2027.
- **Manifests and ingredients:** C2PA metadata consists of assertions cryptographically signed as a claim; together they form a manifest. Prior assets can be embedded as ingredient manifests and referenced from the active manifest so the full provenance chain stays intact.
- **Actions, source types, and `created` vs. `gathered`:** The most important assertion is `c2pa.actions` — anchored by `c2pa.created` and `c2pa.opened`, alongside editorial and non-editorial actions. Actions carry a `digitalSourceType` (for AI labeling, typically `trainedAlgorithmicMedia` or `compositeWithTrainedAlgorithmicMedia`). Assertions fall into two categories: **created assertions** (vouched for directly by the signing product) and **gathered assertions** (supplied by the user or external inputs). Under current C2PA specifications, `c2pa.created` and `parentOf` ingredients must be created assertions — which is why declaring them in Managed Signing requires a Branded Generator Product (or a registered first-party AI system for `ai_generated`). The `allActionsIncluded` flag indicates whether the manifest records every action since the parent.
- **Watermarks and custom assertions:** C2PA supports invisible watermarks (such as Trufo Pawprint) via soft bindings (`c2pa.soft-binding`), and supports custom reverse-DNS assertions (which require a quick ~5-minute Domain Validation in Managed Signing).
- **Ecosystem adoption:** C2PA has become the de facto provenance standard across major tech and media platforms and emerging regulations. Adoption is still in its early phase; by mid-2027, properly implemented C2PA is expected to become a baseline requirement from downstream platforms and enterprise buyers as both regulatory and commercial drivers mature.

---

## Frequently Asked Questions

### I have a tight deadline — how do I speed up the process?

Start Organization Validation (OV) — and Branded Product Validation (BPV), if needed — in parallel while you build against the test host. The verification callback to your publicly listed company phone number is usually the longest step, so make sure someone is ready to pick up. If you have a tight launch window, schedule a [30-minute call](https://calendly.com/trufoai/30min) with us to align on your architecture and validation timeline.

### Why is the Starter tier limited in features?

C2PA trust and conformance rules require generator-product controls before a product may declare sensitive provenance claims (such as original asset creation or external edit histories). Without product-level review, a bad actor could attach a camera-captured photo as the parent of a fully AI-generated image and claim no edits were made, causing validators to display the synthetic image as authentic. Branded Product Validation (BPV) reviews your product's controls so your credibility — and validator trust in manifests signed through Trufo — stays protected.

### Can I ask a coding agent to implement an in-house C2PA Generator Product?

Trufo provides the building blocks you need (certificates, timestamping, OCSP, and watermarking), and coding agents can help write integration code, but operating a conformant Generator Product requires ongoing work beyond the initial implementation: interfacing with governance authorities for C2PA Conformance, operating KMS/HSM infrastructure for signing keys, and keeping up with ongoing C2PA and CAWG specification changes. Building an in-house GP typically makes sense if you ship signing on hardware you control, already operate KMS/HSM signing infrastructure, or are building a provenance platform; otherwise Managed Signing avoids that operational overhead.

---

## For AI and Coding Agents

See also [`AGENTS.md`](../../AGENTS.md) at the repository root. Read the documentation in this order:

1. **Capability guides:** [`../topics/`](../topics/) covers each capability with a runnable companion script: [signing_cloud.py](../topics/signing_cloud.py), [ai_labeling.py](../topics/ai_labeling.py), and [watermarking.py](../topics/watermarking.py) target the test host with `load_api_key()`; [certificates.py](../topics/certificates.py) enrolls a dummy certificate by default (no key required); [setup.py](../topics/setup.py) signs in on `api.trufo.ai`; and [cawg_identity.py](../topics/cawg_identity.py) and [ingredients.py](../topics/ingredients.py) target **production** (`sign_c2pa_cloud()` with `c2pa-sign-prod`).
2. **Normative specifications:** [`../reference/`](../reference/) defines every endpoint, field, error code, and API key scope. Use it as the source of truth for request and response schemas; start with [Platform API](../reference/platform-api.md).
3. **Test host first:** Use `https://test.api.trufo.ai` with `-test` keys (for example `c2pa-sign-test`) during development. It needs no OV or plan, and outputs carry a test certificate. Production signing is metered and retries are not deduplicated (see [Error Handling](../topics/error-handling.md#retryability-and-idempotency)).

### Credentials

Signing, watermarking, recovery, and TSA endpoints take an API key in the `X-API-Key` header (`load_api_key()`). Account, organization, API key, billing, validation-draft, and certificate management endpoints take an MFA-verified Bearer session instead (`trufo login --device` and `load_session()`), **except** `POST /ra/c2pa/csr-jwt`, which authenticates with an instance-key `client_assertion` JWS, and product list and details, the AWS key policy, instance and credential management, and OV, PV, and BPV status, which also accept a `gproduct-admin` key. See [5. Create API Keys](2-trufo-account-setup.md#5-create-api-keys) and [6. Sign In From the CLI and Agents](2-trufo-account-setup.md#6-sign-in-from-the-cli-and-agents).

### Actions that require a person in `app.trufo.ai`

- Creating the account and enabling MFA (passkey or authenticator app).
- Switching the active organization (then re-running `trufo login`).
- Accepting legal agreements ([Agreements](2-trufo-account-setup.md#agreements): *Trufo Library License*, *Created Assertion Acknowledgement*).
- Final submission of Organization Validation (OV), Branded Product Validation (BPV), and Product Validation (PV). Agents can upload documents and save drafts beforehand (see [BPV](3-managed-signing-setup.md#4-branded-product-validation-bpv) and [PV](5-c2pa-certificates.md#3-complete-the-production-prerequisites)).
- Approving a device sign-in (`trufo login --device`).

When a request fails with `403 MFARequired`, `403 MissingOrganizationValidation`, `403 NoEligiblePlan`, or a `403` that names a missing agreement, report the required human action rather than retrying.
