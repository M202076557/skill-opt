"""Extended MockBackend with coding-agent rules for Fable PoC."""
from __future__ import annotations

from skillopt_sleep.backend import MockBackend


class FableMockBackend(MockBackend):
    """Mock backend that understands Fable-derived coding task rules."""

    RULE_TEXT = {
        **MockBackend.RULE_TEXT,
        "inspect-before-edit": (
            "Before editing or writing files, read the target file or list the "
            "directory to confirm paths and current contents."
        ),
        "verify-shell-output": (
            "After running shell commands, quote the relevant output lines that "
            "justify the next step."
        ),
        "confirm-browser-action": (
            "Before browser navigation, state the target URL and what evidence you "
            "expect to collect."
        ),
        "state-plan-first": (
            "Start with a short numbered plan before taking the first action."
        ),
    }
