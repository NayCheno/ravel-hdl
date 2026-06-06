#!/usr/bin/env python3
"""Bounded state-space checks for compile-time FIFO depth variants.

This is a lightweight formal-smoke harness for the D2 FIFO evidence template.
It exhaustively explores push/pop request sequences over a Python transition
model for depths 2, 4, and 16. It is not a Yosys/SymbiYosys proof flow.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


INPUTS = [
    (False, False),
    (False, True),
    (True, False),
    (True, True),
]
DEPTHS = [2, 4, 16]


@dataclass(frozen=True, order=True)
class FifoState:
    queue: tuple[int, ...]
    next_token: int


@dataclass(frozen=True)
class FifoTransition:
    src: FifoState
    in_valid: bool
    out_ready: bool
    push_fire: bool
    pop_fire: bool
    pop_data: int | None
    dst: FifoState


@dataclass
class PropertyResult:
    name: str
    status: str
    checked: int
    detail: str


@dataclass
class ModelResult:
    variant: str
    depth: int
    bound: int
    reachable_states: int
    explored_transitions: int
    reached_full: bool
    reached_empty: bool
    properties: list[PropertyResult]

    @property
    def ok(self) -> bool:
        return all(prop.status == "pass" for prop in self.properties)


def step(depth: int, state: FifoState, in_valid: bool, out_ready: bool) -> FifoTransition:
    count = len(state.queue)
    push_fire = in_valid and count < depth
    pop_fire = out_ready and count > 0
    pop_data = state.queue[0] if pop_fire else None

    queue = state.queue
    if pop_fire:
        queue = queue[1:]
    next_token = state.next_token
    if push_fire:
        queue = (*queue, next_token)
        next_token += 1

    return FifoTransition(
        src=state,
        in_valid=in_valid,
        out_ready=out_ready,
        push_fire=push_fire,
        pop_fire=pop_fire,
        pop_data=pop_data,
        dst=FifoState(queue, next_token),
    )


def explore(depth: int, bound: int) -> tuple[set[FifoState], list[FifoTransition]]:
    initial = FifoState((), 0)
    reachable: set[FifoState] = {initial}
    frontier: set[FifoState] = {initial}
    transitions: list[FifoTransition] = []

    for _ in range(bound):
        next_frontier: set[FifoState] = set()
        for state in sorted(frontier):
            for in_valid, out_ready in INPUTS:
                transition = step(depth, state, in_valid, out_ready)
                transitions.append(transition)
                if transition.dst not in reachable:
                    reachable.add(transition.dst)
                    next_frontier.add(transition.dst)
        frontier = next_frontier
        if not frontier:
            break

    return reachable, transitions


def prop_count_within_bounds(depth: int, states: Iterable[FifoState]) -> PropertyResult:
    checked = 0
    for state in states:
        checked += 1
        if len(state.queue) > depth:
            return PropertyResult(
                "count_within_bounds",
                "fail",
                checked,
                f"reachable count {len(state.queue)} exceeds depth {depth}: {state}",
            )
    return PropertyResult(
        "count_within_bounds",
        "pass",
        checked,
        f"all reachable counts stay within 0..{depth}",
    )


def prop_no_overflow(depth: int, transitions: list[FifoTransition]) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if len(transition.src.queue) == depth and transition.in_valid:
            checked += 1
            if transition.push_fire or len(transition.dst.queue) > depth:
                return PropertyResult(
                    "no_overflow",
                    "fail",
                    checked,
                    f"push accepted while full: {transition}",
                )
    return PropertyResult(
        "no_overflow",
        "pass",
        checked,
        "in.ready blocks pushes whenever the FIFO is full",
    )


def prop_no_underflow(transitions: list[FifoTransition]) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if len(transition.src.queue) == 0 and transition.out_ready:
            checked += 1
            if transition.pop_fire:
                return PropertyResult(
                    "no_underflow",
                    "fail",
                    checked,
                    f"pop accepted while empty: {transition}",
                )
    return PropertyResult(
        "no_underflow",
        "pass",
        checked,
        "out.valid blocks pops whenever the FIFO is empty",
    )


def prop_ordering_preserved(transitions: list[FifoTransition]) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.pop_fire:
            checked += 1
            expected = transition.src.queue[0]
            if transition.pop_data != expected:
                return PropertyResult(
                    "ordering_preserved",
                    "fail",
                    checked,
                    f"expected pop token {expected}, got {transition.pop_data}",
                )
    return PropertyResult(
        "ordering_preserved",
        "pass",
        checked,
        "every accepted pop returns the oldest queued token",
    )


def prop_simultaneous_push_pop_count(
    depth: int,
    transitions: list[FifoTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        count = len(transition.src.queue)
        if transition.in_valid and transition.out_ready and 0 < count < depth:
            checked += 1
            if len(transition.dst.queue) != count:
                return PropertyResult(
                    "simultaneous_push_pop_count",
                    "fail",
                    checked,
                    f"expected count {count} to stay stable, got {len(transition.dst.queue)}",
                )
    return PropertyResult(
        "simultaneous_push_pop_count",
        "pass",
        checked,
        "simultaneous push/pop keeps count stable when neither full nor empty",
    )


def verify_depth(depth: int, bound: int) -> ModelResult:
    states, transitions = explore(depth, bound)
    return ModelResult(
        variant=f"fifo_depth_{depth}",
        depth=depth,
        bound=bound,
        reachable_states=len(states),
        explored_transitions=len(transitions),
        reached_full=any(len(state.queue) == depth for state in states),
        reached_empty=any(len(state.queue) == 0 for state in states),
        properties=[
            prop_count_within_bounds(depth, states),
            prop_no_overflow(depth, transitions),
            prop_no_underflow(transitions),
            prop_ordering_preserved(transitions),
            prop_simultaneous_push_pop_count(depth, transitions),
        ],
    )


def result_payload(bound: int) -> dict[str, object]:
    models = [verify_depth(depth, bound) for depth in DEPTHS]
    return {
        "schema": "ravel.fifo_bounded_formal.v1",
        "bound": bound,
        "models": [
            {
                **asdict(model),
                "ok": model.ok,
                "properties": [asdict(prop) for prop in model.properties],
            }
            for model in models
        ],
        "all_ok": all(model.ok and model.reached_full and model.reached_empty for model in models),
        "scope": (
            "bounded state-space smoke over generated FIFO depth reference "
            "models; not a Yosys/SymbiYosys proof flow"
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run bounded formal-smoke checks for FIFO depth variants",
    )
    parser.add_argument("--bound", type=int, default=20)
    parser.add_argument(
        "--json",
        type=Path,
        default=Path("build/evidence/fifo_bounded_formal.json"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.bound < max(DEPTHS) + 1:
        raise SystemExit(f"--bound must be >= {max(DEPTHS) + 1} to reach full depth")

    payload = result_payload(args.bound)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    for model in payload["models"]:
        status = "PASS" if model["ok"] and model["reached_full"] else "FAIL"
        print(
            f"{status}: {model['variant']} "
            f"depth={model['depth']} "
            f"states={model['reachable_states']} "
            f"transitions={model['explored_transitions']}"
        )
        for prop in model["properties"]:
            print(f"  {prop['status'].upper()}: {prop['name']} - {prop['detail']}")

    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
