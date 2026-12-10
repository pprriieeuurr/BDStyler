"""Data models of the project (pure: no Qt dependency, serializable to JSON)."""

from __future__ import annotations

from .action import Action, ActionKind
from .base import new_id
from .button import Button, ButtonStyle, Navigation, StateStyle
from .color import BLACK, RGBA, TRANSPARENT, WHITE, is_valid_color, normalize_color, with_alpha
from .coloring import Coloring, ColorSlot
from .elements import ElementBase, FontStyle, ImageElement, ShapeElement, TextElement
from .enums import (
    BackgroundKind,
    ButtonState,
    Direction,
    DiscType,
    ElementKind,
    EncodingMode,
    FitMode,
    GuideOrientation,
    MenuResolution,
    ScanType,
    ShapeKind,
    SubtitleColor,
    SubtitleSize,
    TextAlign,
    VideoQuality,
)
from .geometry import Rect
from .guides import Guide
from .media import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    STANDARD_FRAME_RATES,
    TERMINOLOGIC_LANGUAGES,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    SourceChapter,
    SubtitleStreamInfo,
    VideoStreamInfo,
)
from .menu import Background, Menu, MenuElement, MenuMusic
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
    "TERMINOLOGIC_LANGUAGES",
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
    "ColorSlot",
    "Coloring",
    "Direction",
    "DiscSettings",
    "DiscType",
    "ElementBase",
    "ElementKind",
    "EncodingMode",
    "FitMode",
    "FontStyle",
    "FrameRate",
    "Guide",
    "GuideOrientation",
    "ImageElement",
    "Issue",
    "MediaInfo",
    "Menu",
    "MenuElement",
    "MenuMusic",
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
    "SubtitleColor",
    "SubtitleSize",
    "SubtitleStreamInfo",
    "SubtitleTrack",
    "TextAlign",
    "TextElement",
    "Title",
    "TrackSelection",
    "VideoQuality",
    "VideoStreamInfo",
    "from_jsonable",
    "is_valid_color",
    "new_id",
    "normalize_color",
    "to_jsonable",
    "validate_project",
    "with_alpha",
]
