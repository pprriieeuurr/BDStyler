"""What a decoder holds and lists, written from the standard (ITU-T H.264 § 8.2.1.1, 8.2.4.2.1,
8.2.4.2.3, 8.2.4.3, 8.2.5.3 and 8.2.5.4.1: frames only, order of display of type 0, no long-term
picture) for the tests of ``bdmv/idr_start.py``: given the slice headers of a stream, it says for
each picture its order of display, the reference pictures of each slice (as the place in the
stream of each), and the pictures that the decoder holds afterwards.

It is written the way the standard words it (a list of ``num_ref_idx_active + 1`` places that the
operations shift, the picture with the smallest ``FrameNumWrap`` that the sliding window takes off),
not the way the code under test works things out: the tests compare the two.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bdstyler.bdmv.h264 import SliceType
from bdstyler.bdmv.h264_headers import SliceHeader

from .stream_support import Coding

Modifications = tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]


@dataclass(frozen=True)
class SliceInfo:
    """What the lists of a slice depend on."""

    kind: str  # "I", "P" or "B"
    active: tuple[int, int] = (0, 0)
    modifications: Modifications = ((), ())


@dataclass(frozen=True)
class PictureInfo:
    """What a picture says to a decoder that keeps the reference pictures."""

    frame_num: int
    poc_lsb: int
    idr: bool
    reference: bool
    adaptive: bool
    operations: tuple[tuple[int, ...], ...]
    slices: tuple[SliceInfo, ...]


def picture_of(headers: Sequence[SliceHeader]) -> PictureInfo:
    """The picture whose slices have these headers."""
    head = headers[0]
    assert head.poc_lsb is not None
    return PictureInfo(
        frame_num=head.frame_num,
        poc_lsb=head.poc_lsb,
        idr=head.is_idr,
        reference=bool(head.nal_ref_idc),
        adaptive=head.adaptive_marking,
        operations=tuple(head.operations),
        slices=tuple(
            SliceInfo(
                {SliceType.I: "I", SliceType.P: "P", SliceType.B: "B"}[header.slice_type],
                header.num_ref_idx_active,
                header.modifications,
            )
            for header in headers
        ),
    )


@dataclass(frozen=True)
class Held:
    """A reference picture that the decoder holds."""

    ident: int
    frame_num: int
    poc: int


@dataclass(frozen=True)
class Traced:
    """What the decoder does for a picture; ``ident`` is the place of the picture in the stream
    (from 0), the pictures of ``lists`` and ``named`` are those of the places they have.
    """

    ident: int
    poc: int
    frame_num: int
    reference: bool
    #: The type of each slice ("I", "P" or "B"), and the reference pictures that the decoder held
    #: when it decoded the picture (before its marking).
    kinds: tuple[str, ...]
    buffer: tuple[Held, ...]
    #: For each slice, its two lists as far as ``num_ref_idx_active`` goes (``None``: no picture).
    lists: tuple[tuple[tuple[int | None, ...], tuple[int | None, ...]], ...]
    #: For each slice, the pictures that the operations on each list name, in order.
    named: tuple[tuple[tuple[int, ...], tuple[int, ...]], ...]
    #: The reference pictures after the marking of the picture, and those it took off.
    held: frozenset[int]
    removed: frozenset[int]
    problems: tuple[str, ...]


class Model:
    """The decoder: :meth:`step` takes the pictures of a stream one after the other."""

    def __init__(self, coding: Coding) -> None:
        self.coding = coding
        self.held: list[Held] = []
        self.count = 0
        #: ``PicOrderCntMsb`` and ``pic_order_cnt_lsb`` of the previous reference picture.
        self._previous = (0, 0)

    def pic_num(self, held: Held, frame_num: int) -> int:
        """``PicNum`` of a short-term frame for the current picture (8.2.4.1): ``FrameNumWrap``."""
        return (
            held.frame_num - self.coding.max_frame_num
            if held.frame_num > frame_num
            else held.frame_num
        )

    def step(self, info: PictureInfo) -> Traced:
        coding, problems = self.coding, []
        ident, self.count = self.count, self.count + 1
        if info.idr:
            self._previous = (0, 0)
        poc, msb = self._order_of_display(info.poc_lsb)
        buffer = tuple(self.held)
        lists, named = [], []
        for slice_info in info.slices:
            both, names = self._lists(slice_info, info.frame_num, poc, problems)
            lists.append(both)
            named.append(names)
        removed: set[int] = set()
        if info.reference:
            removed = self._mark(info, ident, poc, problems)
            self._previous = (msb, info.poc_lsb)
            if len(self.held) > max(coding.max_refs, 1):
                problems.append(f"picture {ident}: {len(self.held)} reference pictures")
        return Traced(
            ident,
            poc,
            info.frame_num,
            info.reference,
            tuple(slice_info.kind for slice_info in info.slices),
            buffer,
            tuple(lists),
            tuple(named),
            frozenset(h.ident for h in self.held),
            frozenset(removed),
            tuple(problems),
        )

    # ------------------------------------------------------------------ 8.2.1.1
    def _order_of_display(self, lsb: int) -> tuple[int, int]:
        max_lsb = self.coding.max_lsb
        previous_msb, previous_lsb = self._previous
        if lsb < previous_lsb and previous_lsb - lsb >= max_lsb // 2:
            msb = previous_msb + max_lsb
        elif lsb > previous_lsb and lsb - previous_lsb > max_lsb // 2:
            msb = previous_msb - max_lsb
        else:
            msb = previous_msb
        return msb + lsb, msb

    # ------------------------------------------------------------------ 8.2.4
    def _lists(
        self, info: SliceInfo, frame_num: int, poc: int, problems: list[str]
    ) -> tuple[
        tuple[tuple[int | None, ...], tuple[int | None, ...]],
        tuple[tuple[int, ...], tuple[int, ...]],
    ]:
        if info.kind == "I":
            return ((), ()), ((), ())
        initial = self.initial_lists(self.held, info.kind, frame_num, poc)
        finals: list[tuple[int | None, ...]] = []
        names: list[tuple[int, ...]] = []
        for number in (0, 1):
            size = info.active[number]
            final, named = self._modified(
                initial[number], size, info.modifications[number], frame_num, problems
            )
            finals.append(final)
            names.append(named)
        return (finals[0], finals[1]), (names[0], names[1])

    def initial_lists(
        self, held: Sequence[Held], kind: str, frame_num: int, poc: int
    ) -> list[list[Held]]:
        """The lists 0 and 1 of a slice of ``kind`` ("P" or "B") before their modification, for a
        decoder that holds the reference pictures ``held`` (8.2.4.2.1, 8.2.4.2.3, 8.2.4.2.4).
        """
        if kind == "P":
            return [sorted(held, key=lambda h: self.pic_num(h, frame_num), reverse=True), []]
        before = sorted((h for h in held if h.poc < poc), key=lambda h: h.poc, reverse=True)
        after = sorted((h for h in held if h.poc > poc), key=lambda h: h.poc)
        initial = [before + after, after + before]
        if len(initial[1]) > 1 and initial[1] == initial[0]:
            initial[1][0], initial[1][1] = initial[1][1], initial[1][0]
        return initial

    def _modified(
        self,
        initial: list[Held],
        size: int,
        operations: tuple[tuple[int, int], ...],
        frame_num: int,
        problems: list[str],
    ) -> tuple[tuple[int | None, ...], tuple[int, ...]]:
        """``RefPicListX`` of ``size`` places once the operations of ``ref_pic_list_modification``
        (8.2.4.3.1) have named the pictures that they name, which are those that it returns too.
        """
        max_pic_num = self.coding.max_frame_num
        targets: list[Held] = []
        prediction = frame_num
        for idc, value in operations:
            difference = value + 1
            if idc == 0:
                unwrapped = (
                    prediction - difference + (max_pic_num if prediction < difference else 0)
                )
            else:
                unwrapped = (
                    prediction
                    + difference
                    - (max_pic_num if prediction + difference >= max_pic_num else 0)
                )
            prediction = unwrapped
            number = unwrapped - max_pic_num if unwrapped > frame_num else unwrapped
            target = next((h for h in self.held if self.pic_num(h, frame_num) == number), None)
            if target is None:
                problems.append(f"a list names the picture {number}, which is not held")
                continue
            targets.append(target)
        final = self.reordered(initial, size, targets, frame_num)
        return final, tuple(target.ident for target in targets)

    def reordered(
        self, initial: Sequence[Held], size: int, targets: Sequence[Held], frame_num: int
    ) -> tuple[int | None, ...]:
        """``RefPicListX`` of ``size`` places: the initial list, cut or left short, and the
        ``targets`` that the operations name put at its start one after the other, each on a
        list one place longer (8.2.4.3.1).
        """
        places: list[Held | None] = [*initial[:size]] + [None] * (size + 1 - len(initial[:size]))
        for index, target in enumerate(targets):
            number = self.pic_num(target, frame_num)
            for place in range(size, index, -1):
                places[place] = places[place - 1]
            places[index] = target
            kept = index + 1
            for place in range(kept, size + 1):
                held = places[place]
                if held is None or self.pic_num(held, frame_num) != number:
                    places[kept] = held
                    kept += 1
        return tuple(held.ident if held else None for held in places[:size])

    # ------------------------------------------------------------------ 8.2.5
    def _mark(self, info: PictureInfo, ident: int, poc: int, problems: list[str]) -> set[int]:
        removed: set[int] = set()
        if info.idr:
            removed = {held.ident for held in self.held}
            self.held = []
        elif info.adaptive:
            for kind, *arguments in info.operations:
                if kind != 1:
                    problems.append(f"memory management operation {kind}")
                    continue
                number = info.frame_num - (arguments[0] + 1)
                victim = next(
                    (h for h in self.held if self.pic_num(h, info.frame_num) == number), None
                )
                if victim is None:
                    problems.append(f"an operation takes off the picture {number}, not held")
                    continue
                self.held.remove(victim)
                removed.add(victim.ident)
        elif len(self.held) == max(self.coding.max_refs, 1):
            victim = min(self.held, key=lambda held: self.pic_num(held, info.frame_num))
            self.held.remove(victim)
            removed.add(victim.ident)
        self.held.append(Held(ident, info.frame_num, poc))
        return removed


def trace(pictures: Sequence[Sequence[SliceHeader]], coding: Coding) -> list[Traced]:
    """What a decoder does for each picture of a stream, given the slice headers of each."""
    model = Model(coding)
    return [model.step(picture_of(headers)) for headers in pictures]
