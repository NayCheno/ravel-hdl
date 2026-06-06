#!/usr/bin/env python3
"""Bounded state-space checks for ready/valid hold and simple FSM reachability.

This is a lightweight formal-smoke harness for two current limited gates:
`ready_valid_register_slice.rvl` and `fsm_3state.rvl`. It exhaustively explores
small Python transition models that mirror the checked-in examples. It is not a
Yosys/SymbiYosys proof flow.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


RV_INPUTS = [
    (False, False),
    (False, True),
    (True, False),
    (True, True),
]
FSM_INPUTS = [False, True]
FSM_STATES = {"Idle", "Busy", "Done"}


@dataclass(frozen=True, order=True)
class RegisterSliceState:
    full: bool
    data_q: int
    next_token: int


@dataclass(frozen=True)
class RegisterSliceTransition:
    src: RegisterSliceState
    in_valid: bool
    out_ready: bool
    in_ready: bool
    out_valid: bool
    push_fire: bool
    pop_fire: bool
    input_token: int | None
    output_token: int | None
    dst: RegisterSliceState


@dataclass(frozen=True)
class FsmTransition:
    src: str
    pulse: bool
    dst: str


@dataclass
class PropertyResult:
    name: str
    status: str
    checked: int
    detail: str


@dataclass
class ModelResult:
    name: str
    example: str
    kind: str
    bound: int
    reachable_states: int
    explored_transitions: int
    properties: list[PropertyResult]
    coverage: dict[str, object]

    @property
    def ok(self) -> bool:
        return all(prop.status == "pass" for prop in self.properties)


def register_slice_step(
    state: RegisterSliceState,
    in_valid: bool,
    out_ready: bool,
) -> RegisterSliceTransition:
    in_ready = out_ready if state.full else True
    out_valid = state.full
    push_fire = in_valid and in_ready
    pop_fire = out_valid and out_ready
    input_token = state.next_token if in_valid else None
    output_token = state.data_q if pop_fire else None

    full = True if push_fire else (False if pop_fire else state.full)
    data_q = input_token if push_fire else state.data_q
    next_token = state.next_token + (1 if push_fire else 0)

    return RegisterSliceTransition(
        src=state,
        in_valid=in_valid,
        out_ready=out_ready,
        in_ready=in_ready,
        out_valid=out_valid,
        push_fire=push_fire,
        pop_fire=pop_fire,
        input_token=input_token,
        output_token=output_token,
        dst=RegisterSliceState(full=full, data_q=data_q, next_token=next_token),
    )


def explore_register_slice(
    bound: int,
) -> tuple[set[RegisterSliceState], list[RegisterSliceTransition]]:
    initial = RegisterSliceState(full=False, data_q=0, next_token=0)
    reachable: set[RegisterSliceState] = {initial}
    frontier: set[RegisterSliceState] = {initial}
    transitions: list[RegisterSliceTransition] = []

    for _ in range(bound):
        next_frontier: set[RegisterSliceState] = set()
        for state in sorted(frontier):
            for in_valid, out_ready in RV_INPUTS:
                transition = register_slice_step(state, in_valid, out_ready)
                transitions.append(transition)
                if transition.dst not in reachable:
                    reachable.add(transition.dst)
                    next_frontier.add(transition.dst)
        frontier = next_frontier
        if not frontier:
            break

    return reachable, transitions


def fsm_step(state: str, pulse: bool) -> str:
    if state == "Idle":
        return "Busy" if pulse else "Idle"
    if state == "Busy":
        return "Done"
    if state == "Done":
        return "Idle"
    return "Idle"


def explore_fsm(bound: int) -> tuple[set[str], list[FsmTransition]]:
    reachable: set[str] = {"Idle"}
    frontier: set[str] = {"Idle"}
    transitions: list[FsmTransition] = []

    for _ in range(bound):
        next_frontier: set[str] = set()
        for state in sorted(frontier):
            for pulse in FSM_INPUTS:
                dst = fsm_step(state, pulse)
                transitions.append(FsmTransition(src=state, pulse=pulse, dst=dst))
                if dst not in reachable:
                    reachable.add(dst)
                    next_frontier.add(dst)
        frontier = next_frontier
        if not frontier:
            break

    return reachable, transitions


def prop_valid_holds_under_backpressure(
    transitions: list[RegisterSliceTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.src.full and not transition.out_ready:
            checked += 1
            if not transition.dst.full:
                return PropertyResult(
                    "ready_valid_holds_valid_under_backpressure",
                    "fail",
                    checked,
                    f"valid dropped while stalled: {transition}",
                )
    return PropertyResult(
        "ready_valid_holds_valid_under_backpressure",
        "pass",
        checked,
        "out.valid remains asserted whenever full && !out.ready",
    )


def prop_data_holds_under_backpressure(
    transitions: list[RegisterSliceTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.src.full and not transition.out_ready:
            checked += 1
            if transition.dst.data_q != transition.src.data_q:
                return PropertyResult(
                    "ready_valid_holds_data_under_backpressure",
                    "fail",
                    checked,
                    f"data changed while stalled: {transition}",
                )
    return PropertyResult(
        "ready_valid_holds_data_under_backpressure",
        "pass",
        checked,
        "data_q remains stable whenever full && !out.ready",
    )


def prop_ready_blocks_full_stall(
    transitions: list[RegisterSliceTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.src.full and not transition.out_ready:
            checked += 1
            if transition.in_ready or transition.push_fire:
                return PropertyResult(
                    "ready_blocks_push_when_full_and_stalled",
                    "fail",
                    checked,
                    f"in.ready allowed a push while full and stalled: {transition}",
                )
    return PropertyResult(
        "ready_blocks_push_when_full_and_stalled",
        "pass",
        checked,
        "full stalled state deasserts in.ready and rejects pushes",
    )


def prop_no_pop_when_empty(transitions: list[RegisterSliceTransition]) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if not transition.src.full and transition.out_ready:
            checked += 1
            if transition.pop_fire:
                return PropertyResult(
                    "no_spurious_consume_when_empty",
                    "fail",
                    checked,
                    f"pop fired from empty state: {transition}",
                )
    return PropertyResult(
        "no_spurious_consume_when_empty",
        "pass",
        checked,
        "empty register slice never consumes output",
    )


def prop_pop_matches_stored_data(
    transitions: list[RegisterSliceTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.pop_fire:
            checked += 1
            if transition.output_token != transition.src.data_q:
                return PropertyResult(
                    "accepted_output_matches_stored_data",
                    "fail",
                    checked,
                    f"expected output token {transition.src.data_q}, got {transition.output_token}",
                )
    return PropertyResult(
        "accepted_output_matches_stored_data",
        "pass",
        checked,
        "every accepted output handshake returns the stored token",
    )


def prop_simultaneous_push_pop_keeps_valid(
    transitions: list[RegisterSliceTransition],
) -> PropertyResult:
    checked = 0
    for transition in transitions:
        if transition.src.full and transition.in_valid and transition.out_ready:
            checked += 1
            if not transition.dst.full:
                return PropertyResult(
                    "simultaneous_push_pop_keeps_valid",
                    "fail",
                    checked,
                    f"full dropped during replacement push/pop: {transition}",
                )
    return PropertyResult(
        "simultaneous_push_pop_keeps_valid",
        "pass",
        checked,
        "simultaneous push/pop keeps the register slice occupied",
    )


def prop_all_fsm_states_reachable(states: Iterable[str]) -> PropertyResult:
    reached = set(states)
    missing = sorted(FSM_STATES - reached)
    return PropertyResult(
        "all_fsm_states_reachable",
        "fail" if missing else "pass",
        len(reached),
        f"missing reachable states: {missing}" if missing else "Idle, Busy, and Done are reachable",
    )


def prop_no_invalid_fsm_state(states: Iterable[str]) -> PropertyResult:
    checked = 0
    for state in states:
        checked += 1
        if state not in FSM_STATES:
            return PropertyResult(
                "no_invalid_fsm_state",
                "fail",
                checked,
                f"invalid state reached: {state}",
            )
    return PropertyResult(
        "no_invalid_fsm_state",
        "pass",
        checked,
        "all reachable states are declared enum variants",
    )


def prop_fsm_transition(
    transitions: list[FsmTransition],
    name: str,
    predicate: tuple[str, bool, str],
    detail: str,
) -> PropertyResult:
    src, pulse, expected_dst = predicate
    checked = 0
    for transition in transitions:
        if transition.src == src and transition.pulse == pulse:
            checked += 1
            if transition.dst != expected_dst:
                return PropertyResult(
                    name,
                    "fail",
                    checked,
                    f"expected {src} pulse={pulse} -> {expected_dst}, got {transition.dst}",
                )
    return PropertyResult(name, "pass", checked, detail)


def verify_register_slice(bound: int) -> ModelResult:
    states, transitions = explore_register_slice(bound)
    return ModelResult(
        name="ready_valid_register_slice_hold",
        example="examples/ready_valid_register_slice.rvl",
        kind="ready_valid_hold",
        bound=bound,
        reachable_states=len(states),
        explored_transitions=len(transitions),
        properties=[
            prop_valid_holds_under_backpressure(transitions),
            prop_data_holds_under_backpressure(transitions),
            prop_ready_blocks_full_stall(transitions),
            prop_no_pop_when_empty(transitions),
            prop_pop_matches_stored_data(transitions),
            prop_simultaneous_push_pop_keeps_valid(transitions),
        ],
        coverage={
            "reached_empty": any(not state.full for state in states),
            "reached_full": any(state.full for state in states),
            "max_token": max(state.next_token for state in states),
        },
    )


def verify_fsm(bound: int) -> ModelResult:
    states, transitions = explore_fsm(bound)
    return ModelResult(
        name="fsm_3state_reachability",
        example="examples/fsm_3state.rvl",
        kind="simple_fsm_reachability",
        bound=bound,
        reachable_states=len(states),
        explored_transitions=len(transitions),
        properties=[
            prop_all_fsm_states_reachable(states),
            prop_no_invalid_fsm_state(states),
            prop_fsm_transition(
                transitions,
                "idle_pulse_reaches_busy",
                ("Idle", True, "Busy"),
                "pulse from Idle reaches Busy",
            ),
            prop_fsm_transition(
                transitions,
                "idle_without_pulse_stays_idle",
                ("Idle", False, "Idle"),
                "Idle self-loops when pulse is low",
            ),
            prop_fsm_transition(
                transitions,
                "busy_reaches_done",
                ("Busy", False, "Done"),
                "Busy reaches Done in one cycle",
            ),
            prop_fsm_transition(
                transitions,
                "done_returns_idle",
                ("Done", False, "Idle"),
                "Done returns to Idle in one cycle",
            ),
        ],
        coverage={
            "reached_states": sorted(states),
            "declared_states": sorted(FSM_STATES),
        },
    )


def result_payload(bound: int) -> dict[str, object]:
    models = [verify_register_slice(bound), verify_fsm(bound)]
    return {
        "schema": "ravel.protocol_fsm_bounded_formal.v1",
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
            "bounded state-space smoke over ready/valid register-slice and "
            "simple FSM Python transition models; not a Yosys/SymbiYosys proof flow"
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run bounded formal-smoke checks for ready/valid hold and FSM reachability",
    )
    parser.add_argument("--bound", type=int, default=6)
    parser.add_argument(
        "--json",
        type=Path,
        default=Path("build/evidence/protocol_fsm_bounded_formal.json"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.bound < 3:
        raise SystemExit("--bound must be >= 3 to reach all simple FSM states")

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
