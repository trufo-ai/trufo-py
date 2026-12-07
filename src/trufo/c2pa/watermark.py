# Copyright 2025-2026 Trufo, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""User-facing C2PA watermark types supported by Trufo."""

from dataclasses import dataclass
from enum import Enum


class WatermarkProfile(str, Enum):
    """Local watermark embedding profile."""

    DEFAULT = "default"
    FAST = "fast"


@dataclass(frozen=True)
class WatermarkSettings:
    """Local watermark execution settings, separate from the watermark action.

    ``profile`` accepts ``"default"`` or ``"fast"``. Default uses CPU FP32 and
    independent video frames. Fast permits supported CPU BF16 for images and
    currently interpolates four-frame residual anchors in video containers,
    trading robustness for CPU throughput. CUDA is selected automatically when
    available; fast video uses FP32 anchors and is not recommended on GPU.
    Audio uses the same encoder in both profiles.
    These settings do not request watermarking or enter the C2PA manifest.
    """

    profile: WatermarkProfile = WatermarkProfile.DEFAULT

    def __post_init__(self) -> None:
        try:
            object.__setattr__(self, "profile", WatermarkProfile(self.profile))
        except (TypeError, ValueError) as exc:
            raise ValueError("Watermark profile must be 'default' or 'fast'.") from exc


class WatermarkEffort(str, Enum):
    """Failure tolerance of an explicit watermark request.

    Watermarking is off by default; a ``["watermark", {...}]`` action requests
    it, and ``effort_policy`` sets what happens when it cannot be applied. A
    bare watermark action defaults to ``REQUIRE``.
    """

    # any failure (unsupported format or runtime) fails the sign
    REQUIRE = "require"
    # an unsupported format is skipped with a warning; a runtime failure on a
    # supported format fails the sign
    REQUIRE_IF_SUPPORTED = "require_if_supported"
    # any failure is skipped with a warning
    BEST_EFFORT = "best_effort"


class WatermarkIDAllocationMode(str, Enum):
    """How the embedded watermark ID is allocated.

    A watermark action's ``wid_allocation_mode`` selects it. A bare watermark
    action defaults to ``PER_EMBED``.
    """

    # a new watermark ID for this embed
    PER_EMBED = "per_embed"
    # the watermark ID of a registered AI system for the request's AI involvement
    PER_AI_SYSTEM = "per_ai_system"
    # reserved; requesting this mode raises NotImplementedError
    PER_ASSET = "per_asset"

    @staticmethod
    def validate(mode: str) -> "WatermarkIDAllocationMode":
        selected = WatermarkIDAllocationMode(mode)
        if selected == WatermarkIDAllocationMode.PER_ASSET:
            raise NotImplementedError("Per-asset watermark ID allocation is not supported.")
        return selected


class WatermarkStrength(str, Enum):
    """Strength of the embedded watermark.

    A watermark action's ``wm_strength`` selects it. A bare watermark action
    defaults to ``DEFAULT``.
    """

    DEFAULT = "default"
    # a lower-distortion audio mark, for audio where fidelity is important;
    # images and video frames are marked as with DEFAULT
    LIGHT = "light"

    @staticmethod
    def validate(strength: str) -> "WatermarkStrength":
        try:
            return WatermarkStrength(strength)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "InvalidWmStrength: The watermark 'wm_strength' parameter must be "
                "'default' or 'light'."
            ) from exc


# TODO(sunset-2027-01-31): WatermarkMode and the watermark 'mode' parameter go;
# successor WatermarkIDAllocationMode
class WatermarkMode(str, Enum):
    """Deprecated: use WatermarkIDAllocationMode.

    What the embedded watermark ID resolves to. A watermark action's ``mode``
    selects the kind of mark; ``WatermarkIDAllocationMode.PER_EMBED`` replaces
    ``PROVENANCE``.
    """

    # a per-content mark linked to this signing record
    PROVENANCE = "provenance"
    # reserved; requesting this mode raises NotImplementedError
    COMPLIANCE = "compliance"

    @staticmethod
    def validate(mode: str) -> None:
        """Reject unsupported modes before sending a request or invoking the engine."""
        try:
            selected = WatermarkMode(mode)
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid watermark mode.") from exc
        if selected == WatermarkMode.COMPLIANCE:
            raise NotImplementedError("Compliance watermarking is not supported.")
