"""Building blocks shared by the data models."""

from __future__ import annotations

import uuid


def new_id() -> str:
    """Generates an opaque and stable identifier (32 hexadecimal characters).

    References between objects of the project (target of an action, navigation neighbor,
    default button…) go through these identifiers rather than list indexes: they survive
    insertions, deletions and reorderings. The numbers imposed by the Blu-ray format (title
    number, 16-bit ``button_id``, PlayList number…) are computed at compile time and never
    stored in the project.
    """
    return uuid.uuid4().hex
