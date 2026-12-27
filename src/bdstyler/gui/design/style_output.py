"""The style sheet rules of compiling, burning and diagnosing.

Added to those of :mod:`.theme`. They are kept to the dialogs of this part (by their object
names), so that they change nothing elsewhere.
"""

from __future__ import annotations

from dataclasses import asdict

from .tokens import Theme, mix

__all__ = ["rules"]

_DIALOGS = ("#compileDialog", "#burnDialog", "#diagnosisDialog", "#taskDialog")


def rules(colors: Theme) -> str:
    """The rules of compiling, burning and diagnosing, in ``colors``."""
    values = asdict(colors)
    # the ground of a result, tinted by its outcome: the words keep 4.5:1 on it
    for outcome, color in (("success", colors.success), ("error", colors.danger)):
        values[f"result_{outcome}"] = mix(colors.card, color, 0.1)
    buttons = "".join(_BUTTONS.format(root=root, **values) for root in _DIALOGS)
    return buttons + _RULES.format(**values)


# A secondary button that Enter would press (the focused one) is marked, not made primary.
_BUTTONS = """
{root} #dialogFooter QPushButton {{ min-height: 22px; border-radius: 8px; }}
{root} QPushButton[variant="secondary"]:default {{
    background: {control}; color: {text}; border: 1px solid {accent}; font-weight: 400;
}}
{root} QPushButton[variant="secondary"]:default:hover {{ background: {hover}; }}
{root} QPushButton[variant="secondary"]:default:pressed {{ background: {pressed}; }}
{root} QPushButton[variant="danger"]:default {{
    background: {control}; color: {danger}; border: 1px solid {accent}; font-weight: 400;
    padding: 5px 14px;
}}
{root} QPushButton[variant="danger"]:default:hover {{ background: {hover}; }}
{root} QPushButton[variant="link"]:default {{
    background: transparent; color: {link}; border: 1px solid {accent}; padding: 1px 3px;
    font-weight: 400;
}}
"""

_RULES = """
/* ==== compiling, burning, diagnosing ======================================= */
#headerPill {{ background: {canvas}; border: 1px solid {field_border}; border-radius: 12px; }}
#headerPill QLabel {{ color: {text_soft}; font-size: 12px; font-weight: 600; }}
#checkList {{ background: {canvas}; border: 1px solid {border}; border-radius: 8px; padding: 4px; }}
#checkList:focus {{ border-color: {accent}; }}

#progressCard, #imageCard {{
    background: {card}; border: 1px solid {border}; border-radius: 10px;
}}
QLabel#stepLabel {{ font-size: 14px; font-weight: 600; }}
QLabel#percentLabel {{ color: {link}; font-size: 14px; font-weight: 700; }}
QLabel#timeLabel {{ color: {muted}; font-size: 12px; }}
QPlainTextEdit#runLog {{
    background: {canvas}; color: {text_soft}; border-color: {border}; font-size: 12px;
}}
QPlainTextEdit#runLog:focus {{ border-color: {accent}; }}
QProgressBar[outcome="succeeded"]::chunk {{ background: {success}; }}
QProgressBar[outcome="failed"]::chunk {{ background: {danger}; }}
QProgressBar[outcome="cancelled"]::chunk {{ background: {subtle}; }}
QProgressBar[outcome="doubtful"]::chunk {{ background: {warning}; }}
QLabel#resultLabel, QLabel#verdictLabel {{
    background: {card}; border: 1px solid {border}; border-radius: 8px; padding: 7px 12px;
}}
QLabel#resultLabel[tone="success"], QLabel#verdictLabel[tone="success"] {{
    background: {result_success}; border-color: {success};
}}
QLabel#resultLabel[tone="error"], QLabel#verdictLabel[tone="error"] {{
    background: {result_error}; border-color: {danger};
}}

QLabel#formatNote, QLabel#burnSafetyNote {{
    background: {warning_soft}; color: {warning_text}; border-radius: 7px; padding: 6px 10px;
    font-size: 12px;
}}
/* A series waits for its next disc: the step asks the user to insert it. */
#progressCard[waiting="true"] {{ border: 2px solid {warning}; }}
QLabel#stepLabel[waiting="true"] {{ color: {warning_text}; font-size: 16px; }}
#rateSuggestion {{ background: {accent_soft}; border-radius: 7px; }}
QLabel#burnNote {{ color: {muted}; font-size: 12px; }}
/* The look of the subtitles: the heading above is its title, not the group box. */
#compileDialog QGroupBox#subtitleLook {{ border: none; margin: 0; padding: 0; font-weight: 400; }}
#compileDialog QGroupBox#subtitleLook::title {{
    color: transparent; width: 0; height: 0; margin: 0; padding: 0; top: 0;
}}
QTextBrowser#reportView {{ background: {canvas}; border-color: {border}; }}
QTextBrowser#reportView:focus {{ border-color: {accent}; }}
"""
