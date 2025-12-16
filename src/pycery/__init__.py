from dataclasses import dataclass
from functools import cached_property, reduce
from random import choice
import re
from typing import Iterable, Self

__all__ = [
    "SubstitutionId",
    "LiteralSegment",
    "Segment",
    "Segments",
    "Choices",
    "Substitutions",
    "PyCeryError",
    "FlatteningError",
    "LookupError",
]


class SubstitutionId:
    substitution_id: str
    pat = re.compile(r"^#(?P<subst_id>[\w_-]+)#$")
    flattened: bool = False
    literal: str | None = None

    def __init__(self, subst_id: str):
        self.substitution_id = subst_id

    @property
    def orig(self):
        return f"#{self.substitution_id}#"

    @classmethod
    def from_str(cls, raw: str) -> Self:
        match = cls.pat.match(raw)
        if match is None:
            raise ValueError(raw)
        # do we also want to lowercase?
        return cls(match.group("subst_id"))

    def __eq__(self, o) -> bool:
        if isinstance(o, SubstitutionId):
            return self.substitution_id == o.substitution_id
        return False

    def __hash__(self):
        return self.pat.__hash__() & self.substitution_id.__hash__()

    def __str__(self):
        return self.orig

    def __repr__(self):
        return f"SubstitutionId({self.orig})"


@dataclass
class LiteralSegment:
    literal: str
    flattened: bool = True
    substitution_id: SubstitutionId | None = None

    def __str__(self):
        return self.literal

    def __repr__(self):
        return f"LiteralSegment({self.literal})"

    def __eq__(self, o) -> bool:
        if isinstance(o, LiteralSegment):
            return self.literal == o.literal
        return False


type Segment = SubstitutionId | LiteralSegment


class Segments:
    segments: list[Segment]
    subst_id_pat = re.compile(r"#(?P<subst_id>[\w_-]+)#")

    def __init__(self, segments: list[Segment]):
        self.segments = segments

    @classmethod
    def from_str(cls, s: str):
        segments = []
        curr = s
        while len(s) > 0:
            m = cls.subst_id_pat.search(curr)
            if m is None:
                segments.append(LiteralSegment(curr))
                return cls(segments)
            else:
                segments.append(LiteralSegment(curr[: m.start()]))
                segments.append(SubstitutionId(m.group("subst_id")))
                curr = curr[m.end() :]

    @property
    def all_flattened(self) -> bool:
        for seg in self.segments:
            if not seg.flattened:
                return False
        return True

    @cached_property
    def substitution_ids(self) -> set[SubstitutionId]:
        return {seg for seg in self.segments if not seg.flattened}

    def concatenate(self) -> str:
        [first_seg, *rest] = self.segments
        if not first_seg.flattened:
            raise FlatteningError(first_seg)
        first = first_seg.literal
        for segment in rest:
            if not segment.flattened:
                raise FlatteningError(segment)
            else:
                first += segment.literal
        return first

    def flatten(self, substitutions: "Substitutions"):
        while not self.all_flattened:
            flattened: [Segment] = []
            for segment in self.segments:
                if segment.flattened:
                    flattened.append(segment)
                else:
                    substitution = substitutions.substitute(segment).flatten(
                        substitutions
                    )
                    flattened.extend(substitution.segments)
            self.segments = flattened
        return self

    def __str__(self):
        return f"[{', '.join((str(seg) for seg in self.segments))}]"

    def __eq__(self, o) -> bool:
        if isinstance(o, Segments):
            for this, that in zip(self.segments, o.segments):
                if this != that:
                    return False
            return True
        return False


@dataclass
class Choices:
    choices: list[Segments]

    def pick(self) -> Segments:
        return choice(self.choices)

    @cached_property
    def substitution_ids(self) -> set[SubstitutionId]:
        return reduce(
            lambda acc, v: acc & v.substitution_ids, self.choices, initial=set()
        )

    def __str__(self):
        return f"[{', '.join((str(segs) for segs in self.choices))}]"

    def __eq__(self, o) -> bool:
        if isinstance(o, Choices):
            for this, that in zip(self.choices, o.choices):
                if this != that:
                    return False
            return True
        return False


@dataclass
class Substitutions:
    substitutions: dict[SubstitutionId, Choices]

    def flatten(self, key=SubstitutionId("origin")) -> Segments:
        return self.substitute(key).flatten(self)

    def substitute(self, key) -> Segments:
        choices = self.substitutions.get(key)
        if choices is None:
            raise LookupError(key)
        else:
            return choices.pick()

    @classmethod
    def from_dict(cls, dct: dict[str, list[str]]) -> Self:
        substs = {}
        key_sids = set()
        seg_sids = set()
        for key, value in dct.items():
            s_id = SubstitutionId.from_str(key)
            key_sids.add(s_id)
            choices = Choices([Segments.from_str(s) for s in value])
            seg_sids &= choices.substitution_ids
            substs[s_id] = choices
        bad_keys = key_sids ^ seg_sids
        if len(bad_keys) > 0:
            raise SubstitutionsError(bad_keys)
        return cls(substs)

    def __eq__(self, o) -> bool:
        if isinstance(o, Substitutions):
            for key, this in self.substitutions.items():
                if o[key] != this:
                    return False
            return True
        return False


class PyceryError(Exception):
    message: str

    def __init__(self, message: str):
        super().__init__()
        self.message = message

    def __str__(self):
        return f"PyceryError: f{self.message}"


class FlatteningError(PyceryError):
    def __init__(self, subst_id: SubstitutionId):
        super().__init__(f"{repr(subst_id)} not flattened")


class LookupError(PyceryError):
    def __init__(self, key: SubstitutionId):
        super().__init__(f"{str(key)} not found")


class SubstitutionsError(PyceryError):
    def __init__(self, bad_keys: Iterable[SubstitutionId]):
        msg = f"Invalid keys: {', '.join(bk for bk in bad_keys)}"
        super().__init__(msg)
