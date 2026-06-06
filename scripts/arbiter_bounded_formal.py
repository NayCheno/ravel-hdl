#!/usr/bin/env python3
"""Bounded state-space checks for fixed 2-request arbiter seed FSMs.

This is a lightweight formal-smoke harness for the current explicit FSM gates.
It exhaustively explores all input sequences up to a small bound over a Python
transition model that mirrors the checked-in RavelHDL examples. It is not a
Yosys/SymbiYosys proof flow.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable, TypeVar


REQ_INPUTS = [(False, False), (False, True), (True, False), (True, True)]
T = TypeVar("T")


@dataclass(frozen=True, order=True)
class PriorityState:
    state: str
    g0: bool
    g1: bool


@dataclass(frozen=True, order=True)
class RoundRobinState:
    state: str
    last: bool
    g0: bool
    g1: bool


@dataclass
class PropertyResult:
    name: str
    status: str
    checked: int
    detail: str


@dataclass
class ModelResult:
    example: str
    bound: int
    reachable_states: int
    explored_transitions: int
    properties: list[PropertyResult]

    @property
    def ok(self) -> bool:
        return all(prop.status == "pass" for prop in self.properties)


def priority_step(current: PriorityState, req0: bool, req1: bool) -> PriorityState:
    state = current.state
    g0 = current.g0
    g1 = current.g1

    if state == "Idle":
        g0 = req0
        g1 = (not req0) and req1
        if req0:
            state = "Grant0"
        elif req1:
            state = "Grant1"
    elif state == "Grant0":
        g0 = True
        g1 = False
        if not req0:
            state = "Idle"
    elif state == "Grant1":
        g0 = False
        g1 = True
        if not req1:
            state = "Idle"
    else:
        state = "Idle"
        g0 = False
        g1 = False

    return PriorityState(state, g0, g1)


def round_robin_step(
    current: RoundRobinState,
    req0: bool,
    req1: bool,
) -> RoundRobinState:
    state = current.state
    last = current.last
    g0 = current.g0
    g1 = current.g1

    if state == "Idle":
        if req0:
            if req1:
                if not last:
                    state = "Grant1"
                    g0 = False
                    g1 = True
                else:
                    state = "Grant0"
                    g0 = True
                    g1 = False
            else:
                state = "Grant0"
                g0 = True
                g1 = False
        elif req1:
            state = "Grant1"
            g0 = False
            g1 = True
        else:
            state = "Idle"
            g0 = False
            g1 = False
    elif state == "Grant0":
        g0 = True
        g1 = False
        if not req0:
            state = "Idle"
            last = False
    elif state == "Grant1":
        g0 = False
        g1 = True
        if not req1:
            state = "Idle"
            last = True
    else:
        state = "Idle"
        g0 = False
        g1 = False

    return RoundRobinState(state, last, g0, g1)


def explore(
    initial: T,
    step: Callable[[T, bool, bool], T],
    bound: int,
) -> tuple[set[T], list[tuple[T, bool, bool, T]]]:
    reachable: set[T] = {initial}
    frontier: set[T] = {initial}
    transitions: list[tuple[T, bool, bool, T]] = []

    for _ in range(bound):
        next_frontier: set[T] = set()
        for state in sorted(frontier):
            for req0, req1 in REQ_INPUTS:
                nxt = step(state, req0, req1)
                transitions.append((state, req0, req1, nxt))
                if nxt not in reachable:
                    reachable.add(nxt)
                    next_frontier.add(nxt)
        frontier = next_frontier
        if not frontier:
            break

    return reachable, transitions


def prop_mutual_exclusion(states: Iterable[object]) -> PropertyResult:
    checked = 0
    for state in states:
        checked += 1
        if getattr(state, "g0") and getattr(state, "g1"):
            return PropertyResult(
                "mutual_exclusion",
                "fail",
                checked,
                f"both grants high in {state}",
            )
    return PropertyResult(
        "mutual_exclusion",
        "pass",
        checked,
        "no reachable state asserts both grants",
    )


def prop_priority_prefers_req0(
    transitions: list[tuple[PriorityState, bool, bool, PriorityState]],
) -> PropertyResult:
    checked = 0
    for src, req0, req1, dst in transitions:
        if src.state == "Idle" and req0 and req1:
            checked += 1
            if not (dst.state == "Grant0" and dst.g0 and not dst.g1):
                return PropertyResult(
                    "priority_req0_over_req1",
                    "fail",
                    checked,
                    f"expected Grant0 on simultaneous request from {src}, got {dst}",
                )
    return PropertyResult(
        "priority_req0_over_req1",
        "pass",
        checked,
        "all simultaneous requests from Idle grant req0",
    )


def prop_priority_handoff_after_req0_release() -> PropertyResult:
    start = PriorityState("Grant0", True, False)
    release = priority_step(start, False, True)
    handoff = priority_step(release, False, True)
    ok = (
        release == PriorityState("Idle", True, False)
        and handoff == PriorityState("Grant1", False, True)
    )
    return PropertyResult(
        "bounded_req1_handoff_after_req0_release",
        "pass" if ok else "fail",
        2,
        "req1 receives grant within two cycles when it remains high after req0 drops"
        if ok
        else f"unexpected release/handoff path: {release} -> {handoff}",
    )


def prop_round_robin_rotation(
    transitions: list[tuple[RoundRobinState, bool, bool, RoundRobinState]],
) -> PropertyResult:
    checked = 0
    for src, req0, req1, dst in transitions:
        if src.state == "Idle" and req0 and req1:
            checked += 1
            expected = (
                RoundRobinState("Grant0", True, True, False)
                if src.last
                else RoundRobinState("Grant1", False, False, True)
            )
            if dst != expected:
                return PropertyResult(
                    "round_robin_two_contest_rotation",
                    "fail",
                    checked,
                    f"expected {expected} from {src}, got {dst}",
                )
    return PropertyResult(
        "round_robin_two_contest_rotation",
        "pass",
        checked,
        "Idle contested grants rotate according to the last-grant bit",
    )


def prop_round_robin_last_updates_on_release() -> PropertyResult:
    grant1_release = round_robin_step(
        RoundRobinState("Grant1", False, False, True),
        False,
        False,
    )
    grant0_release = round_robin_step(
        RoundRobinState("Grant0", True, True, False),
        False,
        False,
    )
    ok = (
        grant1_release == RoundRobinState("Idle", True, False, True)
        and grant0_release == RoundRobinState("Idle", False, True, False)
    )
    return PropertyResult(
        "round_robin_last_updates_on_release",
        "pass" if ok else "fail",
        2,
        "release cycles record the last granted side before returning to Idle"
        if ok
        else f"unexpected release states: {grant1_release}, {grant0_release}",
    )


def verify_priority(bound: int) -> ModelResult:
    initial = PriorityState("Idle", False, False)
    states, transitions = explore(initial, priority_step, bound)
    return ModelResult(
        example="examples/fsm_arbiter.rvl",
        bound=bound,
        reachable_states=len(states),
        explored_transitions=len(transitions),
        properties=[
            prop_mutual_exclusion(states),
            prop_priority_prefers_req0(transitions),
            prop_priority_handoff_after_req0_release(),
        ],
    )


def verify_round_robin(bound: int) -> ModelResult:
    initial = RoundRobinState("Idle", False, False, False)
    states, transitions = explore(initial, round_robin_step, bound)
    return ModelResult(
        example="examples/fsm_round_robin_arbiter_2.rvl",
        bound=bound,
        reachable_states=len(states),
        explored_transitions=len(transitions),
        properties=[
            prop_mutual_exclusion(states),
            prop_round_robin_rotation(transitions),
            prop_round_robin_last_updates_on_release(),
        ],
    )


def result_payload(bound: int) -> dict[str, object]:
    models = [verify_priority(bound), verify_round_robin(bound)]
    return {
        "schema": "ravel.arbiter_bounded_formal.v1",
        "bound": bound,
        "models": [
            {
                **asdict(model),
                "ok": model.ok,
                "properties": [asdict(prop) for prop in model.properties],
            }
            for model in models
        ],
        "all_ok": all(model.ok for model in models),
        "scope": (
            "bounded state-space smoke over fixed 2-request Python transition "
            "models; not a Yosys/SymbiYosys proof flow"
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run bounded formal-smoke checks for fixed arbiter seed FSMs",
    )
    parser.add_argument("--bound", type=int, default=8)
    parser.add_argument(
        "--json",
        type=Path,
        default=Path("build/evidence/arbiter_bounded_formal.json"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.bound < 1:
        raise SystemExit("--bound must be >= 1")

    payload = result_payload(args.bound)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    for model in payload["models"]:
        status = "PASS" if model["ok"] else "FAIL"
        print(
            f"{status}: {model['example']} "
            f"states={model['reachable_states']} "
            f"transitions={model['explored_transitions']}"
        )
        for prop in model["properties"]:
            print(f"  {prop['status'].upper()}: {prop['name']} - {prop['detail']}")

    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
