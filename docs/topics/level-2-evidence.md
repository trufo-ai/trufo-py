# Assurance Level 2 Evidence

Create a hardware-backed key and its attestation evidence, and enroll a `c2pa-l2` certificate with them. This is sample code to adapt to your own enclave, container, or app.

> **Note:** For the whole path, including versions and PV, see [Assurance Level 2](../guides/5-c2pa-certificates.md#5-assurance-level-2). For what the CA checks, see [Assurance Level 2 evidence](../reference/certificates-api.md#assurance-level-2-evidence).

You need a test product with your setup, a [version](../reference/certificates-api.md#versions-gproductversion) with the values of your build, an instance, and a credential.

---

## 1. Request the CSR JWT and the Challenge

Name the version that is running. The challenge goes into the evidence as it is, 43 ASCII characters that you do not decode. Complete the steps below within 5 minutes, while the CSR JWT is valid.

```python
import time

import jwt
import requests

# in production, https://api.trufo.ai and https://ca.trufo.ai
API_URL = "https://test.api.trufo.ai"
CA_URL = "https://test.ca.trufo.ai"

now = int(time.time())
client_assertion = jwt.encode(
    {"iss": "gpi_...", "sub": "gpic_...", "aud": "trufo-ra", "iat": now, "exp": now + 60},
    instance_key,  # the registered P-256 key: PEM, AWSKMSPrivateKey, or GCPKMSPrivateKey
    algorithm="ES256",
)
response = requests.post(
    f"{API_URL}/ra/c2pa/csr-jwt",
    json={"client_assertion": client_assertion, "leaf_type": "c2pa-l2", "version": "1.4.0"},
    timeout=30,
)
if response.status_code != 200:
    raise RuntimeError(response.text)
csr_jwt = response.json()["csr_jwt"]
challenge = response.json()["challenge"]
```

---

## 2. Create the Key and the Evidence

Create a new key for each certificate, then the CSR, then the evidence.

### AWS Nitro Enclave

Inside the enclave, create the KMS key and the CSR. `key_policy` is your own key policy, in JSON, with the `statement` from [`GET /gproduct/aws-key-policy`](../reference/certificates-api.md#assurance-level-2-evidence).

```python
import hashlib
import time

import boto3
from trufo.crypt.kms import AWSKMSPrivateKey
from trufo.crypt.tca_certs import build_csr

kms = boto3.client("kms")
key = kms.create_key(KeySpec="ECC_NIST_P384", KeyUsage="SIGN_VERIFY", Policy=key_policy)
kms_key_arn = key["KeyMetadata"]["Arn"]

# a new key can take a few seconds to be found
while True:
    try:
        csr_der = build_csr(AWSKMSPrivateKey(kms, kms_key_arn))
        break
    except kms.exceptions.NotFoundException:
        time.sleep(1)

csr_sha256 = hashlib.sha256(csr_der).digest()
```

Then get the `attestation_document` for the challenge and `csr_sha256` from the Nitro Secure Module, here in Rust with the crates `aws-nitro-enclaves-nsm-api` and `serde_bytes`:

```rust
use aws_nitro_enclaves_nsm_api::api::{Request, Response};
use aws_nitro_enclaves_nsm_api::driver::{nsm_exit, nsm_init, nsm_process_request};
use serde_bytes::ByteBuf;

fn attestation_document(challenge: &str, csr_sha256: &[u8; 32]) -> Vec<u8> {
    let fd = nsm_init();
    let response = nsm_process_request(
        fd,
        Request::Attestation {
            nonce: Some(ByteBuf::from(challenge)),
            user_data: Some(ByteBuf::from(csr_sha256)),
            public_key: None,
        },
    );
    nsm_exit(fd);
    match response {
        Response::Attestation { document } => document,
        other => panic!("{other:?}"),
    }
}
```

Pass the document back to Python for the evidence:

```python
import base64

evidence = {
    "attestation_document": base64.b64encode(attestation_document).decode(),
    "enclave_role_arn": "arn:aws:iam::<account>:role/<role>",  # role of the parent instance
    "kms_key_arn": kms_key_arn,
}
```

### Google Confidential Space

Inside the workload container, create a version of your Cloud HSM key, and the CSR:

```python
import hashlib
import http.client
import json
import socket
import time

from google.cloud import kms
from trufo.crypt.kms import GCPKMSPrivateKey
from trufo.crypt.tca_certs import build_csr

client = kms.KeyManagementServiceClient()
# key_name: a key with protection level HSM, EC_SIGN_P384_SHA384 or EC_SIGN_P256_SHA256
kms_key_version = client.create_crypto_key_version(
    request={"parent": key_name, "crypto_key_version": {}}
).name
while True:
    key_version = client.get_crypto_key_version(request={"name": kms_key_version})
    if key_version.state == kms.CryptoKeyVersion.CryptoKeyVersionState.ENABLED:
        break
    time.sleep(1)

csr_der = build_csr(GCPKMSPrivateKey(client, kms_key_version))
```

Then get the attestation token from the launcher, with the challenge and the hash of the CSR as its nonces, in this order:

```python
launcher = http.client.HTTPConnection("localhost")
launcher.sock = socket.socket(socket.AF_UNIX)
launcher.sock.connect("/run/container_launcher/teeserver.sock")
token_request = {
    "audience": CA_URL,
    "token_type": "OIDC",
    "nonces": [challenge, hashlib.sha256(csr_der).hexdigest()],
}
launcher.request(
    "POST", "/v1/token", json.dumps(token_request), {"Content-Type": "application/json"}
)
response = launcher.getresponse()
token = response.read().decode()
if response.status != 200:
    raise RuntimeError(token)

evidence = {
    "attestation_token": token,
    "kms_key_version": kms_key_version,
    # the CA takes the format by its name, not its number
    "hsm_attestation": json.loads(
        kms.KeyOperationAttestation.to_json(
            key_version.attestation, use_integers_for_enums=False
        )
    ),
}
```

### Android Key Attestation

Each installation of the app is an instance, with its instance key in Keystore; your server registers its public key ([Automation](../guides/5-c2pa-certificates.md#automation)). The app makes the requests of steps 1 and 3. It signs the client assertion with its instance key, here with `com.nimbusds:nimbus-jose-jwt`:

```kotlin
val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
val now = System.currentTimeMillis()
val claims = JWTClaimsSet.Builder()
    .issuer("gpi_...")
    .subject("gpic_...")
    .audience("trufo-ra")
    .issueTime(Date(now))
    .expirationTime(Date(now + 60_000))
    .build()
val jwt = SignedJWT(JWSHeader(JWSAlgorithm.ES256), claims)
jwt.sign(ECDSASigner(keyStore.getKey("instance", null) as PrivateKey, Curve.P_256))
val clientAssertion = jwt.serialize()
```

With the challenge, create the signing key, then the CSR, here with `org.bouncycastle:bcpkix-jdk18on`:

```kotlin
val generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")
// a new alias per request: the key in use stays until its successor has a certificate
val alias = "c2pa-" + UUID.randomUUID()
generator.initialize(
    KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_SIGN)
        .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
        .setDigests(KeyProperties.DIGEST_SHA256)
        .setAttestationChallenge(challenge.toByteArray())
        .setDevicePropertiesAttestationIncluded(true) // only for a version limited to devices
        .build()
)
val keyPair = generator.generateKeyPair()

val csrDer = JcaPKCS10CertificationRequestBuilder(X500Name("CN=c2pa"), keyPair.public)
    .build(JcaContentSignerBuilder("SHA256withECDSA").build(keyPair.private))
    .encoded

val attestationChain = keyStore.getCertificateChain(alias)
    .map { Base64.encodeToString(it.encoded, Base64.NO_WRAP) }

// the body of the request in step 3
val body = JSONObject()
    .put("csr", Base64.encodeToString(csrDer, Base64.NO_WRAP))
    .put("evidence", JSONObject().put("attestation_chain", JSONArray(attestationChain)))
```

---

## 3. Enroll

Send the CSR and the evidence to the CA. If a check fails, the response names it.

```python
import base64

import requests
from trufo.crypt.tca_certs import extract_cert_chain

response = requests.post(
    f"{CA_URL}/.well-known/est/c2pa-l2/simpleenroll",
    auth=("", csr_jwt),
    json={"csr": base64.b64encode(csr_der).decode(), "evidence": evidence},
    timeout=60,
)
if response.status_code != 200:
    raise RuntimeError(response.text)
cert_chain_pem = extract_cert_chain(response.content)
```

---

## Reference

- Versions, evidence, and what the CA checks: [Certificates, TSA, and OCSP API](../reference/certificates-api.md#assurance-level-2-evidence)
- Rotation, revocation, and limits: [Certificates](certificates.md#rotation-and-revocation)
