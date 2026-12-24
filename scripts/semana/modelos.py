from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Elemento:
    label: str
    title: str
    detail: str | None = None


@dataclass
class Orden:
    time: str
    title: str
    theme: str | None = None
    sermon_title: str | None = None
    sermon_passage: str | None = None
    preacher: str | None = None
    director: str | None = None
    elements: list[Elemento] = field(default_factory=list)

    @property
    def slug(self) -> str:
        if "escuela" in self.title.casefold():
            return "escuela-dominical"
        if self.time == "18:00" or "vespertino" in self.title.casefold():
            return "culto-vespertino"
        if self.time == "12:00":
            return "culto-12"
        return "culto-" + self.time.replace(":", "")


@dataclass
class Aviso:
    title: str
    when: str
    detail: str | None = None


@dataclass
class Flores:
    family: str
    note: str | None = None
    verse: str | None = None
    reference: str | None = None


@dataclass
class Cumpleanos:
    month: str
    people: list[tuple[int, str]] = field(default_factory=list)
    verse: str | None = None
    reference: str | None = None


@dataclass
class Reflexion:
    title: str
    passage: str | None
    paragraphs: list[str]
    practice: str | None = None
    prayer: str | None = None

    @property
    def description(self) -> str:
        if not self.paragraphs:
            return self.title
        primero = self.paragraphs[0]
        if len(primero) <= 240:
            return primero
        corte = primero.find(". ")
        if 40 <= corte <= 240:
            return primero[: corte + 1]
        return primero[:237].rstrip() + "…"


@dataclass
class Boletin:
    fecha: date
    ordenes: list[Orden]
    avisos: list[Aviso]
    flores: Flores | None = None
    cumpleanos_semana: list[tuple[int, str]] = field(default_factory=list)
    reflexion: Reflexion | None = None
