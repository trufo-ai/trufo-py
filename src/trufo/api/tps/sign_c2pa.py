# Copyright 2025-2026 Trufo, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""
C2PA signing helpers for the Trufo TPS.

Every manifest signed through Trufo endpoints carries an automatic
``ai.trufo.identity`` assertion injected server-side with the signing org's
id and, when the org has completed Organization Validation (OV), its
RA-validated legal name. Production signing requires completed OV (the API
returns 403 otherwise); test signing works without it. CAWG identity
assertions are optional; the ``cawg_identity_id`` value is validated
server-side.

Most signing helpers below accept optional ``manifest_title``/``ingredient_title``
arguments (the active manifest's ``dc:title`` and, for ingesting/transcoding
flows, the ``parentOf`` ingredient's ``dc:title``). When omitted, the engine
derives a default by sniffing the media content's MIME type. Always pass these
explicitly when the caller knows the real intended filename/identity of the
output or its parent -- in particular, do not rely on the sniffed default for
any format that shares an underlying container with a sibling format (e.g.
TIFF/DNG, HEIC/HEIF/AVIF), since content sniffing cannot distinguish them and
will silently pick the wrong title.
"""

import base64
import inspect
import warnings
from dataclasses import dataclass
from typing import Any

import requests

from trufo.api.endpoints import (
    TPS_C2PA_SIGN_PATH,
    TRUFO_API_URL,
    TRUFO_API_URL_TEST,
)
from trufo.api.headers import sdk_headers
from trufo.api.tps.io import GetS3UploadURLResult, _upload_task_input, get_s3_upload_url
from trufo.api.tps.tasks import (
    ExecutionMode,
    TaskReceipt,
    _download_task_output,
    _submit_task,
    wait_for_task,
)
from trufo.c2pa.actions import TrufoAction
from trufo.c2pa.assertions import UserAssertion
from trufo.c2pa.manifest import (
    ManifestSettings,
    RemoteManifestSettings,
    SignedIngredientPolicy,
    SignedInputPolicy,
)
from trufo.c2pa.redactions import RedactableAssertion, RedactionReason
from trufo.c2pa.watermark import (
    WatermarkEffort,
    WatermarkIDAllocationMode,
    WatermarkMode,
    WatermarkSettings,
    WatermarkStrength,
)
from trufo.util.deprecation import deprecated_aliases
from trufo.util.optional_imports import require_provenance_module
from trufo.util.warnings import emit_server_warnings


@dataclass(frozen=True)
class SignC2PAS3Result:
    """Ephemeral S3 signed output reference."""

    media_output_s3: str
    download_url: str | None = None
    task_id: str | None = None
    cid: str | None = None
    wid: str | None = None


def _manifest_settings_payload(settings: ManifestSettings) -> dict:
    """Serialize structured manifest settings, omitting unset values."""
    payload = {}
    if settings.manifest_title is not None:
        payload["manifest_title"] = settings.manifest_title
    if settings.ingredient_title is not None:
        payload["ingredient_title"] = settings.ingredient_title
    if settings.thumbnail_settings is not None:
        payload["thumbnail_settings"] = {
            "policy": settings.thumbnail_settings.policy.value,
            "size": settings.thumbnail_settings.size.value,
        }
    if settings.all_actions_included is not None:
        payload["all_actions_included"] = settings.all_actions_included
    return payload


def _watermark_settings_payload(settings: WatermarkSettings) -> dict:
    """Validate and serialize local watermark execution settings."""
    if not isinstance(settings, WatermarkSettings):
        raise TypeError("watermark_settings must be WatermarkSettings or None.")
    return {"profile": settings.profile.value}


def _validate_manifest_setting_aliases(
    settings: ManifestSettings | None,
    manifest_title: str | None,
    ingredient_title: str | None,
) -> None:
    """Reject fields supplied through both structured and legacy routes."""
    if settings is None:
        return
    conflicts = []
    if settings.manifest_title is not None and manifest_title is not None:
        conflicts.append("manifest_title")
    if settings.ingredient_title is not None and ingredient_title is not None:
        conflicts.append("ingredient_title")
    if conflicts:
        raise ValueError(
            "manifest_settings duplicates direct field(s): " + ", ".join(conflicts) + "."
        )


def _validate_assertions(assertions: list | None) -> None:
    """Validate client-side assertion requirements shared by C2PA helpers."""
    _validate_entry_names(assertions, UserAssertion, "assertion")

    # cawg identity checks; the identity id itself is validated server-side
    for name, params in assertions or []:
        match name:
            case UserAssertion.CAWG_IDENTITY.value:
                if not isinstance(params, dict):
                    raise ValueError("The cawg_identity assertion requires a parameter object.")
                cawg_identity_id = params.get("cawg_identity_id")
                if not isinstance(cawg_identity_id, str) or not cawg_identity_id:
                    raise ValueError(
                        "The cawg_identity assertion requires a non-empty "
                        "'cawg_identity_id' parameter."
                    )
            case _:
                pass


def _validate_actions(actions: list | None) -> None:
    """Validate client-side action requirements shared by C2PA helpers."""
    if actions is not None and not isinstance(actions, list):
        raise ValueError(f"actions must be a list, got {type(actions).__name__}.")

    seen_redact_labels: set[str] = set()
    seen_watermark = False
    for entry in actions or []:
        # exactly [name, params]; a longer entry is malformed, not truncated
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError(f"Invalid action entry: {entry!r}")
        name = entry[0]
        if name == TrufoAction.REDACT:
            label = _validate_redact_action(entry)
            if label in seen_redact_labels:
                raise ValueError(f"Duplicate redaction target: {label!r}")
            seen_redact_labels.add(label)
            continue
        if name == TrufoAction.WATERMARK:
            if seen_watermark:
                raise ValueError("At most one watermark action is allowed per request.")
            seen_watermark = True
            _validate_watermark_action(entry)
            continue
        try:
            TrufoAction(name)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid action entry: {entry!r}") from exc


def _validate_watermark_action(entry: Any) -> None:
    """Validate a watermark action entry against the server contract."""
    params = entry[1]
    if not isinstance(params, dict):
        raise ValueError("The watermark action requires a parameter object.")
    if "apply" in params:
        raise ValueError("The watermark 'apply' parameter has been replaced by 'effort_policy'.")
    if "mode" in params:
        # TODO(sunset-2027-01-31): WatermarkMode and the watermark 'mode' parameter go;
        # successor WatermarkIDAllocationMode
        if "wid_allocation_mode" in params:
            raise ValueError(
                "Provide the watermark 'wid_allocation_mode' parameter or the deprecated "
                "'mode', not both."
            )
        WatermarkMode.validate(params["mode"])
    if "wid_allocation_mode" in params:
        WatermarkIDAllocationMode.validate(params["wid_allocation_mode"])
    if "wm_strength" in params:
        WatermarkStrength.validate(params["wm_strength"])
    unsupported = set(params) - {
        "effort_policy",
        "effort",
        "mode",
        "wid_allocation_mode",
        "wm_strength",
    }
    if unsupported:
        raise ValueError(f"Unsupported watermark parameter(s): {', '.join(sorted(unsupported))}.")
    if "effort" in params and "effort_policy" in params:
        raise ValueError(
            "Provide the watermark 'effort_policy' parameter or the deprecated "
            "'effort', not both."
        )
    effort_policy = params.get("effort_policy", params.get("effort"))
    if effort_policy is not None:
        try:
            WatermarkEffort(effort_policy)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "The watermark 'effort_policy' parameter must be one of 'require', "
                "'require_if_supported', or 'best_effort'."
            ) from exc


def _validate_redact_action(entry: Any) -> str:
    """Validate a redact action entry and return its assertion label."""
    if not isinstance(entry, (list, tuple)) or len(entry) != 2:
        raise ValueError(f"Invalid redact action entry: {entry!r}")
    params = entry[1]
    if not isinstance(params, dict):
        raise ValueError(f"Invalid redact action parameters: {entry!r}")

    label = params.get("label")
    if not isinstance(label, str) or not label:
        raise ValueError("The redact action requires a non-empty 'label'.")
    # an instance suffix is an ascii positive integer with no leading zero
    base, sep, suffix = label.rpartition("__")
    valid_suffix = bool(sep) and suffix.isascii() and suffix.isdigit() and suffix[0] != "0"
    base_label = base if valid_suffix else label
    try:
        RedactableAssertion(base_label)
    except ValueError as exc:
        raise ValueError(f"Invalid redaction entry: {label!r}") from exc

    reason = params.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("The redact action requires a non-empty 'reason'.")
    # surrounding whitespace would miss the preset check below and be forwarded
    # as a custom value, which fails server-side as an unregistered domain
    if reason != reason.strip():
        raise ValueError(f"Invalid redaction reason: {reason!r}")
    # the c2pa namespace is reserved, so such a reason must be a defined preset;
    # matched case-insensitively so a miscased namespace is not read as custom
    lowered = reason.lower()
    if lowered == "c2pa" or lowered.startswith("c2pa."):
        try:
            RedactionReason(reason)
        except ValueError as exc:
            raise ValueError(f"Invalid redaction reason: {reason!r}") from exc

    return label


def _validate_entry_names(entries: list | None, enum_type: type, entry_type: str) -> None:
    """Validate the shape and name field of request entries against a public enum."""
    for entry in entries or []:
        # exactly [name, params]; a longer entry is malformed, not truncated
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError(f"Invalid {entry_type} entry: {entry!r}")
        try:
            enum_type(entry[0])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid {entry_type} entry: {entry!r}") from exc


def _sign_c2pa_direct(
    endpoint: str,
    api_key: str,
    media_bytes: bytes,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    skip_manifest_storage: bool = False,
    trufo_api_url: str = TRUFO_API_URL,
) -> bytes:
    """Sign media bytes through a C2PA signing endpoint."""
    _validate_actions(actions)
    _validate_assertions(assertions)
    _validate_manifest_setting_aliases(manifest_settings, manifest_title, ingredient_title)

    body = {
        "media_input": base64.b64encode(media_bytes).decode(),
        "actions": actions or [],
        "assertions": assertions or [],
    }
    if manifest_title is not None:
        body["manifest_title"] = manifest_title
    if ingredient_title is not None:
        body["ingredient_title"] = ingredient_title
    if manifest_settings is not None:
        body["manifest_settings"] = _manifest_settings_payload(manifest_settings)
    if branded_gp_id is not None:
        body["branded_gp_id"] = branded_gp_id
    if signed_input_policy is not None:
        body["signed_input_policy"] = SignedInputPolicy.validate(signed_input_policy).value
    if signed_ingredient_policy is not None:
        body["signed_ingredient_policy"] = SignedIngredientPolicy.validate(
            signed_ingredient_policy
        ).value
    if skip_manifest_storage:
        body["skip_manifest_storage"] = True

    resp = requests.post(
        trufo_api_url + endpoint,
        json=body,
        headers=sdk_headers(api_key),
        timeout=60,
    )
    resp.raise_for_status()

    payload = resp.json()
    emit_server_warnings(payload)
    return base64.b64decode(payload["media_output"])


def get_c2pa_s3_upload_url(
    api_key: str,
    mime_type: str,
    duration: str | None = None,
    *,
    trufo_api_url: str = TRUFO_API_URL,
) -> GetS3UploadURLResult:
    """Deprecated: use get_s3_upload_url() for media uploads.

    The returned ``media_input_s3`` reference can be passed to
    :func:`submit_c2pa_sign` after uploading media
    bytes to ``upload_url``.

    Args:
        api_key: API key with scope ``c2pa-sign-prod`` or ``c2pa-sign-test``.
        mime_type: MIME type of the object to upload.
        duration: Optional, ``"5m"`` or ``"standard"``; ignored by the server.
        trufo_api_url: Freeform Trufo API base URL. Defaults to production.

    Returns:
        Ephemeral upload URL, signed media reference, expiry, and duration.

    Raises:
        requests.HTTPError: If the API returns a non-2xx response.
    """
    warnings.warn(
        "get_c2pa_s3_upload_url() is deprecated; use get_s3_upload_url().",
        DeprecationWarning,
        stacklevel=2,
    )
    return get_s3_upload_url(api_key, mime_type, duration, trufo_api_url=trufo_api_url)


def submit_c2pa_sign(
    api_key: str,
    media_input_s3: str,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    skip_manifest_storage: bool = False,
    trufo_api_url: str = TRUFO_API_URL,
) -> TaskReceipt:
    """Submit an existing Trufo upload reference for signing without waiting.

    Use get_task() or wait_for_task() against the same API region to retrieve
    the outcome. Task IDs and execution time limits are assigned by the server.
    """
    _validate_actions(actions)
    _validate_assertions(assertions)
    _validate_manifest_setting_aliases(manifest_settings, manifest_title, ingredient_title)

    body = {
        "media_input_s3": media_input_s3,
        "actions": actions or [],
        "assertions": assertions or [],
    }
    if manifest_title is not None:
        body["manifest_title"] = manifest_title
    if ingredient_title is not None:
        body["ingredient_title"] = ingredient_title
    if manifest_settings is not None:
        body["manifest_settings"] = _manifest_settings_payload(manifest_settings)
    if branded_gp_id is not None:
        body["branded_gp_id"] = branded_gp_id
    if signed_input_policy is not None:
        body["signed_input_policy"] = SignedInputPolicy.validate(signed_input_policy).value
    if signed_ingredient_policy is not None:
        body["signed_ingredient_policy"] = SignedIngredientPolicy.validate(
            signed_ingredient_policy
        ).value
    if skip_manifest_storage:
        body["skip_manifest_storage"] = True

    return _submit_task(api_key, TPS_C2PA_SIGN_PATH, body, trufo_api_url=trufo_api_url)


def sign_c2pa_s3(
    api_key: str,
    media_input_s3: str,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    execution_mode: ExecutionMode = ExecutionMode.REQUEST,
    wait_seconds: float = 600,
    trufo_api_url: str = TRUFO_API_URL,
) -> SignC2PAS3Result:
    """Deprecated: use submit_c2pa_sign() followed by wait_for_task().

    Requires completed Organization Validation for the caller's org; the API
    returns 403 otherwise.

    Args:
        api_key: API key with scope ``c2pa-sign-prod``.
        media_input_s3: Opaque reference returned by :func:`get_s3_upload_url`.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        trufo_api_url: Freeform Trufo API base URL. Defaults to production.

    Returns:
        Output reference, separate download URL, task ID, and optional content/watermark IDs.

    Raises:
        requests.HTTPError: If the API returns a non-2xx response.

    Execution is REQUEST by default, with no automatic classification. S3 input
    requires explicit ExecutionMode.TASK. TASK waits up to wait_seconds (600 by
    default); TaskWaitTimeoutError preserves the task ID without cancelling work.
    For TASK bytes, provide mime_type; submit_c2pa_sign() accepts an existing
    Trufo upload reference without waiting.
    """
    warnings.warn(
        "sign_c2pa_s3() is deprecated; use submit_c2pa_sign() and wait_for_task().",
        DeprecationWarning,
        stacklevel=2,
    )
    if ExecutionMode.validate(execution_mode) != ExecutionMode.TASK:
        raise ValueError("S3 input requires execution_mode=ExecutionMode.TASK.")
    if wait_seconds <= 0:
        raise ValueError("Wait duration must be positive.")
    receipt = submit_c2pa_sign(
        api_key,
        media_input_s3,
        actions=actions,
        assertions=assertions,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        trufo_api_url=trufo_api_url,
    )
    task = wait_for_task(
        api_key, receipt.task_id, wait_seconds=wait_seconds, trufo_api_url=trufo_api_url
    )
    return SignC2PAS3Result(
        task.result.media_output_s3,
        task.result.download_url,
        task.task_id,
        task.result.cid,
        task.result.wid,
    )


def sign_c2pa_s3_test(
    api_key: str,
    media_input_s3: str,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    trufo_api_url: str = TRUFO_API_URL_TEST,
) -> SignC2PAS3Result:
    """Deprecated and unsupported: use sign_c2pa_cloud_test() with REQUEST bytes."""
    raise ValueError(
        "The test endpoint supports REQUEST execution with bytes only; use sign_c2pa_cloud_test()."
    )


def sign_c2pa_via_s3(
    api_key: str,
    media_bytes: bytes,
    mime_type: str,
    actions: list | None = None,
    assertions: list | None = None,
    duration: str | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    execution_mode: ExecutionMode = ExecutionMode.REQUEST,
    wait_seconds: float = 600,
    trufo_api_url: str = TRUFO_API_URL,
) -> bytes:
    """Deprecated: use sign_c2pa_cloud() with execution_mode=ExecutionMode.TASK.

    Requires completed Organization Validation for the caller's org; the API
    returns 403 otherwise.

    This convenience helper composes the low-level helpers:
    :func:`get_c2pa_s3_upload_url` and :func:`sign_c2pa_s3`.

    Args:
        api_key: API key with scope ``c2pa-sign-prod``.
        media_bytes: Raw bytes of the media file to sign.
        mime_type: MIME type of the media file.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        duration: Optional, ``"5m"`` or ``"standard"``; ignored by the server.
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        trufo_api_url: Freeform Trufo API base URL. Defaults to production.

    Returns:
        Signed media bytes downloaded from the returned S3 output URL.

    Raises:
        requests.HTTPError: If an API, upload, or download request fails.

    Execution is REQUEST by default, with no automatic classification. S3 input
    requires explicit ExecutionMode.TASK. TASK waits up to wait_seconds (600 by
    default); TaskWaitTimeoutError preserves the task ID without cancelling work.
    For TASK bytes, provide mime_type; submit_c2pa_sign() accepts an existing
    Trufo upload reference without waiting.
    """
    warnings.warn(
        "sign_c2pa_via_s3() is deprecated; use sign_c2pa_cloud() with "
        "execution_mode=ExecutionMode.TASK.",
        DeprecationWarning,
        stacklevel=2,
    )
    if ExecutionMode.validate(execution_mode) != ExecutionMode.TASK:
        raise ValueError("S3 input requires execution_mode=ExecutionMode.TASK.")
    if wait_seconds <= 0:
        raise ValueError("Wait duration must be positive.")
    _validate_actions(actions)
    _validate_assertions(assertions)
    _validate_manifest_setting_aliases(manifest_settings, manifest_title, ingredient_title)
    if signed_input_policy is not None:
        SignedInputPolicy.validate(signed_input_policy)
    if signed_ingredient_policy is not None:
        SignedIngredientPolicy.validate(signed_ingredient_policy)
    upload = get_c2pa_s3_upload_url(
        api_key,
        mime_type,
        duration=duration,
        trufo_api_url=trufo_api_url,
    )
    _upload_c2pa_s3_media(upload.upload_url, media_bytes, mime_type)
    signed_output = sign_c2pa_s3(
        api_key,
        upload.media_input_s3,
        actions=actions,
        assertions=assertions,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        execution_mode=execution_mode,
        wait_seconds=wait_seconds,
        trufo_api_url=trufo_api_url,
    )
    if signed_output.download_url is None:
        raise ValueError(
            f"Output for task {signed_output.task_id} is no longer available to download."
        )
    return _download_c2pa_s3_media(signed_output.download_url)


def sign_c2pa_via_s3_test(
    api_key: str,
    media_bytes: bytes,
    mime_type: str,
    actions: list | None = None,
    assertions: list | None = None,
    duration: str | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    trufo_api_url: str = TRUFO_API_URL_TEST,
) -> bytes:
    """Deprecated and unsupported: use sign_c2pa_cloud_test() with REQUEST bytes."""
    raise ValueError(
        "The test endpoint supports REQUEST execution with bytes only; use sign_c2pa_cloud_test()."
    )


def _upload_c2pa_s3_media(upload_url: str, media_bytes: bytes, mime_type: str) -> None:
    """Upload media bytes to an ephemeral presigned S3 URL."""
    resp = requests.put(
        upload_url,
        data=media_bytes,
        headers={"Content-Type": mime_type},
        timeout=60,
    )
    resp.raise_for_status()


def _download_c2pa_s3_media(download_url: str) -> bytes:
    """Download signed media bytes from an ephemeral presigned S3 URL."""
    resp = requests.get(download_url, timeout=60)
    resp.raise_for_status()
    return resp.content


def sign_c2pa_cloud(
    api_key: str,
    media_bytes: bytes,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    skip_manifest_storage: bool = False,
    execution_mode: ExecutionMode = ExecutionMode.REQUEST,
    mime_type: str | None = None,
    wait_seconds: float = 600,
    trufo_api_url: str = TRUFO_API_URL,
) -> bytes:
    """Sign a media file with production C2PA via the TPS.

    Requires completed Organization Validation for the caller's org; the API
    returns 403 otherwise.

    Args:
        api_key: API key with scope ``c2pa-sign-prod`` (``X-API-Key`` header).
        media_bytes: Raw bytes of the media file to sign.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        branded_gp_id: ID (``gp_...``) of one of your organization's branded
            generator products; the content is signed as that product. Omit to
            sign with Trufo's own C2PA signer.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        skip_manifest_storage: Ask Trufo not to keep a copy of the signed manifest;
            refused with a per-embed watermark. Please note that if this option is
            elected, Trufo's ability to assist with signing-related issues, issue
            personalized deprecation reminders, and provide content management
            features will be limited.
        trufo_api_url: Freeform Trufo API base URL. Defaults to production.

    Returns:
        Signed media bytes.

    Raises:
        requests.HTTPError: If the API returns a non-2xx response.

    Execution is REQUEST by default, with no automatic classification. S3 input
    requires explicit ExecutionMode.TASK. TASK waits up to wait_seconds (600 by
    default); TaskWaitTimeoutError preserves the task ID without cancelling work.
    For TASK bytes, provide mime_type; submit_c2pa_sign() accepts an existing
    Trufo upload reference without waiting.
    """
    if ExecutionMode.validate(execution_mode) == ExecutionMode.TASK:
        if wait_seconds <= 0:
            raise ValueError("Wait duration must be positive.")
        _validate_actions(actions)
        _validate_assertions(assertions)
        _validate_manifest_setting_aliases(manifest_settings, manifest_title, ingredient_title)
        if signed_input_policy is not None:
            SignedInputPolicy.validate(signed_input_policy)
        if signed_ingredient_policy is not None:
            SignedIngredientPolicy.validate(signed_ingredient_policy)
        reference = _upload_task_input(api_key, media_bytes, mime_type, trufo_api_url=trufo_api_url)
        receipt = submit_c2pa_sign(
            api_key,
            reference,
            actions,
            assertions,
            manifest_title,
            ingredient_title,
            manifest_settings=manifest_settings,
            branded_gp_id=branded_gp_id,
            signed_input_policy=signed_input_policy,
            signed_ingredient_policy=signed_ingredient_policy,
            skip_manifest_storage=skip_manifest_storage,
            trufo_api_url=trufo_api_url,
        )
        task = wait_for_task(
            api_key, receipt.task_id, wait_seconds=wait_seconds, trufo_api_url=trufo_api_url
        )
        return _download_task_output(task)
    return _sign_c2pa_direct(
        TPS_C2PA_SIGN_PATH,
        api_key,
        media_bytes,
        actions=actions,
        assertions=assertions,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        branded_gp_id=branded_gp_id,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        skip_manifest_storage=skip_manifest_storage,
        trufo_api_url=trufo_api_url,
    )


def sign_c2pa_cloud_test(
    api_key: str,
    media_bytes: bytes,
    actions: list | None = None,
    assertions: list | None = None,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    *,
    manifest_settings: ManifestSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    skip_manifest_storage: bool = False,
    execution_mode: ExecutionMode = ExecutionMode.REQUEST,
    trufo_api_url: str = TRUFO_API_URL_TEST,
) -> bytes:
    """Sign a media file with C2PA via the TPS test endpoint.

    Args:
        api_key: API key with scope ``c2pa-sign-test`` (``X-API-Key`` header).
        media_bytes: Raw bytes of the media file to sign.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        branded_gp_id: ID (``gp_...``) of one of your organization's branded
            generator products; the content is signed as that product. ``test``
            may be used in place of a product ID. Omit to sign with Trufo's own
            C2PA signer.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        skip_manifest_storage: Ask Trufo not to keep a copy of the signed manifest;
            refused with a per-embed watermark. Please note that if this option is
            elected, Trufo's ability to assist with signing-related issues, issue
            personalized deprecation reminders, and provide content management
            features will be limited.
        trufo_api_url: Trufo API base URL. Defaults to the Trufo test host (test.api.trufo.ai).

    Returns:
        Signed media bytes.

    Raises:
        requests.HTTPError: If the API returns a non-2xx response.
    """
    ExecutionMode.validate(execution_mode, test=True)
    return _sign_c2pa_direct(
        TPS_C2PA_SIGN_PATH,
        api_key,
        media_bytes,
        actions=actions,
        assertions=assertions,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        branded_gp_id=branded_gp_id,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        skip_manifest_storage=skip_manifest_storage,
        trufo_api_url=trufo_api_url,
    )


def _warn_deprecated_tsa_args(tsa_api_key: str | None, trufo_tsa_url: str | None) -> None:
    """Warn for each deprecated TSA argument passed to a Local-mode helper."""
    for name, value in (("tsa_api_key", tsa_api_key), ("trufo_tsa_url", trufo_tsa_url)):
        if value is not None:
            warnings.warn(
                f"{name} is deprecated and ignored; Trufo adds the timestamp when it signs.",
                DeprecationWarning,
                stacklevel=3,
            )


def _sign_c2pa_local(
    api_key: str,
    media_bytes: bytes,
    *,
    test: bool,
    actions: list | None = None,
    assertions: list | None = None,
    trufo_api_url: str,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    manifest_settings: ManifestSettings | None = None,
    watermark_settings: WatermarkSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    remote_manifest_settings: RemoteManifestSettings | None = None,
    skip_manifest_storage: bool = False,
) -> bytes:
    _validate_actions(actions)
    _validate_assertions(assertions)
    _validate_manifest_setting_aliases(manifest_settings, manifest_title, ingredient_title)
    validated_input_policy = (
        SignedInputPolicy.validate(signed_input_policy).value
        if signed_input_policy is not None
        else None
    )
    validated_ingredient_policy = (
        SignedIngredientPolicy.validate(signed_ingredient_policy).value
        if signed_ingredient_policy is not None
        else None
    )

    watermark_options = (
        {"watermark_settings": _watermark_settings_payload(watermark_settings)}
        if watermark_settings is not None
        else {}
    )
    remote_orchestrator = require_provenance_module("tfprov.c2pa_generator.remote_orchestrator")
    orchestrator_params = inspect.signature(remote_orchestrator.generate_claim_remote).parameters
    accepts_any_keyword = any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in orchestrator_params.values()
    )
    supports_stacklevel = "warning_stacklevel" in orchestrator_params or accepts_any_keyword
    if remote_manifest_settings is not None:
        if not isinstance(remote_manifest_settings, RemoteManifestSettings):
            raise TypeError("remote_manifest_settings must be RemoteManifestSettings or None.")
        if "remote_manifest_settings" not in orchestrator_params and not accepts_any_keyword:
            raise ValueError(
                "UnsupportedSDKVersion: remote_manifest_settings requires trufo-provenance "
                "2.4.1 or later. Please upgrade."
            )

    signed, _ = remote_orchestrator.generate_claim_remote(
        api_key,
        media_bytes,
        actions=actions or [],
        assertions=assertions or [],
        trufo_api_url=trufo_api_url,
        test=test,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        branded_gp_id=branded_gp_id,
        **watermark_options,
        **(
            {"manifest_settings": _manifest_settings_payload(manifest_settings)}
            if manifest_settings is not None
            else {}
        ),
        **(
            {"signed_input_policy": validated_input_policy}
            if validated_input_policy is not None
            else {}
        ),
        **(
            {"signed_ingredient_policy": validated_ingredient_policy}
            if validated_ingredient_policy is not None
            else {}
        ),
        **(
            {
                "remote_manifest_settings": {
                    "fetch": remote_manifest_settings.fetch,
                    "allowed_hosts": list(remote_manifest_settings.allowed_hosts),
                }
            }
            if remote_manifest_settings is not None
            else {}
        ),
        **({"skip_manifest_storage": True} if skip_manifest_storage else {}),
        **({"warning_stacklevel": 4} if supports_stacklevel else {}),
    )
    return signed


def sign_c2pa_local_test(
    api_key: str,
    media_bytes: bytes,
    *,
    actions: list | None = None,
    assertions: list | None = None,
    tsa_api_key: str | None = None,
    trufo_tsa_url: str | None = None,
    trufo_api_url: str = TRUFO_API_URL_TEST,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    manifest_settings: ManifestSettings | None = None,
    watermark_settings: WatermarkSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    remote_manifest_settings: RemoteManifestSettings | None = None,
    skip_manifest_storage: bool = False,
) -> bytes:
    """Sign media in Local mode, through the Trufo test remote-signing endpoint.

    The media claim is built on the client while the C2PA claim-signing key
    stays server-side. This helper requires the optional ``trufo[local-sign-only]``
    dependency group (``trufo[local-full]`` when watermarking locally).

    Args:
        api_key: API key with scope ``c2pa-sign-test``.
        media_bytes: Raw bytes of the media file to sign.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        tsa_api_key: Deprecated and ignored; Trufo adds the timestamp when it signs.
        trufo_tsa_url: Deprecated and ignored; Trufo adds the timestamp when it signs.
        trufo_api_url: Base URL for the Trufo API. Controls the preprocess,
            claim-sign, and CAWG identity-sign endpoints. Defaults to the Trufo
            test host (``test.api.trufo.ai``).
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        watermark_settings: Optional local embedding profile; an explicit
            watermark action is required. These settings stay on this machine.
        branded_gp_id: ID (``gp_...``) of one of your organization's branded
            generator products; the content is signed as that product. ``test``
            may be used in place of a product ID. Omit to sign with Trufo's own
            C2PA signer.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        remote_manifest_settings: Whether, and from which hosts, to fetch a C2PA
            manifest that the input or an ingredient's media references by URL;
            omit to fetch from ``DEFAULT_REMOTE_MANIFEST_HOSTS``. Applied on this
            machine and not sent to Trufo.
        skip_manifest_storage: Ask Trufo not to keep a copy of the signed manifest;
            refused with a per-embed watermark. Please note that if this option is
            elected, Trufo's ability to assist with signing-related issues, issue
            personalized deprecation reminders, and provide content management
            features will be limited.

    Returns:
        Signed media bytes.
    """
    _warn_deprecated_tsa_args(tsa_api_key, trufo_tsa_url)
    return _sign_c2pa_local(
        api_key,
        media_bytes,
        test=True,
        actions=actions,
        assertions=assertions,
        trufo_api_url=trufo_api_url,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        watermark_settings=watermark_settings,
        branded_gp_id=branded_gp_id,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        remote_manifest_settings=remote_manifest_settings,
        skip_manifest_storage=skip_manifest_storage,
    )


def sign_c2pa_local(
    api_key: str,
    media_bytes: bytes,
    *,
    actions: list | None = None,
    assertions: list | None = None,
    tsa_api_key: str | None = None,
    trufo_tsa_url: str | None = None,
    trufo_api_url: str = TRUFO_API_URL,
    manifest_title: str | None = None,
    ingredient_title: str | None = None,
    manifest_settings: ManifestSettings | None = None,
    watermark_settings: WatermarkSettings | None = None,
    branded_gp_id: str | None = None,
    signed_input_policy: SignedInputPolicy | str | None = None,
    signed_ingredient_policy: SignedIngredientPolicy | str | None = None,
    remote_manifest_settings: RemoteManifestSettings | None = None,
    skip_manifest_storage: bool = False,
) -> bytes:
    """Sign media in Local mode, through the Trufo production remote-signing endpoint.

    The media claim is built on the client while the C2PA claim-signing key
    stays server-side. This helper requires the optional ``trufo[local-sign-only]``
    dependency group (``trufo[local-full]`` when watermarking locally).
    Requires completed Organization Validation for the caller's org; the API
    returns 403 otherwise.

    Args:
        api_key: API key with scope ``c2pa-sign-prod``.
        media_bytes: Raw bytes of the media file to sign.
        actions: Ordered list of ``[action_name, params]`` pairs (default ``[]``).
        assertions: List of ``[assertion_name, params]`` pairs (default ``[]``).
        tsa_api_key: Deprecated and ignored; Trufo adds the timestamp when it signs.
        trufo_tsa_url: Deprecated and ignored; Trufo adds the timestamp when it signs.
        trufo_api_url: Base URL for the Trufo API. Controls the preprocess,
            claim-sign, and CAWG identity-sign endpoints.
        manifest_title: Optional active-manifest title (``dc:title``); see the
            module docstring for when to set this explicitly.
        ingredient_title: Optional ``parentOf`` ingredient title (``dc:title``);
            see the module docstring for when to set this explicitly.
        manifest_settings: Optional structured C2PA manifest settings.
        watermark_settings: Optional local embedding profile; an explicit
            watermark action is required. These settings stay on this machine.
        branded_gp_id: ID (``gp_...``) of one of your organization's branded
            generator products; the content is signed as that product. Omit to
            sign with Trufo's own C2PA signer.
        signed_input_policy: What to do when the input is already C2PA-signed; omit for ``auto``.
        signed_ingredient_policy: What to do when an ingredient's media is already
            C2PA-signed; omit for ``auto``.
        remote_manifest_settings: Whether, and from which hosts, to fetch a C2PA
            manifest that the input or an ingredient's media references by URL;
            omit to fetch from ``DEFAULT_REMOTE_MANIFEST_HOSTS``. Applied on this
            machine and not sent to Trufo.
        skip_manifest_storage: Ask Trufo not to keep a copy of the signed manifest;
            refused with a per-embed watermark. Please note that if this option is
            elected, Trufo's ability to assist with signing-related issues, issue
            personalized deprecation reminders, and provide content management
            features will be limited.

    Returns:
        Signed media bytes.
    """
    _warn_deprecated_tsa_args(tsa_api_key, trufo_tsa_url)
    return _sign_c2pa_local(
        api_key,
        media_bytes,
        test=False,
        actions=actions,
        assertions=assertions,
        trufo_api_url=trufo_api_url,
        manifest_title=manifest_title,
        ingredient_title=ingredient_title,
        manifest_settings=manifest_settings,
        watermark_settings=watermark_settings,
        branded_gp_id=branded_gp_id,
        signed_input_policy=signed_input_policy,
        signed_ingredient_policy=signed_ingredient_policy,
        remote_manifest_settings=remote_manifest_settings,
        skip_manifest_storage=skip_manifest_storage,
    )


__getattr__ = deprecated_aliases(
    globals(),
    {
        "C2PAS3SignedOutput": "SignC2PAS3Result",
        "C2PAS3Upload": "GetS3UploadURLResult",
        "sign_c2pa": "sign_c2pa_cloud",
        "sign_c2pa_test": "sign_c2pa_cloud_test",
        "sign_c2pa_distributed": "sign_c2pa_local",
        "sign_c2pa_distributed_test": "sign_c2pa_local_test",
    },
)
