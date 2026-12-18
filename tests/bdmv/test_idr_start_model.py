"""The lists and the marking that ``bdmv/idr_start.py`` works out, against a model of a decoder
(``dpb_model``) that is written from the standard and knows nothing of how the code under test
works: streams of random pictures (leading pictures, B pictures that are references, reordered
lists, operations that unmark, numbers that come round) are cut at an I picture, and either

* the code refuses the stream, and the model says that a picture of it needs what the copy has not,
  or has lists that the copy makes in another order (the reason and the picture it names are the
  ones that the model finds first), or
* the code refuses a stream coded in CAVLC because the header of a slice changes by a number of
  bits that is not a multiple of 8 (that is no business of the model, which does not read the
  data: it is only told that no picture before that one was in the wrong), or
* the code writes the copy, and the model finds in it, for each picture that stays, the reference
  pictures that it found in the source, in the same lists, and the same pictures in the buffer.

That is what makes the copy decode as the source did, without a decoder.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from random import Random

import pytest

from bdstyler.bdmv.idr_start import IdrStartRefused, make_first_picture_idr

from .dpb_model import Held, Model, PictureInfo, SliceInfo, Traced, trace
from .idr_support import build
from .stream_support import Coding, Pic, marking_problems

REASONS = {
    "freed": "une image retirée libère une image qui reste en mémoire",
    "names": "le réordonnancement des listes nomme une image qui manque",
    "relies": "une image s'appuie sur une image retirée",
    "order": "les listes de références changeraient sans les images retirées",
    "msb": "ordre d'affichage qui ne se déduit pas des nouveaux numéros",
}
MISALIGNED = (
    "image {number} : données CAVLC à décaler d'un nombre de bits qui n'est pas un multiple de 8"
)


def info_of(pic: Pic, frame_num: int, coding: Coding) -> PictureInfo:
    """What the picture ``pic`` says to a decoder (with the ``frame_num`` it is given)."""
    active = pic.active or coding.default_refs
    if pic.kind == "I":
        slice_info = SliceInfo("I")
    else:
        slice_info = SliceInfo(pic.kind, (active[0], active[1] if pic.kind == "B" else 0), pic.mods)
    return PictureInfo(
        frame_num,
        pic.poc % coding.max_lsb,
        pic.idr,
        pic.ref,
        pic.ops is not None,
        pic.ops or (),
        (slice_info,),
    )


def structure(rng: Random, first: int) -> list[tuple[str, bool, int]]:
    """The pictures that follow the first one, in the order of decoding: (type, reference?, order
    of display). The leading pictures come first, then a run of anchors (P pictures, a few I
    pictures) each followed by the B pictures that are shown before it.
    """
    steps: list[tuple[str, bool, int]] = []
    leading = rng.sample(range(2, 14, 2), rng.randint(0, 4))
    kept_as_reference = rng.choice((0.1, 0.5, 0.9))  # how many of the leading B pictures are
    for offset in leading:
        kind = "B" if rng.random() < 0.7 else "P"
        steps.append(
            (kind, rng.random() < (kept_as_reference if kind == "B" else 0.7), first - offset)
        )
    shown = first
    for _ in range(rng.randint(2, 7)):
        anchor = shown + rng.choice((4, 6, 8))
        kind = "I" if rng.random() < 0.15 else "P"
        steps.append((kind, kind == "I" or rng.random() < 0.9, anchor))
        for place in range(rng.randint(0, min(2, (anchor - shown) // 2 - 1))):
            steps.append(("B", rng.random() < 0.25, shown + 2 * (place + 1)))
        shown = anchor
    return steps


def swapping_structure(rng: Random, first: int, leading: int) -> list[tuple[str, bool, int]]:
    """The pictures that follow the first one in a stream that is made to have the second list of
    a B picture swapped in the copy and not in the source (8.2.4.2.4): ``leading`` reference
    pictures that are shown before the first one, two anchors, and then one or two B pictures,
    most of them shown between the first picture and the first anchor. The buffer is small, so
    that the second anchor often takes the first picture off it: those B pictures then find the
    two anchors after them, and the pictures that are left out before them.
    """
    steps = [
        ("B" if rng.random() < 0.5 else "P", True, first - 2 * (place + 1))
        for place in range(leading)
    ]
    anchors = [first + rng.choice((4, 6, 8))]
    anchors.append(anchors[0] + rng.choice((4, 6, 8)))
    steps += [("P", True, poc) for poc in anchors]
    free = [poc for poc in range(first + 2, anchors[1], 2) if poc not in anchors]
    early = [poc for poc in free if poc < anchors[0]]
    shown: list[int] = []
    for _ in range(rng.randint(1, 2)):
        pool = [poc for poc in (early if rng.random() < 0.7 else free) if poc not in shown]
        if pool:
            shown.append(rng.choice(pool))
    steps += [("B", rng.random() < 0.3, poc) for poc in shown]
    return steps


def operations_naming(
    rng: Random, model: Model, coding: Coding, frame_num: int, targets: list[Held]
) -> tuple[tuple[int, int], ...]:
    """Operations on a list that name ``targets`` one after the other (8.2.4.3.1): each is counted
    from the picture number of the one before, up or down.
    """
    operations = []
    prediction = frame_num
    for target in targets:
        number = model.pic_num(target, frame_num) % coding.max_frame_num
        forward = rng.random() < 0.5
        gap = (number - prediction if forward else prediction - number) % coding.max_frame_num
        operations.append((1 if forward else 0, (gap or coding.max_frame_num) - 1))
        prediction = number
    return tuple(operations)


def picture(
    rng: Random,
    model: Model,
    coding: Coding,
    step: tuple[str, bool, int],
    frame_num: int,
    explicit: float,
    start: int,
    *,
    swapping: bool = False,
) -> Pic:
    """A picture whose lists and marking are legal for what the buffer holds; ``explicit``: how
    often it takes pictures off by operations when the buffer is not full (it always does when it
    is full and the window is not to say which); ``start``: the order of display of the first
    picture of the stream, before which the pictures that are left out are shown. When the buffer
    holds some of them, the lists of the picture often leave them out. In a stream that is made to
    have the second list swapped (``swapping``), they always do, the second list of the B pictures
    is one picture longer than what it names at times (the initial list makes up the rest), and
    the window takes the pictures off the buffer more often than the operations do.
    """
    kind, reference, poc = step
    held = model.held
    kept = [h for h in held if h.poc >= start]
    careful = bool(kept) and len(kept) < len(held) and rng.random() < (0.95 if swapping else 0.75)
    active = None
    mods: tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]] = ((), ())
    if kind != "I":
        sizes = list(coding.default_refs)
        override = careful or rng.random() < 0.6
        lists = []
        for number in range(2 if kind == "B" else 1):
            if careful:
                longer = swapping and kind == "B" and number == 1
                targets = rng.sample(kept, rng.randint(0 if longer else 1, min(2, len(kept))))
                sizes[number] = len(targets)
                if longer:
                    sizes[number] += rng.randint(0 if targets else 1, 1)
            else:
                if override:
                    sizes[number] = rng.randint(1, min(len(held) + (rng.random() < 0.1), 4))
                count = rng.randint(1, min(2, sizes[number]))
                targets = [rng.choice(held) for _ in range(count)] if rng.random() < 0.45 else []
            lists.append(operations_naming(rng, model, coding, frame_num, targets))
        active = (sizes[0], sizes[1]) if override else None
        mods = (lists[0], lists[1] if kind == "B" else ())
    operations = None
    full = len(held) >= coding.max_refs
    if reference and rng.random() < ((0.15 if swapping else 0.5) if full else explicit):
        taken = rng.randint(1 if full else 0, len(held))
        victims = rng.sample(held, taken)
        operations = tuple(
            (1, frame_num - model.pic_num(victim, frame_num) - 1) for victim in victims
        )
    return Pic(kind, poc=poc, ref=reference, ops=operations, mods=mods, active=active)


def generate(seed: int) -> tuple[Coding, list[Pic]] | None:
    """A stream that is legal and whose order of display is the one it was made for; ``None`` if
    the numbers of the order of display could not tell it (two reference pictures too far apart
    for the lsb).
    """
    rng = Random(seed)
    swapping = seed % 4 == 3  # one stream in four is made to have the second list swapped
    leading = rng.randint(1, 2) if swapping else 0
    coding = Coding(
        cabac=rng.random() < 0.8,  # CAVLC data moves with its header: most such streams are refused
        log2_max_poc_lsb=rng.choice((5, 6)),
        max_refs=leading + 1 + rng.randint(1, 3) if swapping else rng.randint(2, 5),
    )
    model = Model(coding)
    explicit = rng.choice((0.0, 0.1, 0.3))
    first = rng.randrange(0, 90)
    frame_num = rng.randrange(coding.max_frame_num)
    pictures = [Pic("I", poc=first, frame_num=frame_num)]
    start = model.step(info_of(pictures[0], frame_num, coding))
    assert not start.problems
    for step in swapping_structure(rng, first, leading) if swapping else structure(rng, first):
        frame_num = (frame_num + 1) % coding.max_frame_num
        pic = picture(rng, model, coding, step, frame_num, explicit, start.poc, swapping=swapping)
        traced = model.step(info_of(pic, frame_num, coding))
        assert not traced.problems, (seed, traced.problems)
        if traced.poc - start.poc != pic.poc - first:
            return None
        pictures.append(pic)
        if not pic.ref:
            frame_num -= 1  # the next picture is numbered from the last reference picture
    return coding, pictures


def copy_lists(
    traced: Traced, dropped: set[int], coding: Coding
) -> tuple[tuple[tuple[int | None, ...], tuple[int | None, ...]], ...]:
    """The lists that the slices of a picture of the source would have in a decoder that holds
    the reference pictures but those that are left out, if the operations on them named the same
    pictures: the initial lists are made again from what it holds (they depend on it: the second
    one is swapped when it is the same as the first), the pictures that the operations name come
    first, and the lists are as long as they were.
    """
    model = Model(coding)
    kept = [held for held in traced.buffer if held.ident not in dropped]
    both = []
    for kind, lists, named in zip(traced.kinds, traced.lists, traced.named, strict=True):
        if kind == "I":
            both.append(lists)
            continue
        initial = model.initial_lists(kept, kind, traced.frame_num, traced.poc)
        sides = []
        for number in (0, 1):
            targets = [next(h for h in traced.buffer if h.ident == x) for x in named[number]]
            sides.append(
                model.reordered(initial[number], len(lists[number]), targets, traced.frame_num)
            )
        both.append((sides[0], sides[1]))
    return tuple(both)


def first_violation(
    source: list[Traced], dropped: set[int], coding: Coding
) -> tuple[int, set[str]] | None:
    """The first picture of the source (counted from 1) that the copy cannot do as the source
    did, and why: what the model of a decoder finds, in the order of the stream.
    """
    first = source[0].poc
    previous = 0  # the order of display of the last reference picture that stays
    for traced in source[1:]:
        kinds: set[str] = set()
        if traced.ident in dropped:
            if traced.removed - dropped:
                kinds.add("freed")
        else:
            if not -coding.max_lsb // 2 < traced.poc - first - previous <= coding.max_lsb // 2:
                kinds.add("msb")
            if traced.reference:
                previous = traced.poc - first
            for lists, named in zip(traced.lists, traced.named, strict=True):
                for number in (0, 1):
                    if dropped & set(named[number]):
                        kinds.add("names")
                    if dropped & {ident for ident in lists[number] if ident is not None}:
                        kinds.add("relies")
            if copy_lists(traced, dropped, coding) != traced.lists:
                kinds.add("order")
        if kinds:
            return traced.ident + 1, kinds
    return None


def check(seed: int, tmp_path: Path) -> list[str]:
    """Cuts the stream of the seed and compares the work of the code with the model's; returns
    the outcomes that were seen (to know what the streams made of).
    """
    generated = generate(seed)
    if generated is None:
        return ["skipped"]
    coding, pictures = generated
    built = build(tmp_path, pictures, coding)
    old = built.old()
    source = trace([seen.headers for seen in old], coding)
    assert all(not traced.problems for traced in source), (seed, source)
    first = source[0].poc
    assert [traced.poc - first for traced in source] == [
        pic.poc - pictures[0].poc for pic in pictures
    ]
    dropped = {traced.ident for traced in source[1:] if traced.poc < first}
    expected = first_violation(source, dropped, coding)
    try:
        result = make_first_picture_idr(built.path, ffmpeg=None)
    except IdrStartRefused as refusal:
        if not coding.cabac and (
            match := re.fullmatch(MISALIGNED.format(number="(\\d+)"), refusal.reason)
        ):
            # the pictures before the one that was refused were right (the planner comes first)
            assert expected is None or expected[0] > int(match[1]), (seed, refusal.reason, expected)
            return ["misaligned"]
        assert expected is not None, (seed, refusal.reason)
        number, kinds = expected
        reasons = {kind for kind in kinds if REASONS[kind] in refusal.reason}
        assert reasons and f"image {number} : " in refusal.reason, (seed, refusal.reason, expected)
        return [f"refused: {kind}" for kind in sorted(reasons)]
    assert expected is None, (seed, f"accepted, but picture {expected[0]} is {expected[1]}")
    kept = [traced.ident for traced in source if traced.ident not in dropped]
    new = built.new()
    converted = trace([seen.headers for seen in new], coding)
    assert (result.dropped, result.renumbered) == (len(dropped), len(kept)), seed
    assert len(converted) == len(kept)
    assert all(not traced.problems for traced in converted), (seed, converted)
    assert marking_problems([seen.headers[0] for seen in new], coding) == [], seed
    place = dict(enumerate(kept))  # the place of a picture of the copy in the source
    outcomes = ["accepted"]
    for number, traced in enumerate(converted):
        before = source[place[number]]
        assert traced.poc == before.poc - first, (seed, number)
        for lists, was in zip(traced.lists, before.lists, strict=True):
            for side in (0, 1):
                listed = tuple(None if x is None else place[x] for x in lists[side])
                assert listed == was[side], (seed, number, side, listed, was[side])
        assert {place[x] for x in traced.held} == before.held - dropped, (seed, number)
        converted_marking = new[number].headers[0].adaptive_marking
        if converted_marking and not old[place[number]].headers[0].adaptive_marking:
            outcomes.append("made explicit")
    if dropped:
        outcomes.append("with leading pictures")
    return outcomes


class TestAgainstTheModel:
    def test_the_streams_are_cut_as_a_decoder_would_have_them(self, tmp_path: Path) -> None:
        seen: Counter[str] = Counter()
        for seed in range(400):
            folder = tmp_path / str(seed)
            folder.mkdir()
            seen.update(set(check(seed, folder)))
        # the streams are not all of one kind: the work is checked in each of its ways
        assert seen["accepted"] > 100, seen
        assert seen["skipped"] < 40, seen
        assert seen["with leading pictures"] > 100, seen
        assert seen["made explicit"] > 10, seen
        assert seen["misaligned"] > 10, seen
        for kind in ("freed", "names", "relies", "order"):
            assert seen[f"refused: {kind}"] > 5, seen


def info(
    frame_num: int,
    lsb: int,
    kind: str = "P",
    *,
    reference: bool = True,
    operations: tuple[tuple[int, ...], ...] | None = None,
    modifications: tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]] = ((), ()),
    active: tuple[int, int] = (1, 0),
) -> PictureInfo:
    """A picture of a stream that the model is shown by hand."""
    return PictureInfo(
        frame_num,
        lsb,
        False,
        reference,
        operations is not None,
        operations or (),
        (SliceInfo(kind, active, modifications),),
    )


class TestTheModel:
    """What the model says of pictures that are worked out by hand: if it did not know what the
    standard says, the comparison above would prove nothing.
    """

    def test_the_list_of_a_p_picture_goes_by_decreasing_picture_numbers_round_the_wrap(
        self,
    ) -> None:
        model = Model(Coding(max_refs=4))
        for number, frame_num in enumerate((14, 15, 0)):
            model.step(info(frame_num, 2 * number))
        # PicNum: 14 - 16, 15 - 16, 0, and the picture of 1 comes next
        traced = model.step(info(1, 6, active=(3, 0)))
        assert traced.lists == (((2, 1, 0), ()),)

    def test_the_lists_of_a_b_picture_go_by_the_order_of_display(self) -> None:
        model = Model(Coding(max_refs=4))
        model.step(info(0, 0))
        model.step(info(1, 16))
        traced = model.step(info(2, 8, "B", reference=False, active=(2, 2)))
        assert traced.lists == (((0, 1), (1, 0)),)

    def test_the_second_list_has_its_first_two_pictures_swapped_when_it_is_the_first_list(
        self,
    ) -> None:
        model = Model(Coding(max_refs=4))
        model.step(info(0, 0))
        model.step(info(1, 4))
        traced = model.step(info(2, 8, "B", reference=False, active=(2, 2)))
        assert traced.lists == (((1, 0), (0, 1)),)

    def test_an_operation_puts_a_picture_first_and_takes_it_from_where_it_was(self) -> None:
        model = Model(Coding(max_refs=4))
        for number in range(3):
            model.step(info(number, 2 * number))
        # frame_num 3: the list is (2, 1, 0); 3 - 2 is 1, then 1 + 1 is 2: (1, 2, 0)
        traced = model.step(
            info(3, 6, modifications=(((0, 1), (1, 0)), ()), active=(3, 0)),
        )
        assert traced.lists == (((1, 2, 0), ()),)
        assert traced.named == (((1, 2), ()),)

    def test_the_same_picture_twice_in_a_row_is_twice_in_the_list(self) -> None:
        model = Model(Coding(max_refs=4))
        for number in range(2):
            model.step(info(number, 2 * number))
        traced = model.step(info(2, 4, modifications=(((0, 0), (0, 15)), ()), active=(3, 0)))
        assert traced.lists == (((1, 1, 0), ()),)

    def test_the_sliding_window_takes_off_the_smallest_frame_num_wrap(self) -> None:
        model = Model(Coding(max_refs=2))
        for number, frame_num in enumerate((15, 0)):
            model.step(info(frame_num, 2 * number))
        # the picture of 15 is the older of the two, though its frame_num is the larger
        traced = model.step(info(1, 4))
        assert traced.removed == {0} and traced.held == {1, 2}

    def test_an_operation_names_a_picture_by_its_number_all_the_way_round(self) -> None:
        model = Model(Coding(max_refs=3))
        for number, frame_num in enumerate((14, 15)):
            model.step(info(frame_num, 2 * number))
        traced = model.step(info(0, 4, operations=((1, 1),)))  # 0 - 2 is 14
        assert traced.removed == {0} and traced.held == {1, 2}

    @pytest.mark.parametrize(
        ("first", "second", "difference"), [(12, 4, 8), (4, 12, 8), (4, 14, -6), (14, 4, 6)]
    )
    def test_the_order_of_display_goes_by_the_nearest(
        self, first: int, second: int, difference: int
    ) -> None:
        # the lsb has 16 values: eight away is ahead, more than eight away is behind (8.2.1.1)
        model = Model(Coding(log2_max_poc_lsb=4, max_refs=4))
        before = model.step(info(0, first)).poc
        assert model.step(info(1, second)).poc - before == difference

    def test_a_picture_that_is_not_a_reference_does_not_change_what_the_order_is_counted_from(
        self,
    ) -> None:
        model = Model(Coding(log2_max_poc_lsb=4, max_refs=4))
        model.step(info(0, 0))
        model.step(info(1, 6, reference=False))
        assert model.step(info(1, 14)).poc == -2
