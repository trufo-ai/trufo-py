# Trufo

Open-source Python SDK and developer documentation for the Trufo Provenance Platform — C2PA Content Credentials, Pawprint invisible watermarking, and C2PA Certificate Authority services (certificates, RFC 3161 timestamping, and OCSP).

Need help choosing an architecture or onboarding? Email [support@trufo.ai](mailto:support@trufo.ai).

---

## 5-Minute Quickstart (Test Host)

Sign your first C2PA asset on `https://test.api.trufo.ai` — no paid plan or Organization Validation (OV) required. *(Tip: if you plan to go to production, start [Organization Validation](https://app.trufo.ai/settings/org/ov) early since review typically takes 2–5 business days.)*

1. Create an account at [app.trufo.ai/register](https://app.trufo.ai/register), set up your organization, and enable MFA at [app.trufo.ai/settings/user](https://app.trufo.ai/settings/user).
2. Create a `c2pa-sign-test` key at [Organization Settings → API Access](https://app.trufo.ai/settings/org#api-access).
3. Install the SDK and store the key:

```bash
pip install trufo
trufo set-api-key c2pa-sign-test <your-c2pa-sign-test-key>
```

4. Sign a file on the test host:

```python
from pathlib import Path

from trufo import sign_c2pa_cloud_test
from trufo.util.credentials import TrufoAPIKey, load_api_key

api_key = load_api_key(TrufoAPIKey.C2PA_SIGN_TEST)
signed_bytes = sign_c2pa_cloud_test(
    api_key,
    Path("input.jpg").read_bytes(),
    manifest_title="signed.jpg",
    actions=[["publish", {}]],
)
Path("signed.jpg").write_bytes(signed_bytes)
```

Verify the output with `c2patool signed.jpg` — you should see a `c2pa.published` action and an `ai.trufo.identity` assertion (test-host outputs carry Trufo's test certificate; see [Verification](docs/topics/verification.md#2-verifying-test-host-assets-in-ci) to trust it in CI).

**Next:** Choose your production architecture in [1. Choose Your Path to C2PA Implementation](docs/guides/1-choose-your-path.md).

---

## Agentic Connection

Point your coding agent at `https://github.com/trufo-ai/trufo-py` — it will read [AGENTS.md](AGENTS.md) for the documentation map, credential rules, and human-only boundaries.

Before an agent can call Trufo on your behalf:

1. Create an account, enable MFA, and complete any required legal agreements or validation steps in [app.trufo.ai](https://app.trufo.ai).
2. Create scoped API keys at [Organization Settings → API Access](https://app.trufo.ai/settings/org#api-access):
   - Use `-test` keys (`c2pa-sign-test`, `watermark-test`, `content-recover-test`) for development.
   - Add a `trufo-api` key if the agent needs an MFA-verified CLI session via `trufo login --device` (use a least-privilege `member` account when the agent only needs read access).
   - Add an `sdk-download` key for Local mode (requires an eligible plan or test SDK access from [support@trufo.ai](mailto:support@trufo.ai), plus accepting the *Trufo Library License* at [Organization Settings → Agreements](https://app.trufo.ai/settings/org#agreements)).

For all API key scopes, regions, and environment variables, see [Setup and Credentials](docs/topics/setup.md).

---

## Documentation Map

### Guides (end-to-end setup)

| If you are... | Guide |
| --- | --- |
| Choosing between Managed Signing (Starter / Branded) and an in-house Generator Product (GP). | [1. Choose Your Path to C2PA Implementation](docs/guides/1-choose-your-path.md) |
| Setting up your account, org, OV, billing, API keys, and MFA login. | [2. Trufo Account Setup](docs/guides/2-trufo-account-setup.md) |
| Setting up Managed Signing (Starter or Branded, Cloud or Local, test to prod). | [3. Managed Signing Setup](docs/guides/3-managed-signing-setup.md) |
| Labeling AI-generated or AI-modified media for compliance. | [4. AI Labeling and Compliance](docs/guides/4-ai-labeling-compliance.md) |
| Enrolling C2PA Claim Signing certificates for an in-house Generator Product. | [5. C2PA Certificates](docs/guides/5-c2pa-certificates.md) |
| Adding RFC 3161 timestamps and OCSP stapling to an in-house signer. | [6. Timestamps and OCSP](docs/guides/6-timestamps-and-ocsp.md) |
| Attaching verified CAWG identities (Managed Signing or in-house signer). | [7. CAWG Identity](docs/guides/7-cawg-identity.md) |
| Embedding and recovering invisible watermarks (Managed Signing or standalone). | [8. Watermarking with Pawprint](docs/guides/8-watermarking-with-pawprint.md) |

### Topics (by technical capability)

| Topic | Covers |
| --- | --- |
| [Setup and Credentials](docs/topics/setup.md) | Installing `trufo`, hosts, API key scopes, regions |
| [Cloud Signing](docs/topics/signing-cloud.md) | Direct signing, S3 async tasks, signed inputs, warnings |
| [Local Signing (Python SDK)](docs/topics/signing-local-python.md) | Keeping media on your machine with `trufo[local-sign-only]` / `trufo[local-full]` |
| [Local Signing (Docker)](docs/topics/signing-local-docker.md) | Self-hosted HTTP sidecar (`ghcr.io/trufo-ai/trufo-local`) for any language |
| [Storage Options and Privacy](docs/topics/storage-options.md) | `skip_manifest_storage`, thumbnails, EU residency, soft-binding storage, remote manifests |
| [C2PA Manifests, Actions, and Assertions](docs/topics/c2pa-manifests.md) | Manifest settings, created vs. gathered, actions, digital source types, software agents, C2PA/CAWG & custom assertions |
| [AI Labeling](docs/topics/ai-labeling.md) | Registering AI systems, `ai_system` assertions, `signed_input_policy` |
| [CAWG Identity and Metadata](docs/topics/cawg-identity.md) | `cawg_identity`, `cawg_metadata`, `cawg_training` |
| [Ingredients and Redaction](docs/topics/ingredients-and-redaction.md) | Declaring source assets, action histories, redacting assertions |
| [Watermarking and Recovery](docs/topics/watermarking.md) | Integrated watermarking, standalone `/bind/*`, recovery, content records |
| [Certificates](docs/topics/certificates.md) | Dummy certs, test flow, production EST enrollment (`c2pa-l1` / `c2pa-l2`), KMS, rotation, revocation |
| [Assurance Level 2 Evidence](docs/topics/level-2-evidence.md) | Hardware-backed keys and attestation evidence for `c2pa-l2` on AWS, Google, and Android |
| [Timestamping and OCSP](docs/topics/timestamping.md) | RFC 3161 timestamping (`tsa.trufo.ai`), OCSP stapling (`ocsp.trufo.ai`), `c2pa-rs` & OpenSSL wiring |
| [Verification](docs/topics/verification.md) | Verifying signed assets and recovered manifests in local & CI pipelines |
| [Error Handling, Warnings, and Retries](docs/topics/error-handling.md) | Exceptions, `TrufoServerWarning`, retry/idempotency rules, async task recovery |

### Reference (normative specifications)

- [Platform API](docs/reference/platform-api.md)
- [Account, Organization, and Billing API](docs/reference/account-and-org-api.md)
- [Signing API](docs/reference/signing-api.md)
- [Actions and Assertions](docs/reference/actions-and-assertions.md)
- [Watermarking and Content API](docs/reference/watermarking-api.md)
- [Certificates, TSA, and OCSP API](docs/reference/certificates-api.md)
- [Media Format Support](docs/reference/media-formats.md)
- [CLI Reference](docs/reference/cli.md)
- [Deprecations](docs/reference/deprecations.md)
