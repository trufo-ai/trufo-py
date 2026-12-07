# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.4.3] — 2026-12-07

### Added

- `wm_strength` on the watermark action, `bind_watermark()` (`POST /bind/watermark`) and `watermark_media()`:
  `"default"`, or `"light"` for PawPrint Light, for audio that needs to be high-fidelity. See
  [`wm_strength`](docs/topics/watermarking.md#wm_strength).
- In Local mode, `wm_strength` needs trufo-provenance 2.4.3 or later, which the `local-sign-only` and
  `local-full` extras now require.
- `POST /tasks/list` lists your organization's queued and running tasks. See
  [`POST /tasks/list`](docs/reference/signing-api.md#post-taskslist).

### Changed

- The [C2PA Certificates guide](docs/guides/5-c2pa-certificates.md#automation) now shows how to
  provision signer instances and monitor validation with a `gproduct-admin` key, and which credentials
  certificate enrollment and revocation require. The key example moved there from the certificates API
  reference.

## [2.4.2] — 2026-12-01

### Added

- A `gproduct-admin` API key can list generator products, read product details, and check PV, BPV, and OV status (`/gproduct/list`,
  `/gproduct/info`, `/gproduct/pv/status`, `/gproduct/bpv/status`, `/org/ov/status`), so a server can
  monitor validation expiry without a login session. On `/org/ov/status` a key receives only `oid`, `status`,
  `ov_active`, and `validated_expires_at`.
- C2PA validators can use a watermark ID to resolve an active, committed `per_embed` binding,
  without authentication, through the C2PA Soft Binding Resolution API at
  `https://c2pa.trufo.ai/v1`. It serves manifest stores that Trufo hosts and returns the endpoint
  for those hosted elsewhere. See
  [C2PA Soft Binding Resolution API](docs/reference/watermarking-api.md#c2pa-soft-binding-resolution-api).
- `c2pa_metadata` accepts the `Iptc4xmpCore` prefix and 18 more C2PA 2.4 Appendix B fields:
  `Iptc4xmpCore:Scene`, `dc:created`, `dc:modified`, `dc:title` and, under `exifEX`,
  `Acceleration`, `CameraElevationAngle`, `CameraFirmware`, `CompositeImage`, `Humidity`,
  `ImageEditingSoftware`, `ImageUniqueID`, `MetadataEditingSoftware`, `Pressure`,
  `RAWDevelopingSoftware`, `SourceExposureTimesOfCompositeImage`,
  `SourceImageNumberOfCompositeImage`, `Temperature`, and `WaterDepth`. See
  [`c2pa_metadata`](docs/reference/actions-and-assertions.md#c2pa_metadata).
- In Local mode, these fields need trufo-provenance 2.4.2 or later.

### Changed

- When `crop` or `trim` changes the media, its `c2pa.cropped` or `c2pa.trimmed` action records
  `digitalSourceType` `http://cv.iptc.org/newscodes/digitalsourcetype/algorithmicMedia`; previously
  it declared no source type. The actions recorded by `resize`, `transcode`, and `repackage` still
  omit it. In Local mode, this needs trufo-provenance 2.4.2 or later.

### Fixed

- The certificates and organization API references now show which endpoints accept a `gproduct-admin`
  key; the instance and credential endpoints already did.
- A signed PDF attaches its manifest in the form ISO 32000-2 defines (`/Type /Filespec`, and an
  embedded file stream with `/Type /EmbeddedFile`, `/Subtype` and `/Params`); strict PDF checkers
  rejected the earlier form. In Local mode, this needs trufo-provenance 2.4.2 or later.

## [2.4.1] — 2026-11-29

### Added

- C2PA signing keeps a manifest that the input, or an ingredient's media, only references
  by URL: Trufo fetches it from an allowed host, `cai-manifests.adobe.com` by default,
  validates it against the file and embeds it in the signed file, which no longer carries
  the reference. `RemoteManifestSettings` (`trufo.c2pa`) turns fetching off or replaces
  the hosts in Local mode. See
  [Remote manifests](docs/reference/actions-and-assertions.md#remote-manifests).
- In Local mode, this needs trufo-provenance 2.4.1 or later.

### Changed

- A file whose manifest is only referenced by URL is no longer refused under
  `signed_input_policy` or `signed_ingredient_policy` `auto`. When the manifest is not
  fetched, the file is signed with the manifest recorded as inaccessible; `keep` refuses
  it with `RemoteManifestUnavailable`.
- `load_session` persists refreshed tokens atomically via private temporary files, and
  loopback login reports the actual callback outcome.
- Restructured documentation into end-to-end guides (`docs/guides/`), topic guides
  (`docs/topics/`), and API references (`docs/reference/`).

### Fixed

- Hardened credential file permissions, refresh persistence, loopback state verification,
  and Local warning emission (`TrufoServerWarning`), and removed duplicate watermark
  validation warnings in `trufo-local`.

## [2.4.0] — 2026-11-23

### Added

- Management organizations handle billing and manage people across their sub-organizations.
  The owner of a standalone organization can create a management organization and keep
  the existing organization as its first sub-organization, with its members, API keys
  and signing history. See
  [Organizations, People and Roles](docs/quickstart/7_organizations.md).
- C2PA signing and validation of ANI animated cursors
  (`application/x-navi-animation`).
- In Local mode, this needs trufo-provenance 2.4.0 or later; an older engine
  refuses it.
- The `resize` action (`TrufoAction.RESIZE`): resizes an image or a video
  proportionally to a width, a height or both, as displayed, and records
  `c2pa.resized.proportional`. See [`resize`](docs/api/api_c2pa.md#resize).
- The `crop` action (`TrufoAction.CROP`): keeps a rectangle of an image or a
  video's picture, as displayed, and records `c2pa.cropped`. See
  [`crop`](docs/api/api_c2pa.md#crop).
- The `trim` action (`TrufoAction.TRIM`): keeps a span of audio or video, cut
  exactly, and records `c2pa.trimmed`. See [`trim`](docs/api/api_c2pa.md#trim).
- The `repackage` action (`TrufoAction.REPACKAGE`): moves a video's streams into
  MP4 or MOV without re-encoding them, and records `c2pa.repackaged`. Like
  `transcode`, it cannot be combined with a request that signs the file as newly
  created. See [`repackage`](docs/api/api_c2pa.md#repackage).
- `transcode` takes `quality`, `video_codec`, `audio_codec`, `crf` and
  `audio_bitrate`. If the input format is a supported target, you can omit
  `target_mime_type` to apply settings in that format. See [`transcode`](docs/api/api_c2pa.md#transcode).
- In Local mode, the four new actions and these parameters need trufo-provenance
  2.4.0 or later; an older engine is refused with `400 UnsupportedSDKVersion`.
- What each action accepts and keeps of a file, per format. See
  [Media actions](docs/api/media_format_support.md#media-actions).
- A response warning when a media action changes the file after a watermark was
  embedded; place the `watermark` action last. See
  [Response warnings](docs/api/api_c2pa.md#response-warnings).

### Changed

- Local-engine extras require trufo-provenance 2.4.x.
- `transcode` writes JPEG, WebP and AVIF at quality 90 by default (previously 75,
  80 and 75), AAC and MP3 at 192 kbit/s, also audio re-encoded inside a video, and
  WAV at the source's bit depth in 16, 24 or 32 bits, 8-bit as 16-bit (previously
  16-bit).
- `transcode` copies each stream that already is what was asked, and records
  `c2pa.repackaged` when it re-encoded nothing, such as MOV with H.264 and AAC into
  MP4. A file that already is what was asked is left as it is, and nothing is
  recorded; previously every file was re-encoded and recorded as
  `c2pa.transcoded`.
- `transcode` keeps the color profile, EXIF, XMP, resolution, comments and every
  stream where the target holds them. Metadata the output does not keep is dropped,
  and the response warning `The '<action>' action did not keep: <items>.` names all
  of it; previously most of it was dropped without notice, and a video kept one
  video and one audio stream.
- A parameter an action does not take, or a value it does not accept for the file
  or its target, returns `400 InvalidActionParameter`; previously an unknown
  parameter was ignored, and `transcode` without `target_mime_type` failed with
  500. A target in another media class returns the same code.
- `transcode` refuses what the target cannot hold without a visible loss, such as
  a transparent image into JPEG (previously the transparency was dropped), and
  inputs outside the documented ones, such as DNG, multipage TIFF, HEIC or HEIF
  with HDR or more than one picture, and video whose timecode track is not
  continuous and aligned with the video (previously converted), with
  `400 Unsupported Format Error`.
- A `watermark` action is judged on the file it embeds into: after a `transcode` or
  `repackage`, on the target's type, where previously it was judged on the upload's.
  An AVI transcoded or repackaged into MP4 can now be watermarked.
- Under `signed_input_policy` `auto`, a request with an `ai_system` entry whose
  input's C2PA manifest is camera-captured or human-created returns `400` (`The
  input carries a C2PA manifest whose source class is …`) whatever its actions;
  previously a `redact` or `transcode` action kept the input, with the notice
  `…so Trufo kept it for the requested <action> action; …`, which is gone. To
  process such a file, leave out `ai_system` or set `signed_input_policy` to
  `keep`. See [Signed inputs and ingredients](docs/api/api_c2pa.md#signed-inputs-and-ingredients).
- A `parentOf` ingredient without `action_history`, with
  `manifest_settings.all_actions_included` set to true, returns `400` (`Conflict:
  'all_actions_included' cannot be true when a 'parentOf' ingredient has no
  'action_history'. …`); previously it was signed with `allActionsIncluded` true.
  Declare the actions between the parent and the input, or leave
  `all_actions_included` unset. See [`ingredient`](docs/api/api_c2pa.md#ingredient).
  In Local mode, this applies from trufo-provenance 2.4.0; an older engine signs
  such a request.

### Removed

- The undocumented `image/jxl` and `image/x-adobe-dng` `transcode` targets.

### Fixed

- [Local mode with the Python SDK](docs/local/python.md#requirements) did not list
  `heif-enc` 1.20.0 or newer, with its HEVC and AV1 encoder plugins, which watermarking
  HEIC, HEIF or AVIF with `trufo[local-full]` needs.

## [2.3.2] — 2026-11-18

### Added

- An ingredient's `action_history` accepts `c2pa.transcoded` and
  `c2pa.repackaged`, for a conversion made before signing; neither needs a
  `digitalSourceType`. See [`ingredient`](docs/api/api_c2pa.md#ingredient).
- In Local mode, this needs trufo-provenance 2.3.2 or later; an older engine
  refuses it.
- `POST /cert/list` returns `trufo_managed`, `true` for a certificate whose key
  Trufo holds. See [Certificates](docs/api/api_certs.md#certificates).

### Changed

- Local-engine extras require trufo-provenance 2.3.2.
- The `transcode` action accepts an input without a C2PA manifest. On a request
  that signs the file as newly created it returns `400 Conflict`;
  `400 MissingInputManifest` is gone. See
  [`transcode`](docs/api/api_c2pa.md#transcode).
- The Trufo-managed CAWG interim certificate (`org_interim`) cannot be revoked
  through `POST /cert/revoke`, which returns `400 NotRevocable`; its `revocable`
  is `false`.

## [2.3.1] — 2026-11-15

### Added

- The `c2pa_metadata` assertion (`UserAssertion.C2PA_METADATA`): standard asset
  metadata, such as camera details, as a gathered `c2pa.metadata` assertion. See
  [`c2pa_metadata`](docs/api/api_c2pa.md#c2pa_metadata).
- An `inputTo` ingredient can embed its content, such as a prompt, as base64
  `data` with its `format`, up to 64 KB once decoded. Anyone with the signed file
  can read it. See [`ingredient`](docs/api/api_c2pa.md#ingredient).
- A `creation` assertion accepts a `description`.
- `cawg_metadata` accepts the `plus`, `schema`, `xmpDM` and `xmpRights`
  namespaces.
- In Local mode, each addition above needs trufo-provenance 2.3.1 or later; an
  older engine refuses it. See [Local mode](docs/api/api_c2pa.md#local-mode).
- Watermarking supports WAV and FLAC audio with up to eight speaker channels,
  such as 5.1 and 7.1. See
  [Media format support](docs/api/media_format_support.md#audio-and-video-restrictions).

### Changed

- Local-engine extras require trufo-provenance 2.3.1; `local-full` includes
  trufo-pawprint 0.6.2 through that dependency.
- A `c2pa.translated` action in an ingredient's `action_history` requires
  `parameters` with `sourceLanguage` and `targetLanguage`
  (`400 InvalidTranslationLanguages`); it was previously accepted without them.
  `parameters` on any other action returns `400 UnsupportedActionParameters`.
- A second `cawg_metadata` or `cawg_training` assertion returns
  `400 DuplicateAssertion`; previously the last one was kept. A second
  `ai_system` or `creation` assertion returns the same code.
- A `custom` assertion whose label ends in `.metadata` requires an `@context`;
  without one, the API returns `400 InvalidMetadataContext`. Such assertions and
  `cawg_metadata` are written as JSON, as the C2PA and CAWG specifications require
  for metadata; they were previously written as CBOR. The `cawg_metadata`
  `@context` refusals now start with `InvalidMetadataContext:`.
- An ingredient's `action_history` accepts only the C2PA actions listed under
  [`ingredient`](docs/api/api_c2pa.md#ingredient); others, such as the
  deprecated `c2pa.copied` or `c2pa.watermarked.bound`, return `400`.
- `422` field errors carry only `type`, `loc` and `msg`; they no longer echo the
  request's `input` or `ctx`.

### Deprecated

- `sign_c2pa`, `sign_c2pa_test`, `sign_c2pa_distributed`, and
  `sign_c2pa_distributed_test`: use `sign_c2pa_cloud`, `sign_c2pa_cloud_test`,
  `sign_c2pa_local`, and `sign_c2pa_local_test`.
- The old names above stay importable until the next major release. A star import
  no longer brings them.

### Fixed

- `POST /c2pa/software-agent/add`, `POST /c2pa/ai-disclosure/add` and
  `POST /ai-system/add` return `400` for an invalid map; they returned `500`.
- A file upload or other non-JSON body sent to a JSON endpoint returns `422`;
  one that was not valid UTF-8 returned `500`.

## [2.3.0] — 2026-11-13

### Added

- `WatermarkSettings` and `WatermarkProfile` for local watermark embedding with
  `watermark_media` and the distributed signing helpers. `default` uses CPU FP32;
  `fast` permits supported CPU BF16 and four-frame video interpolation, trading
  robustness for CPU throughput. CUDA selection remains automatic. Settings stay
  local and require an explicit watermark action when signing. See
  [Local Watermark Settings](docs/local/python.md#local-watermark-settings) for
  platform behavior and measured tradeoffs.
- `skip_manifest_storage` on `sign_c2pa`, `submit_c2pa_sign`, `sign_c2pa_test`,
  `sign_c2pa_distributed` and `sign_c2pa_distributed_test`: ask Trufo not to
  store a copy of the signed manifest. A per-embed watermark refuses it
  (`400 ManifestStorageRequired`). See
  [`POST /c2pa/sign`](docs/api/api_c2pa.md#post-c2pasign).
- `bind_commit` and `bind_commit_test` re-emit the server's `warnings` as
  `TrufoServerWarning`.
- `request_c2pa_cert` and `request_c2pa_cert_test` accept the instance key as an
  `ec.EllipticCurvePrivateKey`, such as a key held in a KMS. `AWSKMSPrivateKey` and
  `GCPKMSPrivateKey` in `trufo.crypt.kms` wrap AWS KMS and Google Cloud KMS keys. See
  [Keep the instance key in a KMS](docs/quickstart/1_certs.md#keep-the-instance-key-in-a-kms).

### Changed

- Local-engine extras require trufo-provenance 2.3.
- A C2PA action in an ingredient's `action_history`, created or gathered,
  requires a `digitalSourceType` unless
  [exempt](docs/api/api_c2pa.md#assertions); without one, the API returns
  `400 MissingDigitalSourceType`. A created action without one previously
  returned `403 C2PACreatedUserAssertionsNotAuthorized`.
- Local mode with the Python SDK supports CPython 3.10 to 3.15; watermark
  embedding needs 3.12 or later, and JPEG XL signing 3.12 or earlier.
- `bind_commit` accepts a per-AI-system bind: the commit is optional but
  recommended, and a manifest without a `c2pa.watermarked.unbound` action commits
  with a warning. It previously returned `400 InvalidWid`.
- `bind_commit` commits a per-embed manifest that does not declare its watermark
  and emits a `TrufoServerWarning`; it previously returned `400`.
- The [AI system endpoints](docs/api/api_c2pa.md#ai-systems) accept
  `watermark-prod` and `watermark-test` keys as well as C2PA signing keys.

### Removed

- Customer-hosted manifests (suspended): `bind_commit` and `bind_commit_test` no
  longer take `manifest_id` or `manifest_endpoint`. To host manifests in your own
  C2PA manifest store, contact support@trufo.ai.

## [2.2.2] — 2026-11-11

### Added

- To try branded signing on the test host without a product, pass
  `branded_gp_id="test"` to `sign_c2pa_test()` or `sign_c2pa_distributed_test()`.
  Signed files carry Trufo's test certificate, which validators report as untrusted.
- To try Local mode on the test host before purchasing a plan, email
  support@trufo.ai with your Organization ID to request SDK download access
  ([Try It on the Test Host](docs/local/python.md#try-it-on-the-test-host)).

## [2.2.1] — 2026-11-08

### Added

- SVG and AVI C2PA generation and validation support in the media-format reference.
- `TaskInfo.error_message`: the server's explanation of a failed task, when one
  applies; `TaskFailedError`'s message includes it.
- `RecoverContentResult.status`: whether your own per-embed record's watermark ID
  is `active` or `inactive`.
- `request_cawg_dummy_cert` accepts keyword-only `country`, the certificate
  subject's country (C). Pass it to either dummy certificate function: the CA
  refuses an enrollment without a country.
- `request_c2pa_cert_test`, which requests a C2PA certificate through the
  [test flow](docs/quickstart/1_certs.md#test-flow), and the test host constants
  `TRUFO_CA_URL_TEST`, `TRUFO_TSA_URL_TEST` and `TRUFO_OCSP_URL_TEST`.
- `request_c2pa_cert` takes keyword-only `trufo_api_url` and `trufo_ca_url`, and
  `est_enroll` takes `trufo_ca_url`. Both default to production.

### Changed

- The certificates enrolled with the public `hello-trufo` secret are now called
  dummy certificates. They are for users who cannot yet get a trusted certificate
  but need a well-formed one to submit their conformance applications. They are
  not listed or revocable, and the same key can be enrolled again.
- A `TrufoSession` with `base_api_url=TRUFO_API_URL_TEST` signs in and refreshes
  its tokens at `TRUFO_API_URL`.
- The `local-sign-only`, `local-full` and `provenance` extras require
  trufo-provenance 2.2.1 or later, which accepts test flow certificates for OCSP
  stapling.

### Deprecated

- `request_c2pa_test_cert`, `request_cawg_test_cert`, and `TEST_HMAC_SECRET`: use
  `request_c2pa_dummy_cert`, `request_cawg_dummy_cert`, and `DUMMY_HMAC_SECRET`.
- `LeafType.C2PA_L1_TEST`, `LeafType.C2PA_L2_TEST`, and
  `LeafType.CAWG_INTERIM_TEST`: use `LeafType.C2PA_L1_DUMMY`,
  `LeafType.C2PA_L2_DUMMY`, and `LeafType.CAWG_INTERIM_DUMMY`. The values, such as
  `c2pa-l1-test`, do not change, but `.name` and `str()` on the old members now
  give the `_DUMMY` names.
- The old names above stay importable until the next major release. A star import
  no longer brings them.

## [2.2.0] — 2026-11-04

### Added

- [AI systems](docs/api/api_c2pa.md#ai-systems) (`TPS_AI_SYSTEM_ADD_PATH`,
  `TPS_AI_SYSTEM_LIST_PATH`, `TPS_AI_SYSTEM_STATUS_PATH`) and the `ai_system`
  entry that labels their output (`UserAssertion.AI_SYSTEM`, `AIInvolvement`).
- [`signed_input_policy`](docs/api/api_c2pa.md#signed-inputs-and-ingredients)
  and `signed_ingredient_policy` on the C2PA signing functions: `auto` (the
  default) or `keep` (`SignedInputPolicy`, `SignedIngredientPolicy`).
- `wid_allocation_mode` (`WatermarkIDAllocationMode`) on the
  [`watermark`](docs/api/api_c2pa.md#watermark) action, `bind_watermark`,
  `submit_bind_watermark` and `bind_reserve`: `per_embed` (the default) or
  `per_ai_system`, the AI system's watermark ID (binds also take `ai_system_id`
  and `ai_involvement`). `RecoverContentResult` adds `wid_allocation_mode`,
  `ai_involvement` and `ai_system`; `ContentRecord` adds `ai_system_wid`.
- `bind_watermark` and `wait_for_task` (watermark tasks) re-emit the server's
  `warnings` as `TrufoServerWarning`; `BindWatermarkTaskResult` has `warnings`.
- A `componentOf` or `inputTo` ingredient can be declared by its `format`, such
  as `video/mp4`, instead of its `media`.
- `action_history` entries accept a `description`, `c2pa.enhanced`,
  `c2pa.mastered`, `c2pa.mixed`, `c2pa.remixed` and custom actions in your
  organization's validated domains.
- The full [`trufo-local`](docs/local/docker.md#choose-an-image) image
  (`2.2-full`), which also embeds watermarks while signing.

### Changed

- Local-engine extras require trufo-provenance 2.2, which uses pillow-heif
  1.8.1+trufo.1, Trufo's build on packages.trufo.ai, instead of pi-heif. It
  bundles libheif 1.23.6, which fixes CVE-2026-84383, and has no x265 encoder.
  After upgrading, `pip uninstall pi-heif` removes the unused package.
- Under the default `auto` policies, C2PA data Trufo cannot read, such as a
  malformed manifest store, is removed with a notice instead of refused (`keep`
  still refuses it). A kept manifest that did not validate or is untrusted gets
  a notice.
- A declared ingredient (one without `media`) is always gathered: `placement:
  "created"` on it returns 400. A `componentOf` ingredient's `media` may be in
  any format with **Yes** under C2PA validate in
  [Media format support](docs/api/media_format_support.md), not only an image.
- At submission, a TASK sign runs the checks a REQUEST runs before processing
  the media: `submit_c2pa_sign` and TASK `sign_c2pa` raise `requests.HTTPError`
  for a refused request instead of `TaskFailedError`, and no task is created.
- Production hosts refuse test keys in Local mode and on the upload link (410);
  use the `_test` helpers, which call the test host.
- Local mode keeps an ingredient's `media` on your machine (sending its SHA-256
  and byte length) and passes on the engine's own notices as a `UserWarning`.

### Deprecated

- The `ai_disclosure` entry (`UserAssertion.AI_DISCLOSURE`) and its endpoints
  (`TPS_C2PA_AI_DISCLOSURE_ADD`, `TPS_C2PA_AI_DISCLOSURE_LIST`) are refused by
  the Trufo API from 2027-01-31; use the `ai_system` entry, which, under the
  default `auto` policy, can refuse a signed camera-captured or human-created
  input. AI disclosure registrations are not converted
  ([migration](docs/quickstart/3_ai_labeling.md#moving-from-ai_disclosure)).
- The watermark `mode` (the action's and the bind functions' `mode=`) and
  `WatermarkMode` are refused by the Trufo API from 2027-01-31; use
  `wid_allocation_mode` (`per_embed` replaces `provenance`).
- `bind_watermark`, `submit_bind_watermark` and `bind_watermark_test` from
  trufo-py 2.1 or earlier are refused by the Trufo API from 2027-01-31; upgrade
  to 2.2.0 before then.
- Local mode with trufo-provenance 2.0.x or earlier (trufo-py 2.0 or earlier) is
  refused by the Trufo API from 2026-12-31, and with 2.1.x (trufo-py 2.1 and
  the trufo-local 2.1 images) from 2027-01-31; upgrade to trufo-py 2.2.0 with
  its local engine extra, or to a
  [2.2 image](docs/local/docker.md#versions-and-upgrades).
- Old endpoint constant names such as `TPS_C2PA_SIGN`: use the `_PATH` names,
  such as `TPS_C2PA_SIGN_PATH`.

## [2.1.0] — 2026-10-25

### Added

- `branded_gp_id` on `sign_c2pa_distributed` and `sign_c2pa_distributed_test`:
  the ID of one of your organization's branded generator products; the content
  is signed as that product. Omit it to sign with Trufo's own C2PA signer.

### Changed

- Local-engine extras require trufo-provenance 2.1.
- Trufo timestamps distributed signatures; distributed signing needs a
  `c2pa-sign-prod` key (`c2pa-sign-test` on the test host) and no `tsa` key.
- First-party source-type marking, and created declarations with
  `branded_gp_id`, work in distributed signing.

### Deprecated

- `tsa_api_key` and `trufo_tsa_url` on `sign_c2pa_distributed` and
  `sign_c2pa_distributed_test`: ignored, with a `DeprecationWarning`.

## [2.0.0] — 2026-10-19

### Added

- `branded_gp_id` on `sign_c2pa`, `submit_c2pa_sign`, and `sign_c2pa_test`: the
  ID of one of your organization's branded generator products; the content is
  signed as that product. Omit it to sign with Trufo's own C2PA signer.
- `request_c2pa_test_cert` accepts keyword-only `country`, the certificate
  subject's country (C), and `record_id`, the product record UUID embedded in
  the certificate.

### Changed

- Local-engine extras require trufo-provenance 2.0.
- First-party source-type marking (`set_source_type` with a first-party AI
  disclosure) requires hosted signing; distributed signing returns
  `400 UnsupportedDistributedFirstPartyAI`.
- Created declarations (creation, `parentOf`, action history, or a created
  placement) require hosted signing with `branded_gp_id`, limited to the source
  types the branded generator product is approved for. A created C2PA action
  requires a `digitalSourceType` unless its action is
  [exempt](docs/api/api_c2pa.md#assertions). Other requests return
  `403 C2PACreatedUserAssertionsNotAuthorized`.

### Deprecated

- `TrufoApiKey`: use `TrufoAPIKey`.
- `C2PAS3Upload`, `ContentRecovery`, `BindWatermark`, `BindReservation`, and
  `C2PAS3SignedOutput`: use `GetS3UploadURLResult`, `RecoverContentResult`,
  `BindWatermarkResult`, `BindReserveResult`, and `SignC2PAS3Result`.
- Distributed signing from `trufo-py` 1.x (`trufo-provenance` ≤1.7) is refused
  by the Trufo API from 2026-12-31; upgrade to 2.0.0 before then.

## [1.5.4] — 2026-10-09

### Changed

- The S3 upload `duration` (`"5m"` or `"standard"`) is ignored; responses report
  it as `"standard"`. Uploads stay valid for 1 hour and outputs downloadable for
  24 hours.
- Documented the upload and download windows, and the S3 task flow with curl.

## [1.5.3] — 2026-09-27

### Changed

- Local-engine extras require trufo-provenance 1.7; `local-full` includes
  trufo-pawprint 0.5 through that dependency. The SDK's API is unchanged.

## [1.5.2] — 2026-09-25

### Changed

- Local-engine extras require trufo-provenance 1.6; `local-full` includes
  trufo-pawprint 0.4 through that dependency.
- Consolidate C2PA generation/validation and watermark embedding/recovery format
  support in [Media format support](docs/api/media_format_support.md), including
  image restrictions, audio/video codecs and track layouts.

## [1.5.1] — 2026-09-22

### Fixed

- `TPS_C2PA_SOFTWARE_AGENT_ADD` and `TPS_C2PA_SOFTWARE_AGENT_LIST` endpoint
  constants, which the AI-labeling guide imports.

## [1.5.0] — 2026-09-20

### Added

- AI disclosure registration supports `first_party_operated` with a linked
  `software_agent_id`; the AI-labeling guide explains creation signing.
- Shared C2PA source types and manifest settings are available without loading
  the optional local signing engine.


## [1.4.0] — 2026-09-20

### Added

- Explicit `ExecutionMode.REQUEST` (default) and `ExecutionMode.TASK` for hosted
  signing and watermarking. TASK uploads bytes to S3, submits once, polls, and
  downloads the result. Pass `mime_type` when supplying bytes.
- `submit_c2pa_sign`, `submit_bind_watermark`, `get_task`, and `wait_for_task` for
  callers managing their own task lifecycle, with typed results and failures.

### Changed

- Standardized SDK result names: `BindWatermarkResult`, `BindReserveResult`,
  `RecoverContentResult`, `GetS3UploadURLResult`, and `SignC2PAS3Result`.
  Published names remain compatible aliases to the same classes.
- Completed task result types are `SignC2PATaskResult` and `BindWatermarkTaskResult`.
- S3 signing requires explicit TASK execution; it no longer performs synchronous
  S3 signing. `C2PAS3SignedOutput.download_url` is the download link;
  `media_output_s3` is the opaque output reference. Test signing is REQUEST-only.

### Deprecated

- `get_c2pa_s3_upload_url`, `sign_c2pa_s3`, and `sign_c2pa_via_s3`: use
  `get_s3_upload_url`, `submit_c2pa_sign` / `wait_for_task`, or `sign_c2pa` with
  explicit TASK execution. The test S3 variants are unsupported; use
  `sign_c2pa_test` with REQUEST bytes.
- `/c2pa/io/get-s3-url`: use `/io/get-s3-upload-url`. Both return the same upload structure.

### Removed

- Test-only compliance watermarking. `mode="compliance"` raises
  `NotImplementedError`; provenance remains the default. Removed
  `AiComplianceLabel`, the standalone binding `ai_compliance_label` argument,
  and the recovery result's `ai_compliance_label` field.

## [1.3.1] — 2026-09-10

### Fixed

- `recover_content()`: the stored manifest is returned as the signed C2PA
  manifest store, `ContentRecovery.manifest_bytes`, which is what a validator
  needs; the server-side parse is opt-in via `parse_manifest_json=True` and
  arrives as `manifest_json`. The 1.3.0 `manifest` field, an unvalidated parse
  under an ambiguous name, is gone.

## [1.3.0] — 2026-09-08

### Added

- Content records: `get_content` (by content id, watermark ID, or manifest ID),
  `list_content` (oldest first, filtered by status, route, and creation window),
  and `set_content_status`. Setting a record `inactive` withdraws its mark from
  public soft-binding resolution and stops its soft-binding resolution
  maintenance from the next UTC day; `active` restores it.
- Video watermarking (`video/mp4`) on every route, through trufo-provenance 1.3.0 and
  trufo-pawprint 0.2.
- `TrufoApiKey.WATERMARK_TEST` / `WATERMARK_PROD` (`trufo set-api-key watermark-prod`),
  the key scopes standalone binding uses.
- Standalone binding in production: `bind_watermark` / `bind_commit` (tpls: Trufo
  embeds, you sign) and `bind_reserve` / `watermark_media` / `bind_commit` (lpls: you
  embed with the local engine, you sign), with a `watermark-prod` key and an active
  C2PA Signing or Watermark API plan. The `_test` variants target the test host.
- Route names: tpts / lpts / tpls / lpls (trufo- or local-processing, trufo- or
  local-signing) name the four ways to get a signed, watermarked asset. tpts and
  lpts are the hosted and distributed C2PA Signing products; tpls and lpls are the
  standalone Watermark APIs. See the routes table in the watermarking quickstart.

### Changed

- The local-engine extras require trufo-provenance 1.3.0, which reads the shared
  `v1.` watermark ID space.
- `bind_commit` / `bind_commit_test` (test-host only until this release) take the
  watermark ID as a third positional argument, and the manifest source is one of
  `manifest_bytes=` (the C2PA manifest store), `manifest_id=` with
  `manifest_endpoint=` (a manifest in your own store, recorded as given), or
  `signed_media_bytes=` (the store is read out locally, which needs
  `trufo[local-sign-only]`). `manifest_endpoint=` still switches Trufo from hosting
  the manifest to referring validators to your store. The former positional media
  argument is gone.
- Watermark IDs read `v1.{11 hex}` (one payload space for every kind of media);
  IDs issued earlier as `image.` or `audio.` remain valid.
- `/content/recover` accepts either the C2PA Signing or the Watermark API plan.

## [1.2.0] — 2026-08-22

### Added

- Thumbnail settings:
  - Thumbnail size (medium [default] at ~256px Q80 WebP, high at ~512px Q90 WebP).
  - Thumbnail policy (none, generate if supported [active + ingredients], generate if supported [active only]).
- Declaring `c2pa.created`, along with `digitalSourceType` and `softwareAgent`. Branded business-tier only.
- Explicit `parentOf` ingredients, for declaring a source asset A that was edited into a supplied asset B, along with an `action_history` to describe the intervening edits. Branded business-tier only.
- Explicit placement (`created` vs. `gathered`) for eligible assertions, along with an `allActionsIncluded` declaration). Branded business-tier only.

### Changed

- `ManifestSettings`, accepted through the keyword-only `manifest_settings`, to group the active-manifest title, implicit-parent title, thumbnail settings, and all-actions-included settings. The legacy fields (`manifest_title` and `ingredient_title`) are still accepted.
- Normal implicit-parent signing defaults `allActionsIncluded` to true. Higher-trust declarations, such as `c2pa.created` inception or `parentOf` ingredient or `created` placement, defaults `allActionsIncluded` to false; true must be explicitly passed in.
- Local signing extras now require `trufo-provenance >= 1.2.0, < 1.3.0`.

## [1.1.2] — 2026-08-21

### Added

- Adding feature to send manifest bytes for soft-binding recovery in
  distributed signing mode.

## [1.1.1] — 2026-08-12

### Fixed

- Documentation still taught the removed `c2pa-decode` scope in twelve places
  (setup, watermarking quickstart, CLI and API references), including a
  `TrufoApiKey.C2PA_DECODE` sample that raises `AttributeError` on 1.1.0.
  All now use `content-recover-{test,prod}`.
- Documented the recovery host pairing: `recover_content()` defaults to the
  production host, so test-host recovery passes
  `trufo_api_url=TRUFO_API_URL_TEST` with a `content-recover-test` key. The
  quickstart sample and the docstring now show this.

## [1.1.0] — 2026-08-12

### Added

- Standalone bind helpers `bind_watermark_test` and `bind_commit_test`
  (exported at top level), covering the test-host bind chain:
  watermark → customer-signed manifest → commit.
- `WatermarkMode` and `AiComplianceLabel` enums for the watermark action.
- `recover()` responses carry `ai_compliance_label` and `oid`: a provenance
  mark returns the stored C2PA manifest when one has been captured; a
  compliance mark returns the owning organization's declared AI class.
  `oid` is set only when the mark belongs to your own organization.
- Browser sign-in for `trufo login`, using the OAuth 2.0 authorization code flow
  with PKCE over a loopback redirect (RFC 8252, RFC 7636). The CLI opens your
  browser and receives the result on `127.0.0.1`, so nothing has to be typed or
  copied. `trufo.api.loopback_auth` exposes `generate_pkce`,
  `run_loopback_login`, and `exchange_loopback_code`.
- `trufo login --device` forces the existing device authorization flow
  (RFC 8628), for when the CLI and browser are on different machines — over SSH
  or in a container, where a loopback redirect cannot reach the browser.

### Changed

- **Breaking:** the `c2pa-decode` credential scope is renamed
  `content-recover-{test,prod}`, matching the server's scope split. The old
  `TRUFO_C2PA_DECODE_API_KEY` variable and stored key file are no longer
  read, and the API no longer accepts `c2pa-decode` keys; mint a
  `content-recover-prod` (or `-test`) key and store it with
  `trufo set-api-key`.
- The watermark action's `effort` parameter is renamed `effort_policy`;
  `effort` remains accepted as a deprecated alias. The new `mode` parameter
  selects the mark kind (`provenance`, the default, or `compliance`, which
  requires `ai_compliance_label` and is test-host only).
- Every API call sends SDK version headers (`tf_version`, `tfp_version`)
  for server-side diagnostics.
- The local-signing extras require `trufo-provenance >= 1.1.0, < 1.2.0`.
- `trufo login` now prefers the loopback flow and falls back to the device flow
  automatically when no local listener can be bound. The device flow is
  unchanged and remains fully supported; existing scripts keep working.
- `TrufoSession.init_session` takes a `use_device` keyword argument (default
  `False`). The previous behaviour is `use_device=True`.

### Fixed

- `trufo add-gpi`, `register-gpic`, and `get-c2pa-cert` printed an uncaught
  traceback instead of "run trufo login" when no session was configured, because
  `load_session()` raises rather than returning `None`.

## [1.0.0] — 2026-08-03

### Added

#### Watermarking

- `watermark` action: `["watermark", {...}]` in `actions` embeds an imperceptible Trufo
  Pawprint watermark during C2PA signing, in supported image and audio formats (JPEG, PNG,
  WebP, TIFF; WAV, FLAC, MP3, M4A), hosted and distributed. Watermarking is off unless the
  action is present. The manifest declares it via a `c2pa.watermarked.bound` action and a
  `c2pa.soft-binding` assertion (algorithm `ai.trufo.pawprint.watermark`). See
  `docs/quickstart/6_watermarking.md`.
- `effort` parameter and `WatermarkEffort` enum: `"require"` (any failure fails the sign;
  the default for a bare action), `"require_if_supported"` (unsupported formats sign
  unwatermarked with a warning; runtime failures fail the sign), `"best_effort"` (any
  failure signs unwatermarked with a warning). At most one watermark action per request;
  client-side validation mirrors the server contract.
- Local-engine extras in two tiers: `pip install "trufo[local-sign-only]"` for distributed
  signing without the watermark engine (lightweight — no torch), and
  `pip install "trufo[local-full]"` to add `trufo-pawprint` for local watermark embedding.
  The `provenance` extra remains as the legacy alias of `local-sign-only`. A distributed
  watermark request without `local-full` always fails immediately with an install hint,
  regardless of `effort` — the effort levels govern failures of the installed engine, not
  a missing one.
- `TrufoServerWarning`: non-fatal notices returned by Trufo endpoints are re-emitted
  through Python's `warnings` machinery in both signing flows (previously the hosted
  helpers discarded them). Catch this category to detect a sign that completed without
  the watermark it requested under a lenient `effort`. See the `warnings` field in
  `docs/api/api_c2pa.md`.
- `recover_content()` and the `c2pa-decode` API key scope (`TrufoApiKey.C2PA_DECODE`,
  `TRUFO_C2PA_DECODE_API_KEY`, `trufo set-api-key c2pa-decode`): decode a Trufo watermark
  from media via `POST /content/recover` and return the watermark ID with a detection
  confidence. See `docs/quickstart/6_watermarking.md`.

#### Ingredients

- `redact` action for all signers, hosted and distributed. A
  `["redact", {"label": ..., "reason": ...}]` entry in `actions` removes one assertion from
  the input's existing C2PA manifest history, wherever it occurs in that history. Repeat the
  entry to redact several, each with its own reason. Distributed signing redacts locally
  without sending media to Trufo. See `docs/quickstart/5_ingredients.md`.
- `RedactableAssertion` and `RedactionReason` enums in `trufo.c2pa`, holding the labels
  supported for redaction and the preset rationale values.
- A redaction the input cannot satisfy — no existing C2PA manifest, or a label absent from its
  manifest history — returns `400`.
- `TrufoAction.REDACT`, so the `redact` action is discoverable alongside the other action
  names accepted by `actions`.

- `ingredient` assertion entries: declare `inputTo` inputs (prompt, model, dataset — with
  `c2pa.types.*` data types and IPTC AI-disclosure digitalSourceType) and `componentOf`
  placed components. All user ingredients are gathered; `allActionsIncluded` is `false`
  whenever any are present. Entries may carry base64 `media` (hashed, thumbnailed,
  validated when manifest-bearing); `componentOf` requires it.
  See `docs/quickstart/5_ingredients.md`.

- `ai_disclosure` inline assertion bodies now fail fast with a register-first error
  instead of being silently discarded.

### Changed

- Test signing moved to its own host: the test helpers (`sign_c2pa_test`, the S3 test
  variants, and `sign_c2pa_distributed_test`) now default to `https://test.api.trufo.ai`
  with the same routes as production (`TRUFO_API_URL_TEST`). The legacy `/test/c2pa/sign`
  path on the main hosts remains available during deprecation.
- Every `[name, params]` entry in `actions` and `assertions` must be exactly two elements;
  longer entries are rejected client-side as malformed rather than partially read.
- New dependency wheel for watermarking.
- Installation of dependency wheels (for local provenance & watermarking components) now
  require an API key.

### Removed

- `TrufoAction.REPACKAGE`. The action was a placeholder, no longer needed.


## [0.5.2] — 2026-07-26

### Added

- `TRUFO_API_URL_EUROPE` for explicit Europe-only TPS calls.

## [0.5.1] — 2026-07-22

### Changed

- Documented production distributed signing through `sign_c2pa_distributed()`, including
  its `c2pa-sign-prod`, TSA, and Organization Validation requirements. The quickstart now
  distinguishes it from the test-only `sign_c2pa_distributed_test()` flow.
- Raised the `trufo[provenance]` optional-extra minimum to `trufo-provenance>=0.3.1`
  so distributed signing does not install the raw-input manifest-selection bug fixed in
  provenance 0.3.1.

## [0.5.0] — 2026-07-21

### Added

- Automatic `ai.trufo.identity` assertion: every manifest signed through Trufo endpoints
  (hosted and distributed) now carries a Trufo-authored assertion with the signing
  organization's id and, when Organization Validation (OV) is active, its RA-validated
  legal name. See `docs/api/api_c2pa.md` ("Automatic assertions").

### Changed

- **CAWG identity assertions are now explicitly optional.** Removed the client-side warning
  for assertion lists without a `cawg_identity` entry, and removed the client-side allowlist
  of known `cawg_identity_id` values. `cawg_identity_id` is now an opaque, server-validated
  identifier (unrecognized values are rejected with `400 InvalidCawgIdentityId`), making room
  for future identity types.
- Production signing (`sign_c2pa` and related `/c2pa/sign` helpers, `sign_c2pa_distributed`)
  now requires completed Organization Validation for the caller's organization; the API
  returns `403 MissingOrganizationValidation` otherwise. Test signing helpers are unaffected.
- Distributed signing minimum versions: the Trufo API now requires trufo ≥ 0.5.0 and
  trufo-provenance ≥ 0.3.0 on distributed signing endpoints; older releases receive a `400`
  asking for an upgrade. Hosted signing is not version-gated.
- `trufo-provenance` optional extra pin updated to `>=0.3.0,<0.4`.
- The `"resolved"` assertion entry name is reserved for server-injected content and is
  rejected by client-side validation.

## [0.4.2] — 2026-06-24

### Fixed

- S3 signing branch (`sign_c2pa_via_s3` / `sign_c2pa_s3`): the media upload now passes the
  request body via `data=` instead of `content=`. `requests.put` has no `content` keyword,
  so the S3 upload step raised a `TypeError` and the S3 signing path could never complete.

## [0.4.1] — 2026-06-16

### Added

- Top-level exports in `trufo.__init__`: `sign_c2pa`, `sign_c2pa_test`, `sign_c2pa_via_s3`,
  `sign_c2pa_via_s3_test`, `sign_c2pa_distributed`, `sign_c2pa_distributed_test`,
  `generate_keypair`, `load_api_key`, `save_api_key`, `request_c2pa_test_cert`,
  `request_c2pa_cert`, `create_instance`, `register_credential`.

### Changed

- Renamed `sign_c2pa_test_s3` → `sign_c2pa_s3_test` and `sign_c2pa_test_via_s3` →
  `sign_c2pa_via_s3_test` for naming consistency (`_test` suffix throughout).
- Updated quickstart examples to use top-level `trufo` imports where applicable.

## [0.4.0] — 2026-06-11

### Added

- Rename remote signing to distributed signing.
- Fleshing out `sign_c2pa_distributed()` using the `trufo[provenance]` optional dependency
  in a conformant manner; accepts `trufo_api_url` and `trufo_tsa_url` overrides to target
  non-production environments.
- `UserAssertion.CAWG_TRAINING` enum variant.
- Minor updates to documentation and supported MIME types.
- Automatic version registration: the trufo-py version is sent as the `X-TF-Version`
  request header on all distributed signing calls.

### Fixed

- `__version__` now correctly reflects the installed package version (was stuck at `0.3.0` due to a missed update in the v0.3.2 release).

## [0.3.2] — 2026-06-02

### Added

- `UserAssertion.CUSTOM` enum variant for custom assertion signing via the Trufo Provenance API.
- CLI commands for gproduct management: `add-gpi`, `register-gpic`, and C2PA certificate request.
- Documented `"custom"` assertion in `docs/api/api_c2pa.md`, including label constraints, billing requirements, and domain-validation prerequisites.

### Changed

- Updated `trufo-provenance` optional extra pin to `>=0.1.2,<0.2`.

## [0.3.1] — 2026-05-20

### Changed

- Refactored remote C2PA signing to build `CGRequest` objects through the explicit `tfprov` signing API, with explicit TSA keys and CAWG identity validation.
- Updated `trufo-provenance` optional extra pin to `>=0.1.1,<0.2`.

## [0.3.0] — 2026-05-20

### Added

- Public C2PA request enums for signing helpers:
  - `TrufoAction`
  - `UserAssertion`
- Public SDK crypto and certificate helpers used by certificate procurement workflows:
  - `trufo.crypt.algorithms`
  - `trufo.crypt.keygen`
  - `trufo.crypt.tca_certs`
- Remote C2PA signing helpers that build manifests locally while using Trufo-hosted remote signers:
  - `sign_c2pa_remote()`
  - `sign_c2pa_remote_test()`

### Changed

- Reorganized SDK-facing crypto, certificate, and C2PA request helpers to align with the new `tfprov` provenance-engine package split.
- Re-exported CAWG special identity IDs from the shared provenance engine instead of maintaining a separate SDK enum shim.
- Moved `trufo-provenance` from required SDK dependencies to the `provenance` optional extra, pinned to the compatible `0.1.x` provenance-engine release line, because base hosted-API SDK workflows do not require the provenance engine.
- Changed gathered C2PA assertions without explicit CAWG identities from a hard client-side error to a warning while the CAWG trust model remains interim.

### Tests

- Added coverage for public enum member values and string-enum behavior.
- Added client-side validation coverage for C2PA signing action and assertion names.

## [0.2.0] — 2026-05-12

Minor-version bump marks the general availability of the production C2PA signing API.

### Added

- `sign_c2pa()` — helper for production C2PA signing via `/c2pa/sign`.
- Ephemeral S3 C2PA signing helpers for large-object workflows:
  - `get_c2pa_s3_upload_url()`
  - `sign_c2pa_s3()` / `sign_c2pa_test_s3()`
  - `sign_c2pa_via_s3()` / `sign_c2pa_test_via_s3()`
- `TPS_C2PA_SIGN` and `TPS_C2PA_GET_S3_URL` endpoint constants.

### Changed

- Refactored direct C2PA signing helpers to share request/response handling.

## [0.1.2] — 2026-05-05

### Added

- `DefaultCawgIdentityId` enum — typed constants for standard CAWG identity ID values (`TEST`, `ORG_INTERIM`).

## [0.1.1] — 2026-04-29

### Added

- `sign_c2pa_test()` — helper for signing media via the `/test/c2pa/sign` endpoint, including support for C2PA actions and CAWG identity assertions.
- `request_cawg_interim_cert()` — helper for procuring a CAWG interim certificate through the RA/CA enrollment flow.
- Endpoint path constants for `/c2pa/ai-disclosure/add` and `/c2pa/ai-disclosure/list`.
- `c2pa-sign-prod` and `c2pa-sign-test` API key scopes in credential management.
- Quickstart documentation: authentication, C2PA certificate enrollment, AI labeling, and CAWG publish flows.

### Fixed

- Corrected several inaccuracies in the API reference documentation.

## [0.1.0] — 2026-04-20

### Added

- Initial public release.
- `trufo.crypto`: signing algorithms (ES256/ES384/ES512/EdDSA), key generation, and AWS KMS signing adapter.
- `trufo.api`: device authorization flow (RFC 8628), authenticated session with automatic token refresh, and TCA certificate enrollment (CSR generation, EST enrollment, C2PA L1/L2 and test certificate flows).
- `trufo.intf`: credential storage and loading (env vars + file), CLI entry point.
- PyPI trusted publishing via GitHub Actions (OIDC, no API tokens required).

[Unreleased]: https://github.com/trufo-ai/trufo-py/compare/v2.4.3...HEAD
[2.4.3]: https://github.com/trufo-ai/trufo-py/compare/v2.4.2...v2.4.3
[2.4.2]: https://github.com/trufo-ai/trufo-py/compare/v2.4.1...v2.4.2
[2.4.1]: https://github.com/trufo-ai/trufo-py/compare/v2.4.0...v2.4.1
[2.4.0]: https://github.com/trufo-ai/trufo-py/compare/v2.3.2...v2.4.0
[2.3.2]: https://github.com/trufo-ai/trufo-py/compare/v2.3.1...v2.3.2
[2.3.1]: https://github.com/trufo-ai/trufo-py/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/trufo-ai/trufo-py/compare/v2.2.2...v2.3.0
[2.2.2]: https://github.com/trufo-ai/trufo-py/compare/v2.2.1...v2.2.2
[2.2.1]: https://github.com/trufo-ai/trufo-py/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/trufo-ai/trufo-py/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/trufo-ai/trufo-py/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/trufo-ai/trufo-py/compare/v1.5.4...v2.0.0
[1.5.4]: https://github.com/trufo-ai/trufo-py/compare/v1.5.3...v1.5.4
[1.5.3]: https://github.com/trufo-ai/trufo-py/compare/v1.5.2...v1.5.3
[1.5.2]: https://github.com/trufo-ai/trufo-py/compare/v1.5.1...v1.5.2
[1.5.1]: https://github.com/trufo-ai/trufo-py/compare/v1.5.0...v1.5.1
[1.5.0]: https://github.com/trufo-ai/trufo-py/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/trufo-ai/trufo-py/compare/v1.3.1...v1.4.0
[1.3.1]: https://github.com/trufo-ai/trufo-py/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/trufo-ai/trufo-py/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/trufo-ai/trufo-py/compare/v1.1.2...v1.2.0
[1.1.2]: https://github.com/trufo-ai/trufo-py/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/trufo-ai/trufo-py/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/trufo-ai/trufo-py/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/trufo-ai/trufo-py/compare/v0.5.2...v1.0.0
[0.5.2]: https://github.com/trufo-ai/trufo-py/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/trufo-ai/trufo-py/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/trufo-ai/trufo-py/compare/v0.4.2...v0.5.0
[0.4.2]: https://github.com/trufo-ai/trufo-py/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/trufo-ai/trufo-py/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/trufo-ai/trufo-py/compare/v0.3.2...v0.4.0
[0.3.2]: https://github.com/trufo-ai/trufo-py/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/trufo-ai/trufo-py/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/trufo-ai/trufo-py/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/trufo-ai/trufo-py/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/trufo-ai/trufo-py/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/trufo-ai/trufo-py/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/trufo-ai/trufo-py/releases/tag/v0.1.0
