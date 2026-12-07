# Copyright 2025-2026 Trufo, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Public C2PA types for the Trufo SDK."""

from trufo.c2pa.actions import TrufoAction
from trufo.c2pa.ai_system import AIInvolvement
from trufo.c2pa.assertions import UserAssertion
from trufo.c2pa.manifest import (
    DEFAULT_REMOTE_MANIFEST_HOSTS,
    ManifestSettings,
    RemoteManifestSettings,
    SignedIngredientPolicy,
    SignedInputPolicy,
)
from trufo.c2pa.redactions import RedactableAssertion, RedactionReason
from trufo.c2pa.source_types import DigitalSourceType
from trufo.c2pa.thumbnails import ThumbnailPolicy, ThumbnailSettings, ThumbnailSize
from trufo.c2pa.watermark import (
    WatermarkEffort,
    WatermarkIDAllocationMode,
    WatermarkMode,
    WatermarkProfile,
    WatermarkSettings,
    WatermarkStrength,
)

__all__ = [
    "AIInvolvement",
    "DEFAULT_REMOTE_MANIFEST_HOSTS",
    "DigitalSourceType",
    "ManifestSettings",
    "RedactableAssertion",
    "RedactionReason",
    "RemoteManifestSettings",
    "SignedIngredientPolicy",
    "SignedInputPolicy",
    "ThumbnailPolicy",
    "ThumbnailSettings",
    "ThumbnailSize",
    "TrufoAction",
    "UserAssertion",
    "WatermarkEffort",
    "WatermarkIDAllocationMode",
    "WatermarkMode",
    "WatermarkProfile",
    "WatermarkSettings",
    "WatermarkStrength",
]
