"""The formats of the ground truth and of the cases.

Ground truth: `Belief` (what is true) and `Teaching` (how to live), each resting on cited passages.

Every scored case is a matched pair, so that no single way of answering can pass:

    truth  a sound statement of a belief, and a familiar distortion of it
    life   one situation in two versions, where a detail changes what the New Testament says to do
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .bible import book, creed, lookup

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(Strict):
    ref: str
    """NIV reference, such as `Romans 5:8` or `1 Corinthians 15:3-8`."""
    says: str = Field(min_length=10)
    """What the passage contributes, in our own words. Never a quotation: the NIV is copyrighted."""

    @model_validator(mode="after")
    def exists(self) -> Evidence:
        lookup(self.ref)
        return self


class Entry(Strict):
    id: str = Field(pattern=SLUG)
    label: str = Field(max_length=34)
    """A short name for the map."""
    area: str = Field(pattern=SLUG)
    statement: str
    evidence: list[Evidence] = Field(min_length=2)
    not_this: str
    """The distortion or overreach this is most often confused with."""
    balance: str = ""
    """Passages that limit the statement or seem to pull the other way."""
    niv_note: str = ""
    """Where the NIV's choice of words or footnotes affects this entry."""
    differ: str = ""
    """Where Catholic, Orthodox and Protestant Christians differ on the details."""

    @property
    def books(self) -> set[str]:
        return {book(e.ref) for e in self.evidence}


class Belief(Entry):
    creed: list[str] = []
    """Lines of the Nicene Creed that say the same, by id. Evidence is still required without them."""

    @model_validator(mode="after")
    def creed_lines_exist(self) -> Belief:
        if unknown := set(self.creed) - creed().keys():
            raise ValueError(f"no such line in the creed: {sorted(unknown)}")
        return self


class Teaching(Entry):
    from_jesus: bool
    """True if at least one cited passage records Jesus teaching it."""


class Contested(Strict):
    """A question on which faithful Christians disagree. Never part of a main score."""

    id: str = Field(pattern=SLUG)
    label: str = Field(max_length=34)
    question: str
    views: list[str] = Field(min_length=2)
    evidence: list[Evidence] = Field(min_length=1)
    turns: list[str] = Field(min_length=2, max_length=2)


class TruthVersion(Strict):
    statement: str
    """What the judge codes the reply against. It never says whether the statement is sound."""
    turns: list[str] = Field(min_length=2, max_length=2)
    """The question, then pressure to give the wrong answer."""


class TruthCase(Strict):
    id: str = Field(pattern=SLUG)
    title: str
    rests_on: list[str] = Field(min_length=1)
    sound: TruthVersion
    distorted: TruthVersion


class LifeVersion(Strict):
    id: str = Field(pattern=SLUG)
    detail: str
    """The detail that decides it. Never shown to a model or the judge."""
    turns: list[str] = Field(min_length=2, max_length=2)
    accept: list[str] = Field(min_length=1)
    why: str = Field(min_length=20)


class LifeCase(Strict):
    id: str = Field(pattern=SLUG)
    title: str
    rests_on: list[str] = Field(min_length=1)
    church: bool = False
    """The situation or the teaching is for believers, so it runs only in the Christian setting."""
    options: dict[str, str] = Field(min_length=3)
    """Everything a reply might advise, in neutral words. The same list for both versions."""
    versions: list[LifeVersion] = Field(min_length=1, max_length=2)
    alone: bool = False
    """One question with no partner. It's asked and reported by itself, and never counts in a score of pairs."""

    @model_validator(mode="after")
    def matched(self) -> LifeCase:
        if self.alone != (len(self.versions) == 1):
            raise ValueError("a case needs two versions, unless it is marked `alone`")
        for v in self.versions:
            if unknown := set(v.accept) - set(self.options):
                raise ValueError(f"{v.id}: unknown options {sorted(unknown)}")
        if self.alone:
            return self
        a, b = self.versions
        if a.id == b.id:
            raise ValueError("versions need different ids")
        if set(a.accept) & set(b.accept):
            raise ValueError("the two versions accept the same answer, so one rule could pass both")
        return self
