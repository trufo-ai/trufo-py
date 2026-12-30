# 5. C2PA Certificates

Obtain and operate C2PA Claim Signing certificates from Trufo Certificate Authority (TCA) for an in-house C2PA Generator Product you run yourself (`c2pa-rs`, `c2patool`, desktop or mobile app, or firmware on a camera or edge device). If Trufo signs for you (Managed Signing, Cloud or Local mode), Trufo manages certificates automatically and you can skip this guide.

The path has three tracks:

| Track | Purpose | Requires |
| --- | --- | --- |
| Dummy certificate | A structurally valid certificate carrying your company and product name, for C2PA conformance applications | Nothing |
| Test Flow | Rehearse the full instance, credential, Enrollment over Secure Transport (EST), Online Certificate Status Protocol (OCSP), and revocation pipeline | Trufo account, MFA, owner/admin role |
| Production | Certificates that chain to the Trufo C2PA Root CA | Organization Validation (OV), C2PA Conformance, Product Validation (PV), and a C2PA Certificate plan |

Nothing from the dummy or Test Flow tracks carries over to production.

---

## 1. Get a Dummy Certificate for Conformance Testing

No account is required. Dummy certificates use `c2pa-l1-test`, the Assurance Level 1 dummy leaf type, and are enrolled on `https://ca.trufo.ai` (not `test.ca.trufo.ai`, which serves the Test Flow).

```python
from pathlib import Path

from trufo import generate_keypair, request_c2pa_dummy_cert
from trufo.crypt.algorithms import SigningAlgorithm

leaf_priv_pem, _ = generate_keypair(SigningAlgorithm.ES384)

cert_chain_pem = request_c2pa_dummy_cert(
    org_name="Example Corp",
    common_name="Example Camera",
    private_key_signer=leaf_priv_pem,
    country="US",  # required; the CA refuses an enrollment without it
)
Path("dummy_leaf.key").write_bytes(leaf_priv_pem)  # dev/test only; use KMS/HSM in production
Path("dummy_cert_chain.pem").write_bytes(cert_chain_pem)
```

**Checkpoint:** inspect the issued certificate with `openssl x509 -in dummy_cert_chain.pem -subject -issuer -dates -noout` — `CN` should start with `[TESTING] Example Camera` and chain to **TCA Test Root CA**.

- Dummy certificates chain to **TCA Test Root CA** (`https://test.ca.trufo.ai/root-ca.crt`), which public validators do not trust. Add it as a local trust anchor to verify them ([Verification](../topics/verification.md#2-verifying-test-host-assets-in-ci)).
- They are not listed, not revocable, and not covered by OCSP.
- `c2pa-l2-test` is disabled.
- For test timestamps, use `https://test.tsa.trufo.ai/` ([6. Timestamps and OCSP](6-timestamps-and-ocsp.md)).

Non-Python callers can mint the dummy CSR JWT themselves; see [CSR JWT Format](../reference/certificates-api.md#csr-jwt-format-hs256-300s-lifetime).

---

## 2. Rehearse Enrollment with the Test Flow

Test Flow and Production share the same PKI hierarchy and two-keypair enrollment model:

```text
Product (gp_...)                     Approved via PV (or created in Test view)
└── Instance (gpi_...)               One per independent key holder / KMS / HSM partition
    ├── Credential (gpic_...)        Instance key (max 2 active) — authenticates to RA (api.trufo.ai)
    └── Leaf certificate             Fresh leaf key per enrollment (max 3 active) — enrolled on EST (ca.trufo.ai)
```

**Lifecycle:** enroll leaf → staple OCSP → rotate at 60–75% of lifetime with a fresh leaf key → revoke old leaf (`superseded`). The **instance key** authenticates your enrollment service to the Registration Authority (`POST /ra/c2pa/csr-jwt`, via a signed `client_assertion` JWS) to mint a 300-second CSR JWT; the **leaf key** signs the PKCS#10 CSR submitted to EST and signs your C2PA manifests.

Test Flow runs on `test.api.trufo.ai`, `test.ca.trufo.ai`, `test.ocsp.trufo.ai`, and `test.tsa.trufo.ai`. It skips OV, PV, and plan checks. The steps below are for `c2pa-l1`; for `c2pa-l2`, see [Assurance Level 2](#5-assurance-level-2).

### Prerequisites

Create a Trufo account with MFA, an owner or admin role, and a `trufo-api` key, then run `trufo login` ([2. Trufo Account Setup](2-trufo-account-setup.md)).

Non-Python callers sign in and refresh tokens on `https://api.trufo.ai`, then send the access token to `https://test.api.trufo.ai` ([Session hosts](2-trufo-account-setup.md#session-hosts)).

### Steps

1. In [app.trufo.ai/tca/certs/c2pa](https://app.trufo.ai/tca/certs/c2pa), switch to **Test** view and click **Create Test Product**. The name must be at most 54 UTF-8 bytes; the certificate subject becomes `CN=[TESTING] <name>`. Copy the `gp_id`.
2. Create an instance (`POST /gproduct/instance/create`) and register an instance credential (`POST /gproduct/instance/credential/register`). Credentials must be EC P-256 (ES256) or Ed25519 (EdDSA); P-384 is for leaf keys only.
3. Request a CSR JWT from the Registration Authority (`POST /ra/c2pa/csr-jwt` on `test.api.trufo.ai`) and enroll `c2pa-l1` on `https://test.ca.trufo.ai`. `request_c2pa_cert_test()` performs both calls.

   ```python
   from pathlib import Path

   from trufo import create_instance, generate_keypair, register_credential, request_c2pa_cert_test
   from trufo.api.endpoints import TRUFO_API_URL_TEST
   from trufo.crypt.algorithms import SigningAlgorithm
   from trufo.util.credentials import load_session

   session = load_session()  # saved by `trufo login`
   session.base_api_url = TRUFO_API_URL_TEST  # sign-in and refresh stay on api.trufo.ai

   gpi_id = create_instance(session, gp_id="gp_...", name="Test signer")

   instance_priv_pem, instance_pub_pem = generate_keypair(SigningAlgorithm.ES256)
   gpic_id = register_credential(
       session,
       gpi_id=gpi_id,
       label="test-key-1",
       key_algorithm="ES256",
       public_key_pem=instance_pub_pem.decode(),
   )

   leaf_priv_pem, _ = generate_keypair(SigningAlgorithm.ES384)
   cert_chain_pem = request_c2pa_cert_test(
       gpi_id=gpi_id,
       gpic_id=gpic_id,
       instance_key_pem=instance_priv_pem,
       private_key_signer=leaf_priv_pem,
   )
   Path("test_leaf.key").write_bytes(leaf_priv_pem)
   Path("test_cert_chain.pem").write_bytes(cert_chain_pem)
   ```

4. Check OCSP status on `https://test.ocsp.trufo.ai/c2pa` ([Verify OCSP directly with OpenSSL](../topics/timestamping.md#verify-ocsp-directly-with-openssl)).
5. Revoke the certificate on `https://test.api.trufo.ai` (`api.trufo.ai` returns `404 NotFound` for Test Flow certificates), and confirm that OCSP reports it as revoked within about a minute:

   ```python
   certs = session.make_request("/cert/list", {})["certs"]
   serial = certs[0]["serial_number"]
   session.make_request("/cert/revoke", {"serial_number": serial, "revocation_reason": "superseded"})
   ```

---

## 3. Complete the Production Prerequisites

1. **Organization Validation (OV):** submit and get approval ([2. Trufo Account Setup](2-trufo-account-setup.md)).
2. **C2PA Conformance:** complete the [C2PA Conformance Program](https://c2pa.org/conformance/) to obtain your product's C2PA conformance `record_id`.
3. **Plan:** subscribe to the Assurance Level 1 plan for where claim signing runs — `c2pa_cert_lv1_backend`, `c2pa_cert_lv1_distributed`, or `c2pa_cert_lv1_edge`, which matches the PV `implementation` field ([2. Trufo Account Setup](2-trufo-account-setup.md#4-add-billing-and-plans), [Certificates](../topics/certificates.md#production-certificate-enrollment)). For Assurance Level 2 the plan is `c2pa_cert_lv2`.
4. **Product Validation (PV):** submitting PV requires one of the plans above; approval requires active OV. Each organization has one PV draft per assurance level that an owner or admin can prepare via API before submitting in [app.trufo.ai](https://app.trufo.ai):

| Step | Endpoint |
| --- | --- |
| Read the draft | `GET /gproduct/pv/draft` |
| Save fields (only the fields sent are changed; send the full `supporting_files` list when updating it) | `POST /gproduct/pv/draft/save` |
| Upload supporting documents (`multipart/form-data`, max 50 MB; add returned `s3_key` to `supporting_files`) | `POST /gproduct/pv/upload` |
| Discard the draft | `POST /gproduct/pv/draft/discard` |
| Check review status (`status`, `pv_active`, `reviewer_notes`) | `POST /gproduct/pv/status` |

Once an owner or admin submits the PV application in [app.trufo.ai](https://app.trufo.ai) and it is approved, list products with `POST /gproduct/list` (passing `{"oid": "<your-oid>"}`; `{}` returns `422`) to read your production `gp_id` and `validated_expires_at`. Field definitions are in [Certificates API — PV and BPV](../reference/certificates-api.md#product-validation-pv-and-branded-product-validation-bpv-drafts-uploads-and-status).

Enrollment requires OV and PV to remain active (`403 OVNotActive`, `403 PVNotActive`). Track `validated_expires_at` from `POST /gproduct/list` and renew validations before your certificate renewal window. See [Automation](#automation) for monitoring OV and PV expiry from a service.

---

## 4. Enroll, Store Keys, Rotate, and Revoke

### Create an instance and register a credential

Model one instance (`gpi_id`) per independent key holder, such as one per signing service and region, or one per HSM partition. Keep the instance key and leaf keys in a KMS or HSM.

Create the production instance and credential with the same `create_instance()` and `register_credential()` calls as the Test Flow, on the default production session, but use an `AWSKMSPrivateKey` or `GCPKMSPrivateKey` instance key (registering its `public_key_pem`) in place of `generate_keypair()`. See [Create an instance and register a KMS-backed credential](../topics/certificates.md#1-create-an-instance-and-register-a-kms-backed-credential). To provision with a `gproduct-admin` API key instead, send the two HTTP requests in [Automation](#automation).

### Enroll a leaf certificate

Generate a fresh leaf key for every enrollment. We recommend **EC P-384** for new certificates and renewals. EC P-256 is also supported. Reusing a public key returns `409 PublicKeyAlreadyUsed`. The certificate subject Distinguished Name (DN) comes from your OV and PV records.

```python
from pathlib import Path

from trufo import generate_keypair, request_c2pa_cert
from trufo.crypt.algorithms import SigningAlgorithm
from trufo.crypt.tca_certs import LeafType

# From create_instance() / register_credential() on the production session
gpi_id = "gpi_..."
gpic_id = "gpic_..."
instance_key = Path("instance_key.pem").read_bytes()  # prefer AWSKMSPrivateKey / GCPKMSPrivateKey

# Generate a fresh leaf key (or AWSKMSPrivateKey / GCPKMSPrivateKey) per enrollment
leaf_key, _ = generate_keypair(SigningAlgorithm.ES384)

cert_chain_pem = request_c2pa_cert(
    gpi_id=gpi_id,
    gpic_id=gpic_id,
    instance_key_pem=instance_key,
    private_key_signer=leaf_key,
    leaf_type=LeafType.C2PA_L1,
    validity_days=366,
)
Path("c2pa_cert_chain.pem").write_bytes(cert_chain_pem)
```

Production enrollment runs against `https://api.trufo.ai` (RA) and `https://ca.trufo.ai` (EST). For a full script, see [certificates.py](../topics/certificates.py).

Rust, Go, and C clients call the RA and EST endpoints directly; see [Wire notes for Rust, Go, and C clients](../reference/certificates-api.md#wire-notes-for-rust-go-and-c-clients) for JWS signature encoding and PKCS#7 ordering.

### Limits

- **3 active certificates per instance.** A 4th enrollment returns `403`.
- **2 active credentials per instance.** A 3rd registration returns `400`.
- Expired and revoked certificates, and revoked credentials, do not count toward either limit.

### Rotation

1. Enroll the replacement certificate before the current one expires (for example, at 60–75% of its lifetime), with a fresh leaf key.
2. Switch your signer to the new certificate and refresh its stapled OCSP response.
3. Revoke the old certificate with `POST /cert/revoke` (reason `superseded`) or let it expire. Revoking frees a slot immediately.

To rotate an instance credential, register the new credential, move your enrollment job to the new `gpic_id`, then revoke the old one with `POST /gproduct/instance/credential/revoke`. If you rotate certificates more often than every few months, enroll with a shorter `validity_days` so retired certificates age out on their own.

### Emergency revocation

- List active certificates with `POST /cert/list` to look up `serial_number`, then revoke in the dashboard or with `POST /cert/revoke` (reason `key_compromise`, with an optional backdated `revocation_time`). Revocation is permanent.
- Revoking requires an MFA-verified owner or admin session; an API key cannot revoke.
- The OCSP responder reflects the revocation within about 60 seconds, but stapled responses fetched earlier stay valid until their own `nextUpdate` (7 days after `thisUpdate`).

Request and error details: [Certificates (`/cert/list`, `/cert/revoke`)](../reference/certificates-api.md#certificates-certlist-certrevoke). Refreshing stapled responses: [6. Timestamps and OCSP](6-timestamps-and-ocsp.md).

### Automation

A service can renew certificates, provision new signers, and watch validation expiry with no one signed in. Each task needs only the credential below (the API-key endpoints also accept a session):

| Task | Credential |
| --- | --- |
| Request a CSR JWT and enroll or renew a leaf certificate | Instance key, plus a fresh leaf key for the CSR |
| Create instances; register, rotate, and revoke instance credentials | `gproduct-admin` API key |
| List products; read PV, BPV, and OV status | `gproduct-admin` API key |
| List or revoke certificates; save PV drafts; rename or cancel a product | MFA-verified session |

An owner or admin creates the `gproduct-admin` key and replaces it before it expires ([Create API Keys](2-trufo-account-setup.md#5-create-api-keys)). The key covers every product in its organization and can change instances and credentials, so give it only to the services that provision or monitor. `create_instance()` and `register_credential()` take a login session; with the key, call the endpoints over HTTP:

```python
import os

import requests

from trufo.api.endpoints import TRUFO_API_URL


def post(path: str, body: dict) -> dict:
    resp = requests.post(
        TRUFO_API_URL + path,
        headers={"X-API-Key": os.environ["TRUFO_GPRODUCT_ADMIN_API_KEY"]},  # the full key, "gproduct-admin:..."
        json=body,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()
```

**Provision a signer.** Run once per new signer; every call creates another instance. Register the public half of an instance key that already lives in your KMS or HSM:

```python
from pathlib import Path

gpi_id = post("/gproduct/instance/create", {"gp_id": "gp_...", "name": "signer-us-east"})["gpi_id"]
gpic_id = post(
    "/gproduct/instance/credential/register",
    {
        "gpi_id": gpi_id,
        "public_key_pem": Path("instance_key_public.pem").read_text(),
        "key_algorithm": "ES256",
    },
)["gpic_id"]
```

Store `gpi_id` and `gpic_id` with the signer's configuration. From there, `request_c2pa_cert()` enrolls and renews as in [Enroll a leaf certificate](#enroll-a-leaf-certificate), authenticating with the instance key alone.

**Watch validation expiry.** Run on a schedule. Enrollment returns `403 OVNotActive` or `403 PVNotActive` once a validation lapses:

```python
ov = post("/org/ov/status", {})
print("OV", ov["ov_active"], ov["validated_expires_at"])
for product in post("/gproduct/list", {"oid": ov["oid"]})["gproducts"]:
    print(product["gp_id"], product["pv_active"], product["validated_expires_at"])
```

Alert well before the earliest `validated_expires_at`: a renewal ends with an owner or admin submitting it in [app.trufo.ai](https://app.trufo.ai), followed by review.

To rehearse provisioning in the Test Flow, send the two provisioning requests to `https://test.api.trufo.ai` with a test product's `gp_id`. The test host has no validation endpoints. Endpoint details: [Registration Authority](../reference/certificates-api.md#registration-authority-trufo-api).

---

## 5. Assurance Level 2

The certificate key is hardware-backed, and each request proves which build is running. Supported setups: AWS Nitro Enclave with KMS, Google Confidential Space with Cloud HSM, and Android Key Attestation. For others, contact [support@trufo.ai](mailto:support@trufo.ai).

1. **Rehearse:** in the **Test** view of [app.trufo.ai/tca/certs/c2pa-l2](https://app.trufo.ai/tca/certs/c2pa-l2), create a test product with your setup, add a version, an instance, and a credential, and request a certificate from your real build ([sample code](../topics/level-2-evidence.md)).
2. **PV:** choose the setup, select that test certificate as the sample, and attach the Security Architecture Document you submitted to the C2PA and, on AWS and Google, the access policy of the signing key.
3. **Versions:** add each release before it requests certificates. Once PV is approved, a version is active at once unless it names a new account, project, or app identity, which we review first.
4. **Enroll:** the same two calls as at Level 1, with the additions below. An instance keeps its credential when the version changes; it requests a new certificate after each upgrade.

| | Level 1 | Level 2 |
| --- | --- | --- |
| **Before you start** | Product, instance, credential | The same, **and a version for each release** |
| **1. `POST /ra/c2pa/csr-jwt`** | | |
| Request | `client_assertion`, `leaf_type` | The same, **and `version`** |
| Response | `csr_jwt` | The same, **and `challenge`** |
| **2. `POST /.well-known/est/{leaf_type}/simpleenroll`** | | |
| Authentication | `csr_jwt` as the Basic password | The same |
| Request | CSR | The same, **and `evidence`, in JSON** |
| What the CA checks | `csr_jwt`, CSR | The same, **and hardware evidence of the running build, the key, and the platform** |
| Response | Certificate chain | The same |
| **Maximum validity** | 366 days | **90 days** |

The C2PA is still developing its Level 2 requirements. If they change, the evidence we accept may also change, including for products already approved.

The Python SDK enrolls `c2pa-l1`; for `c2pa-l2`, call the endpoints directly, as in [Assurance Level 2 Evidence](../topics/level-2-evidence.md): [Versions](../reference/certificates-api.md#versions-gproductversion), [`/ra/c2pa/csr-jwt`](../reference/certificates-api.md#post-rac2pacsr-jwt), [Assurance Level 2 evidence](../reference/certificates-api.md#assurance-level-2-evidence).

---

## Next Steps

- **Required for production manifests:** add RFC 3161 timestamps and OCSP stapling to your signer in [6. Timestamps and OCSP](6-timestamps-and-ocsp.md).
- Optional: sign `cawg.identity` assertions under your organization's verified identity ([7. CAWG Identity](7-cawg-identity.md)), or add durable watermarks ([8. Watermarking with Pawprint](8-watermarking-with-pawprint.md)).

## Reference

- [Certificates](../topics/certificates.md) and [certificates.py](../topics/certificates.py)
- [Assurance Level 2 Evidence](../topics/level-2-evidence.md)
- [Certificates, TSA, and OCSP API](../reference/certificates-api.md)
- [Verification](../topics/verification.md)
