"""What a tool of the assistant is, for the engine and for whoever supplies one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Outcome:
    ok: bool
    text: str  # what the model reads
    offer: int | None = None  # a product to draw a button for
    personal: bool = False  # it holds the person's own facts, so the answer is not kept


@dataclass(frozen=True)
class Call:
    """One thing the model wants done, as the person sees it."""

    title: str
    asks_first: bool = False  # it waits for the person's press
    details: list[list[str]] = field(default_factory=list)  # [[label, value]] for the card
    writes: bool = False


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict
    run: Callable[[dict], Outcome]
    look: Callable[[dict], Call]  # what this call is, before it runs

    def for_model(self) -> dict:
        return {
            "name": self.name, "description": self.description, "input_schema": self.schema,
        }


def shape(**properties: dict) -> dict:
    """A JSON schema of an object; a property with "optional" may be left out."""
    needed = [name for name, rule in properties.items() if not rule.get("optional")]
    clean = {
        name: {key: value for key, value in rule.items() if key != "optional"}
        for name, rule in properties.items()
    }
    return {
        "type": "object", "properties": clean, "required": needed, "additionalProperties": False,
    }


def titled(title: str, **more: object) -> Callable[[dict], Call]:
    return lambda _: Call(title, **more)
