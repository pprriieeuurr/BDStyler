"""Modèles de données du projet (purs : aucune dépendance Qt, sérialisables en JSON)."""

from __future__ import annotations

from .action import Action, ActionKind
from .base import new_id
from .button import Button, ButtonStyle, Navigation, StateStyle
from .color import BLACK, RGBA, TRANSPARENT, WHITE, is_valid_color, normalize_color, with_alpha
from .elements import ElementBase, FontStyle, ImageElement, ShapeElement, TextElement
from .enums import (
    BackgroundKind,
    ButtonState,
    Direction,
    ElementKind,
    EncodingMode,
    FitMode,
    MenuResolution,
    ScanType,
    ShapeKind,
    TextAlign,
)
from .geometry import Rect
from .media import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    STANDARD_FRAME_RATES,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    SourceChapter,
    SubtitleStreamInfo,
    VideoStreamInfo,
)
from .menu import Background, Menu, MenuElement
from .project import DiscSettings, Project
from .serialization import SerializationError, from_jsonable, to_jsonable
from .title import Chapter, SubtitleTrack, Title, TrackSelection
from .validation import Issue, Severity, validate_project

__all__ = [
    "BLACK",
    "FPS_23_976",
    "FPS_24",
    "FPS_25",
    "FPS_29_97",
    "FPS_50",
    "FPS_59_94",
    "RGBA",
    "STANDARD_FRAME_RATES",
    "TRANSPARENT",
    "WHITE",
    "Action",
    "ActionKind",
    "AudioStreamInfo",
    "Background",
    "BackgroundKind",
    "Button",
    "ButtonState",
    "ButtonStyle",
    "Chapter",
    "Direction",
    "DiscSettings",
    "ElementBase",
    "ElementKind",
    "EncodingMode",
    "FitMode",
    "FontStyle",
    "FrameRate",
    "ImageElement",
    "Issue",
    "MediaInfo",
    "Menu",
    "MenuElement",
    "MenuResolution",
    "Navigation",
    "Project",
    "Rect",
    "ScanType",
    "SerializationError",
    "Severity",
    "ShapeElement",
    "ShapeKind",
    "SourceChapter",
    "StateStyle",
    "SubtitleStreamInfo",
    "SubtitleTrack",
    "TextAlign",
    "TextElement",
    "Title",
    "TrackSelection",
    "VideoStreamInfo",
    "from_jsonable",
    "is_valid_color",
    "new_id",
    "normalize_color",
    "to_jsonable",
    "validate_project",
    "with_alpha",
]
