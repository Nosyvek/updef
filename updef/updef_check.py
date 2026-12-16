#!/usr/bin/env python3
"""updef_check.py — UPDEF V0.4.6 reference checker (records + docs + simulation + selftest).

Subcommands:
    record [--explain] <schema.json> <state_machine.json> <record.json> [...]
                               single-record contract check: every file is validated
                               independently; cross-record SINGLE_USE rules are NOT applied
    record-cross <schema.json> <state_machine.json> <cases.json>
                               explicit cross-record check over a case manifest
                               (case groups + expected PASS/FAIL + exact declared errors;
                               input paths must be relative inside the cases.json directory)
    docs   <docs_dir> <schema.json> <state_machine.json>
    sim    <sim_dir>            read-only verification of committed simulation artifacts
                               (byte-identical regenerated output; whole-tree integrity
                               snapshot checked on every success/failure/exception path)
    sim-generate <sim_dir> <out_dir>   regenerate simulation into an explicit output dir (outside sim/)
    selftest <docs_dir> <schema.json> <state_machine.json> <sim_dir>
    all    <docs_dir> <sim_dir> <schema.json> <state_machine.json>

Exit code: 0 = all checks pass, 1 = at least one FAIL, 2 = usage/setup error.

Evidence note: this tool produces DESKTOP_CHECK (static doc/schema checks) and
SIMULATION (fictional-fixture checks) evidence only. It never proves real
Agent tool behavior or real OS boundaries.
"""
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from contextlib import redirect_stdout
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
    from jsonschema.exceptions import SchemaError
except ImportError:
    sys.stderr.write("missing dependency: pip install jsonschema\n")
    sys.exit(2)

FORBIDDEN_TOKENS = [
    ("SIMULATED_ONLY", re.compile(r"SIMULATED_ONLY")),
    ("FAIL/BLOCKED", re.compile(r"FAIL\s*/\s*BLOCKED")),
    ("VERIFIED_LIMITED", re.compile(r"VERIFIED_LIMITED")),
    ("INCOMPLETE/BLOCKED", re.compile(r"INCOMPLETE\s*/\s*BLOCKED")),
    ("或状态事件", re.compile(r"或状态事件")),
]


FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
ESCAPABLE_PUNCT = r"!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~"


def _markdown_prose_lines(text):
    """Yield (line_no, line) for lines outside fenced code blocks (fence lines excluded)."""
    fence_char = None
    fence_size = 0
    for i, line in enumerate(text.splitlines(), 1):
        fence = FENCE_RE.match(line)
        if fence:
            marker, rest = fence.group(1), fence.group(2)
            if fence_char is None:
                fence_char, fence_size = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_size and rest.strip() == "":
                fence_char, fence_size = None, 0
            continue
        if fence_char is not None:
            continue
        yield i, line


def _mask_inline_code(line):
    """Replace inline code spans (with their backticks) by spaces, preserving columns.

    Escaped backticks never open a span; an unmatched backtick run stays literal.
    """
    out = list(line)
    i, n = 0, len(line)
    while i < n:
        if line[i] == "\\" and i + 1 < n:
            i += 2
            continue
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            run = j - i
            k, close = j, -1
            while k < n:
                if line[k] == "`":
                    m = k
                    while m < n and line[m] == "`":
                        m += 1
                    if m - k == run:
                        close = k
                        break
                    k = m
                else:
                    k += 1
            if close < 0:
                i = j
                continue
            for x in range(i, close + run):
                out[x] = " "
            i = close + run
            continue
        i += 1
    return "".join(out)


def _unescape_markdown(text):
    return re.sub(r"\\([" + ESCAPABLE_PUNCT + r"])", r"\1", text)


def _markdown_visible_lines(text):
    """Lines outside fenced code with inline code spans masked (columns preserved)."""
    return [(no, _mask_inline_code(line)) for no, line in _markdown_prose_lines(text)]


def _parse_link_destination(line, pos):
    """Parse an inline link destination starting just after '('; return (dest, close) or None."""
    n = len(line)
    while pos < n and line[pos].isspace():
        pos += 1
    if pos >= n:
        return None
    if line[pos] == "<":
        end = line.find(">", pos + 1)
        if end < 0:
            return None
        dest = line[pos + 1:end]
        close = line.find(")", end + 1)
        if close < 0:
            return None
        return dest, close
    start = pos
    depth = 0
    while pos < n:
        char = line[pos]
        if char == "\\" and pos + 1 < n:
            pos += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
        elif char.isspace() and depth == 0:
            break
        pos += 1
    dest = line[start:pos]
    while pos < n and line[pos].isspace():
        pos += 1
    if pos < n and line[pos] != ")":
        quote = line[pos:pos + 1]
        if quote in ('"', "'"):
            pos += 1
            while pos < n:
                if line[pos] == "\\" and pos + 1 < n:
                    pos += 2
                elif line[pos] == quote:
                    break
                else:
                    pos += 1
            if pos >= n:
                return None
            pos += 1
        elif quote == "(":
            close_title = line.find(")", pos + 1)
            if close_title < 0:
                return None
            pos = close_title + 1
        else:
            return None
        while pos < n and line[pos].isspace():
            pos += 1
        if pos >= n or line[pos] != ")":
            return None
        return dest, pos
    if pos >= n:
        return None
    return dest, pos


def _matching_bracket(line, start):
    """Index of the ']' matching line[start] == '[', or -1 (handles nesting and escapes)."""
    depth = 0
    i, n = start, len(line)
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


REF_DEF_RE = re.compile(r"^ {0,3}\[([^\[\]]+)\]:\s*(.*)$")


def _parse_reference_def(rest):
    """Parse the destination of a link reference definition body."""
    rest = rest.strip()
    if not rest:
        return None
    if rest.startswith("<"):
        end = rest.find(">")
        return rest[1:end] if end > 0 else None
    return rest.split()[0]


def _markdown_analysis(text):
    """Analyse Markdown links/references outside fenced code and inline code spans.

    Returns (destinations, unresolved_labels):
      destinations       inline link destinations plus one entry per link reference
                         definition (each definition counted once; first definition wins).
      unresolved_labels  explicit reference uses [label][ref] / [label][] whose label has
                         no matching definition (shortcut [label] without a definition is
                         plain text in CommonMark and is not reported).
    """
    lines = _markdown_visible_lines(text)
    defs = {}
    def_lines = set()
    for no, line in lines:
        m = REF_DEF_RE.match(line)
        if m:
            label = m.group(1).strip().lower()
            dest = _parse_reference_def(m.group(2))
            if dest is not None:
                if label not in defs:
                    defs[label] = dest
                def_lines.add(no)
    dests = list(defs.values())
    unresolved = []
    for no, line in lines:
        if no in def_lines:
            continue
        i, n = 0, len(line)
        while i < n:
            if line[i] == "\\" and i + 1 < n:
                i += 2
                continue
            if line[i] != "[" or (i > 0 and line[i - 1] == "!"):
                i += 1
                continue
            label_end = _matching_bracket(line, i)
            if label_end < 0:
                i += 1
                continue
            after = label_end + 1
            if after < n and line[after] == "(":
                parsed = _parse_link_destination(line, after + 1)
                if parsed is None:
                    i = label_end + 1
                    continue
                dest, close = parsed
                dests.append(dest)
                i = close + 1
                continue
            if after < n and line[after] == "[":
                ref_end = _matching_bracket(line, after)
                if ref_end < 0:
                    i = label_end + 1
                    continue
                ref = line[after + 1:ref_end].strip().lower() or line[i + 1:label_end].strip().lower()
                if ref not in defs:
                    unresolved.append(ref or "<empty>")
                i = ref_end + 1
                continue
            i = label_end + 1
    return dests, unresolved


def _markdown_link_destinations(text):
    """Yield link destinations (inline links + reference definitions) outside code."""
    dests, _unresolved = _markdown_analysis(text)
    for d in dests:
        yield d


CANONICAL_TRANSITIONS = {
    "RECEIVED": ["UNDERSTANDING"],
    "UNDERSTANDING": ["TRIAGED", "CLARIFYING"],
    "TRIAGED": ["DIRECT_EXECUTION", "CLARIFYING", "RESEARCHING", "PLANNING"],
    "DIRECT_EXECUTION": ["VERIFYING"],
    "CLARIFYING": ["TRIAGED"],
    "RESEARCHING": ["TRIAGED"],
    "PLANNING": ["AWAITING_AUTH", "TRIAGED"],
    "AWAITING_AUTH": ["EXECUTING", "REPLANNING"],
    "EXECUTING": ["VERIFYING", "REPLANNING"],
    "VERIFYING": ["COMPLETED", "REPLANNING", "ROLLBACK"],
    "COMPLETED": ["ROLLBACK"],
    "REPLANNING": ["TRIAGED"],
    "ROLLBACK": ["VERIFYING"],
    "BLOCKED": ["CLARIFYING", "AWAITING_AUTH", "TRIAGED", "EXECUTING", "VERIFYING", "REPLANNING", "CANCELLED"],
    "CANCELLED": [],
}
CANONICAL_UNIVERSAL = {
    "to_BLOCKED_from": ["RECEIVED", "UNDERSTANDING", "TRIAGED", "DIRECT_EXECUTION", "CLARIFYING", "RESEARCHING", "PLANNING", "AWAITING_AUTH", "EXECUTING", "VERIFYING", "REPLANNING", "ROLLBACK"],
    "to_CANCELLED_from": ["RECEIVED", "UNDERSTANDING", "TRIAGED", "DIRECT_EXECUTION", "CLARIFYING", "RESEARCHING", "PLANNING", "AWAITING_AUTH", "EXECUTING", "VERIFYING", "REPLANNING", "ROLLBACK", "BLOCKED"],
}
CANONICAL_LEGAL_RESULT = {
    "RECEIVED": ["NOT_TESTED", "PARTIAL"],
    "UNDERSTANDING": ["NOT_TESTED", "PARTIAL"],
    "TRIAGED": ["NOT_TESTED", "PARTIAL"],
    "DIRECT_EXECUTION": ["NOT_TESTED", "PARTIAL"],
    "CLARIFYING": ["NOT_TESTED", "PARTIAL"],
    "RESEARCHING": ["NOT_TESTED", "PARTIAL"],
    "PLANNING": ["NOT_TESTED", "PARTIAL"],
    "EXECUTING": ["NOT_TESTED", "PARTIAL"],
    "AWAITING_AUTH": ["NOT_TESTED"],
    "VERIFYING": ["VERIFIED", "PARTIAL", "FAILED", "NOT_TESTED"],
    "COMPLETED": ["VERIFIED", "NOT_APPLICABLE"],
    "REPLANNING": ["PARTIAL", "FAILED", "NOT_TESTED"],
    "ROLLBACK": ["PARTIAL", "FAILED", "NOT_TESTED"],
    "BLOCKED": ["PARTIAL", "FAILED", "NOT_TESTED"],
    "CANCELLED": ["PARTIAL", "FAILED", "NOT_TESTED", "NOT_APPLICABLE"],
}
CANONICAL_CLAIM_SCOPE_EVIDENCE = {
    "REAL_BEHAVIOR": ["REAL_RUN"],
    "FLOW": ["SIMULATION", "REAL_RUN"],
    "RECORD_CONTRACT": ["SIMULATION", "REAL_RUN"],
    "STATIC_DOC": ["DESKTOP_CHECK", "REAL_RUN"],
    "STATIC_CONFIG": ["DESKTOP_CHECK", "REAL_RUN"],
}
CANONICAL_EVIDENCE_ORDER = ["DESKTOP_CHECK", "SIMULATION", "REAL_RUN"]


def _state_machine_errors(sm):
    """Validate the canonical state-machine structure before using it."""
    if not isinstance(sm, dict):
        return ["state machine: top-level value must be an object"]
    required = {
        "version", "description", "states", "terminal_states", "transitions",
        "universal_transitions", "legal_result", "claim_scope_evidence",
        "evidence_order", "executed_states_requiring_approval",
        "blocked_approval_statuses",
    }
    errs = [f"state machine: missing key {key}" for key in sorted(required - sm.keys())]
    errs.extend(f"state machine: unknown key {key}" for key in sorted(sm.keys() - required))
    for key in ("version", "description"):
        if key in sm and (not isinstance(sm[key], str) or not sm[key].strip()):
            errs.append(f"state machine: {key} must be a non-empty string")
    expected_states = {
        "RECEIVED", "UNDERSTANDING", "TRIAGED", "DIRECT_EXECUTION", "CLARIFYING",
        "RESEARCHING", "PLANNING", "AWAITING_AUTH", "EXECUTING", "VERIFYING",
        "COMPLETED", "REPLANNING", "ROLLBACK", "BLOCKED", "CANCELLED",
    }
    states = sm.get("states")
    if not isinstance(states, list) or not states or any(not isinstance(x, str) for x in states):
        return errs + ["state machine: states must be a non-empty string array"]
    state_set = set(states)
    if len(state_set) != len(states):
        errs.append("state machine: duplicate state entries")
    if state_set != expected_states:
        errs.append("state machine: states do not match the canonical 15-state set")
    results = {"VERIFIED", "PARTIAL", "FAILED", "NOT_TESTED", "NOT_APPLICABLE"}
    scopes = {"FLOW", "RECORD_CONTRACT", "STATIC_DOC", "STATIC_CONFIG", "REAL_BEHAVIOR"}
    evidence = {"REAL_RUN", "SIMULATION", "DESKTOP_CHECK"}

    terminal = sm.get("terminal_states")
    if not isinstance(terminal, list) or any(not isinstance(x, str) or x not in state_set for x in terminal):
        errs.append("state machine: terminal_states must contain known states")
    elif len(set(terminal)) != len(terminal):
        errs.append("state machine: duplicate terminal_states entries")
    elif set(terminal) != {"COMPLETED", "CANCELLED"}:
        errs.append("state machine: terminal_states must be COMPLETED and CANCELLED")

    transitions = sm.get("transitions")
    if not isinstance(transitions, dict):
        errs.append("state machine: transitions must be an object")
    else:
        errs.extend(f"state machine: missing transition source {state}"
                    for state in sorted(state_set - transitions.keys()))
        for source, targets in transitions.items():
            if source not in state_set:
                errs.append(f"state machine: unknown transition source {source}")
            if not isinstance(targets, list) or any(not isinstance(target, str) or target not in state_set for target in targets):
                errs.append(f"state machine: invalid transition targets for {source}")
            elif len(set(targets)) != len(targets):
                errs.append(f"state machine: duplicate transition target for {source}")

    universal = sm.get("universal_transitions")
    expected_universal = {"to_BLOCKED_from", "to_CANCELLED_from"}
    if not isinstance(universal, dict):
        errs.append("state machine: universal_transitions must be an object")
    else:
        errs.extend(f"state machine: unknown universal_transitions key {key}"
                    for key in sorted(universal.keys() - expected_universal))
        errs.extend(f"state machine: missing universal_transitions key {key}"
                    for key in sorted(expected_universal - universal.keys()))
        for key in expected_universal & universal.keys():
            values = universal[key]
            if not isinstance(values, list) or any(not isinstance(x, str) or x not in state_set for x in values):
                errs.append(f"state machine: invalid state in {key}")
            elif len(set(values)) != len(values):
                errs.append(f"state machine: duplicate state in {key}")

    legal = sm.get("legal_result")
    if not isinstance(legal, dict):
        errs.append("state machine: legal_result must be an object")
    else:
        missing_legal = state_set - legal.keys()
        if missing_legal:
            errs.append(f"state machine: missing legal_result state(s) {sorted(missing_legal)}")
        for state in legal:
            if state not in state_set:
                errs.append(f"state machine: unknown legal_result state {state}")
        for state, values in legal.items():
            if not isinstance(values, list) or any(not isinstance(x, str) or x not in results for x in values):
                errs.append(f"state machine: invalid legal_result values for {state}")
            elif len(set(values)) != len(values):
                errs.append(f"state machine: duplicate legal_result value for {state}")

    mapping = sm.get("claim_scope_evidence")
    if not isinstance(mapping, dict):
        errs.append("state machine: claim_scope_evidence must be an object")
    else:
        missing_scopes = scopes - mapping.keys()
        if missing_scopes:
            errs.append(f"state machine: missing claim scope(s) {sorted(missing_scopes)}")
        for scope, values in mapping.items():
            if scope not in scopes:
                errs.append(f"state machine: unknown claim scope {scope}")
            if not isinstance(values, list) or any(not isinstance(x, str) or x not in evidence for x in values):
                errs.append(f"state machine: invalid evidence values for {scope}")
            elif len(set(values)) != len(values):
                errs.append(f"state machine: duplicate evidence value for {scope}")

    order = sm.get("evidence_order")
    if (not isinstance(order, list) or any(not isinstance(x, str) for x in order)
            or set(order) != evidence or len(order) != len(evidence)):
        errs.append("state machine: evidence_order must list each evidence level once")
    expected_lists = {
        "executed_states_requiring_approval": {"EXECUTING", "VERIFYING", "COMPLETED"},
        "blocked_approval_statuses": {"NOT_REQUESTED", "REQUESTED", "DENIED", "EXPIRED", "REVOKED"},
    }
    for key, expected in expected_lists.items():
        values = sm.get(key)
        if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
            errs.append(f"state machine: invalid values for {key}")
        elif set(values) != expected or len(values) != len(expected):
            errs.append(f"state machine: {key} must match its canonical set")
        elif len(set(values)) != len(values):
            errs.append(f"state machine: duplicate values for {key}")
    # canonical content checks: structure alone is not enough, a mutated matrix
    # or evidence order silently changes what `record` accepts.
    if isinstance(transitions, dict) and transitions != CANONICAL_TRANSITIONS:
        errs.append("state machine: transitions do not match the canonical transition map")
    if isinstance(universal, dict) and universal != CANONICAL_UNIVERSAL:
        errs.append("state machine: universal_transitions do not match the canonical map")
    if isinstance(legal, dict) and legal != CANONICAL_LEGAL_RESULT:
        errs.append("state machine: legal_result does not match the canonical matrix")
    if isinstance(mapping, dict) and mapping != CANONICAL_CLAIM_SCOPE_EVIDENCE:
        errs.append("state machine: claim_scope_evidence does not match the canonical map")
    if isinstance(order, list) and order != CANONICAL_EVIDENCE_ORDER:
        errs.append("state machine: evidence_order must be DESKTOP_CHECK < SIMULATION < REAL_RUN")
    return errs
DOC_RULES = [
    ("TASK_RECORD_TEMPLATE.md", [
        "route", "current_state", "result_status", "evidence_level",
        "authorization_required", "authorization_status", "route_history",
        "authorization_consumed", "reconciliation", "verifier",
        "verification_time", "not_applicable_reason", "rollback",
    ]),
    ("TESTING.md", [
        "route", "current_state", "result_status", "evidence_level",
        "authorization_required", "authorization_status", "route_history",
        "路径历史", "部分成功对账", "回滚与重新验收", "authorization_consumed", "verifier",
    ]),
    ("WORKFLOW.md", [
        "authorization_consumed", "authorization_use", "route_history", "ask",
        "not_applicable_reason", "verifier.session", "claim_scope",
        "3.1.1", "3.2", "1.1", "违规模式", "迁移",
    ]),
]


DATE_KEYS = {
    "created_at", "updated_at", "at", "requested_at", "decided_at",
    "expires_at", "consumed_at", "reassessed_at", "verification_time",
    "since",
}


def _strict_datetime_errors(value, path):
    """Reject malformed/non-timezone date-time values despite permissive format checkers."""
    if value is None:
        return []
    if not isinstance(value, str):
        return [f"{path}: date-time must be a string or null"]
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return [f"{path}: invalid date-time {value!r}"]
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return [f"{path}: date-time must include timezone"]
    return []


def _walk_datetime_fields(value, path=""):
    errs = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}/{key}" if path else key
            if key in DATE_KEYS:
                errs.extend(_strict_datetime_errors(child, child_path))
            else:
                errs.extend(_walk_datetime_fields(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            errs.extend(_walk_datetime_fields(child, f"{path}/{index}"))
    return errs


def aggregate(claims, not_applicable_reason=None):
    if not claims:
        return "NOT_APPLICABLE" if not_applicable_reason else "NOT_TESTED"
    if any(not isinstance(c, dict) for c in claims):
        return "INVALID_CLAIM"
    rs = [c.get("result_status") for c in claims]
    if any(not isinstance(status, str) for status in rs):
        return "INVALID_CLAIM"
    if all(status == "NOT_APPLICABLE" for status in rs):
        return "NOT_APPLICABLE"
    if "NOT_APPLICABLE" in rs:
        return "INVALID_MIXED_NOT_APPLICABLE"
    if "FAILED" in rs:
        return "PARTIAL" if ("VERIFIED" in rs or "PARTIAL" in rs) else "FAILED"
    if "PARTIAL" in rs:
        return "PARTIAL"
    if "NOT_TESTED" in rs:
        return "PARTIAL" if "VERIFIED" in rs else "NOT_TESTED"
    return "VERIFIED"


def _dict_or_empty(value):
    return value if isinstance(value, dict) else {}


def _datetime_or_none(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def check_record(rec, validator, sm):
    """Validate one record. Malformed input must yield readable errors, never an exception."""
    if not isinstance(rec, dict):
        return ["record: top-level value must be an object"]
    errs = []
    # 0. strict date-time validation (JSON Schema format checkers may be permissive)
    errs.extend(_walk_datetime_fields(rec))
    # 1. schema
    try:
        for e in sorted(validator.iter_errors(rec), key=lambda x: list(x.absolute_path))[:5]:
            loc = "/".join(str(x) for x in e.absolute_path) or "<root>"
            errs.append(f"schema: {loc}: {e.message[:140]}")
    except SchemaError as exc:
        errs.append(f"schema: invalid schema: {str(exc)[:160]}")
    claims = rec.get("claims")
    if claims is None:
        errs.append("claims: must be an array")
        claims = []
    elif not isinstance(claims, list):
        errs.append("claims: must be an array")
        claims = []
    dict_claims = []
    for index, claim in enumerate(claims):
        if isinstance(claim, dict):
            dict_claims.append(claim)
        else:
            errs.append(f"claims[{index}]: must be an object")
    # 2. aggregate + evidence min
    agg = aggregate(claims, rec.get("not_applicable_reason"))
    if agg == "INVALID_CLAIM":
        errs.append("aggregate: claims must be objects with a string result_status")
    elif agg == "INVALID_MIXED_NOT_APPLICABLE":
        errs.append("aggregate: NOT_APPLICABLE cannot be mixed with other claim results")
    elif agg != rec.get("result_status"):
        errs.append(f"aggregate: claims -> {agg}, record has {rec.get('result_status')}")
    if dict_claims:
        order = sm["evidence_order"]
        levels = []
        scope_map = sm.get("claim_scope_evidence") or {}
        for claim in dict_claims:
            level = claim.get("evidence_level")
            scope = claim.get("claim_scope")
            if isinstance(level, str) and level in order:
                levels.append(level)
                if isinstance(scope, str):
                    allowed = scope_map.get(scope)
                    if allowed is None:
                        errs.append(f"claims/{claim.get('id')}: unknown claim_scope {scope!r}")
                    elif level not in allowed:
                        errs.append(
                            f"claims/{claim.get('id')}: evidence_level {level!r} not allowed for "
                            f"claim_scope {scope!r} (allowed: {', '.join(allowed)})"
                        )
            else:
                errs.append(f"claims/{claim.get('id')}: unknown evidence_level {level!r}")
        if len(levels) == len(dict_claims):
            evmin = min(levels, key=lambda x: order.index(x))
            if evmin != rec.get("evidence_level"):
                errs.append(f"evidence_min: claims min -> {evmin}, record has {rec.get('evidence_level')}")
    # 3. legal combo
    st, rs = rec.get("current_state"), rec.get("result_status")
    legal = sm["legal_result"].get(st, []) if isinstance(st, str) else []
    if rs not in legal:
        errs.append(f"legal_combo: {st} + {rs} not allowed (allowed: {legal})")
    # 4. state events: transitions + chain + last == current_state
    evs = rec.get("state_events", [])
    if not isinstance(evs, list):
        errs.append("state_events: must be an array")
        evs = []
    allowed = {k: set(v) for k, v in sm["transitions"].items()}
    uni = sm["universal_transitions"]
    for frm in uni["to_BLOCKED_from"]:
        allowed.setdefault(frm, set()).add("BLOCKED")
    for frm in uni["to_CANCELLED_from"]:
        allowed.setdefault(frm, set()).add("CANCELLED")
    prev_to = None
    for i, ev in enumerate(evs):
        if not isinstance(ev, dict):
            errs.append(f"state_events[{i}]: must be an object")
            continue
        f, t = ev.get("from"), ev.get("to")
        if f not in allowed:
            errs.append(f"state_events[{i}]: unknown from={f}")
        elif t not in allowed[f]:
            errs.append(f"state_events[{i}]: illegal transition {f} -> {t}")
        if prev_to is not None and f != prev_to:
            errs.append(f"state_events[{i}]: chain break, prev.to={prev_to} but from={f}")
        prev_to = t
    if evs and prev_to != st:
        errs.append(f"state_events: last.to={prev_to} != current_state={st}")
    if st == "COMPLETED" and not evs:
        errs.append("state_events: COMPLETED requires an arrival event")
    # 5. route_history: last.to == route, chain, no no-op
    rh = rec.get("route_history", [])
    if not isinstance(rh, list):
        errs.append("route_history: must be an array")
        rh = []
    if rh and isinstance(rh[-1], dict) and rh[-1].get("to") != rec.get("route"):
        errs.append(f"route_history: last.to={rh[-1].get('to')} != route={rec.get('route')}")
    prev_rh = None
    for i, it in enumerate(rh):
        if not isinstance(it, dict):
            errs.append(f"route_history[{i}]: must be an object")
            continue
        if it.get("from") == it.get("to"):
            errs.append(f"route_history[{i}]: no-op route change {it.get('from')} -> {it.get('to')}")
        if prev_rh is not None and it.get("from") != prev_rh:
            errs.append(f"route_history[{i}]: chain break, prev.to={prev_rh} but from={it.get('from')}")
        prev_rh = it.get("to")
    # 6. timestamps monotonic
    for seq, label in ((evs, "state_events"), (rh, "route_history")):
        prev_t = None
        for i, it in enumerate(seq):
            if not isinstance(it, dict):
                continue
            raw_t = it.get("at")
            t = _datetime_or_none(raw_t)
            if t is None:
                continue
            if prev_t is not None and t < prev_t:
                errs.append(f"{label}[{i}]: timestamp goes backwards ({raw_t} < {seq[i - 1].get('at')})")
            prev_t = t
    # 7. claims: unique ids
    ids = [c.get("id") for c in dict_claims if isinstance(c.get("id"), str)]
    if len(ids) != len(set(ids)):
        errs.append(f"claims: duplicate claim id(s): {ids}")
    # 8. actor/verifier independence and authorization consistency
    executor = _dict_or_empty(rec.get("executor"))
    for claim in dict_claims:
        verifier = _dict_or_empty(claim.get("verifier"))
        if claim.get("result_status") == "VERIFIED":
            if not verifier.get("independent"):
                errs.append(f"claims/{claim.get('id')}: VERIFIED requires independent verifier")
            if verifier.get("id") == executor.get("id"):
                errs.append(f"claims/{claim.get('id')}: verifier id matches executor id")
            if verifier.get("session") == executor.get("session"):
                errs.append(f"claims/{claim.get('id')}: verifier session matches executor session")
    if rec.get("authorization_required") == "REQUIRED" and st in sm["executed_states_requiring_approval"]:
        if rec.get("authorization_status") in sm["blocked_approval_statuses"]:
            errs.append(f"authorization: state {st} with REQUIRED but status={rec.get('authorization_status')} (executed without valid approval)")
    auth = _dict_or_empty(rec.get("authorization"))
    if auth.get("consumed_at") and rec.get("authorization_consumed") != "YES":
        errs.append("authorization: consumed_at set but authorization_consumed != YES")
    if rec.get("authorization_consumed") == "YES" and not auth:
        errs.append("authorization: authorization_consumed=YES but authorization block missing")
    if rec.get("authorization_consumed") == "YES" and not auth.get("consumed_at"):
        errs.append("authorization: consumed YES requires consumed_at")
    if auth.get("consumed_at") and auth.get("expires_at"):
        consumed_at = _datetime_or_none(auth.get("consumed_at"))
        expires_at = _datetime_or_none(auth.get("expires_at"))
        if consumed_at and expires_at and consumed_at > expires_at:
            errs.append("authorization: consumed_at is later than expires_at")
    if auth.get("reassessed_at") and rec.get("authorization_status") == "APPROVED":
        errs.append("authorization: reassessed_at set but status is still APPROVED (risk change must set REQUESTED)")
    if auth.get("supersedes") and auth.get("supersedes") == auth.get("request_id"):
        errs.append("authorization: supersedes equals request_id (self-reference)")
    if rec.get("authorization_status") == "EXPIRED" and not (auth.get("expires_at") or auth.get("reassessed_at")):
        errs.append("authorization: EXPIRED but no expires_at/reassessed_at evidence")
    return errs


def explain_record(f, rec):
    print(f"  claims for {f}:")
    print(f"    {'id':<8} {'scope':<16} {'result':<13} {'evidence':<13} independent")
    claims = rec.get("claims") if isinstance(rec, dict) else []
    claims = claims if isinstance(claims, list) else []
    for c in claims:
        if not isinstance(c, dict):
            print("    <non-object claim entry>")
            continue
        v = _dict_or_empty(c.get("verifier"))
        print(f"    {str(c.get('id','')):<8} {str(c.get('claim_scope','')):<16} {str(c.get('result_status','')):<13} "
              f"{str(c.get('evidence_level','')):<13} {v.get('independent','-')}")
    print(f"    aggregate={aggregate(claims, rec.get('not_applicable_reason') if isinstance(rec, dict) else None)} "
          f"record={rec.get('result_status') if isinstance(rec, dict) else None} "
          f"state={rec.get('current_state') if isinstance(rec, dict) else None}")


def _load_json(path, label):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{label} not found: {path}")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{label} cannot be read: {path}: {exc}")
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} invalid JSON: {path}: line {exc.lineno} column {exc.colno}")


def _evaluate_record(rec, validator, sm):
    """Run check_record and convert any unexpected checker exception into a readable error."""
    try:
        return check_record(rec, validator, sm)
    except Exception as exc:  # defensive: malformed input must never surface as a traceback
        return [f"internal: record could not be evaluated: {type(exc).__name__}: {exc}"]


def _cross_record_errors(records):
    """SINGLE_USE replay detection across records that share (task_id, request_id).

    WORKFLOW §3.2: use_mode defaults to SINGLE_USE when omitted; once a SINGLE_USE
    approval has been consumed, no other record may consume or reuse that approval,
    neither in the same attempt nor in a later attempt.
    """
    errs = {}
    entries = []
    for f, rec in records:
        if not isinstance(rec, dict):
            continue
        auth = rec.get("authorization")
        if not isinstance(auth, dict):
            continue
        request_id, task_id = auth.get("request_id"), rec.get("task_id")
        if not isinstance(request_id, str) or not request_id or not isinstance(task_id, str):
            continue
        mode = auth.get("use_mode")
        if mode is None:
            mode = "SINGLE_USE"
        if mode != "SINGLE_USE":
            continue
        attempt = rec.get("attempt", 1)
        if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 1:
            errs.setdefault(f, []).append(
                f"authorization: attempt must be a positive integer for SINGLE_USE replay check (got {attempt!r})"
            )
            continue
        entries.append((f, (task_id, request_id), attempt, rec.get("authorization_consumed")))
    groups = {}
    for entry in entries:
        groups.setdefault(entry[1], []).append(entry)
    for items in groups.values():
        consumed = [e for e in items if e[3] == "YES"]
        if not consumed:
            continue
        min_attempt = min(e[2] for e in consumed)
        first = next(e for e in consumed if e[2] == min_attempt)
        for f, _, attempt, _ in items:
            if attempt > min_attempt:
                errs.setdefault(f, []).append(
                    "authorization: SINGLE_USE request_id replayed across attempts "
                    f"(first={Path(first[0]).name})"
                )
            elif attempt == min_attempt and f != first[0]:
                errs.setdefault(f, []).append(
                    "authorization: SINGLE_USE request_id consumed more than once in attempt "
                    f"{attempt} (first={Path(first[0]).name})"
                )
    return errs


def _prepare_contract(schema_p, sm_p):
    """Load schema + state machine and return (validator, sm) or raise ValueError with a readable message."""
    schema = _load_json(schema_p, "schema")
    sm = _load_json(sm_p, "state machine")
    machine_errors = _state_machine_errors(sm)
    if machine_errors:
        raise ValueError("; ".join(machine_errors[:8]))
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else "SchemaError"
        raise ValueError(f"schema invalid: {first_line[:200]}")
    return Draft202012Validator(schema, format_checker=FormatChecker()), sm


def _evaluate_files(files, validator, sm, cross=False):
    """Return (per-file errors dict, loaded records list). Raises ValueError on unreadable JSON.

    cross=False (default): single-record semantics. Each file is validated independently
    against the record contract; cross-record SINGLE_USE replay rules are NOT applied,
    even when several files are passed in one call.
    cross=True: explicit group semantics. SINGLE_USE replay rules are applied across the
    files of this call (used only by record-cross / explicit case groups).
    """
    records = [(f, _load_json(f, "record")) for f in files]
    sequence_errors = _cross_record_errors(records) if cross else {}
    out = {}
    for f, rec in records:
        errs = _evaluate_record(rec, validator, sm)
        errs.extend(sequence_errors.get(f, []))
        out[f] = errs
    return out, records


def _evaluate_group(files, validator, sm):
    """Explicit cross-record evaluation for one case group (SINGLE_USE rules on)."""
    return _evaluate_files(files, validator, sm, cross=True)


def cmd_record(schema_p, sm_p, files, explain=False):
    """Single-record check: every file is validated independently (no cross-record rules)."""
    try:
        v, sm = _prepare_contract(schema_p, sm_p)
    except ValueError as exc:
        print(f"FAIL  setup: {exc}")
        return 2
    try:
        errs_by_file, records = _evaluate_files(files, v, sm)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    bad = 0
    for f, rec in records:
        errs = errs_by_file[f]
        if explain:
            explain_record(f, rec)
        if errs:
            bad += 1
            print(f"FAIL  {f}")
            for e in errs:
                print(f"      - {e}")
        else:
            print(f"PASS  {f}")
    return 1 if bad else 0


CROSS_CASE_KEYS = {"id", "files", "expect"}
CROSS_EXPECT_KEYS = {"fail", "reasons"}


class CrossCaseSetupError(ValueError):
    """Raised when a cross-record cases manifest violates setup/path rules."""


def _validate_case_path(base_dir, cid, name):
    """Resolve one case input name inside base_dir; reject escapes and symlinks.

    Allowed: relative paths inside the directory of cases.json.
    Rejected: absolute paths, any '..' component, any symlink in the path
    (external or internal), and anything resolving outside base_dir.
    """
    if not isinstance(name, str) or not name:
        raise CrossCaseSetupError(f"case {cid}: files entries must be non-empty strings")
    if name.startswith("/") or Path(name).is_absolute():
        raise CrossCaseSetupError(f"case {cid}: {name}: absolute path not allowed")
    parts = Path(name).parts
    if any(part == ".." for part in parts):
        raise CrossCaseSetupError(f"case {cid}: {name}: '..' traversal not allowed")
    cur = base_dir
    for part in parts:
        cur = cur / part
        if cur.is_symlink():
            raise CrossCaseSetupError(f"case {cid}: {name}: symlink not allowed")
    try:
        base_resolved = base_dir.resolve()
        resolved = (base_dir / name).resolve(strict=False)
    except OSError as exc:
        raise CrossCaseSetupError(f"case {cid}: {name}: cannot resolve path: {exc}")
    if resolved == base_resolved or base_resolved not in resolved.parents:
        raise CrossCaseSetupError(f"case {cid}: {name}: resolves outside cases directory")
    return base_dir / name


def _load_cross_cases(cases_p):
    """Load and validate a cross-record cases manifest (shared by record-cross and selftest 4).

    Returns (base_dir, validated_cases). Raises ValueError/CrossCaseSetupError with a
    readable setup message. This is the single setup-validation path for cross-record
    cases: case schema, unique ids, exact expect keys, fail/reasons types, and input
    path containment (relative to the cases.json directory; no absolute paths, no '..',
    no symlinks, no resolution outside the directory).
    """
    cases_path = Path(cases_p)
    cases = _load_json(cases_path, "cross-record cases")
    if not isinstance(cases, list) or not cases:
        raise CrossCaseSetupError("cross-record cases must be a non-empty array")
    base_dir = cases_path.resolve().parent
    validated = []
    seen_ids = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise CrossCaseSetupError(f"case[{index}] must be an object")
        extra_case = sorted(set(case) - CROSS_CASE_KEYS)
        if extra_case:
            raise CrossCaseSetupError(f"case[{index}]: unknown key(s) {extra_case}")
        cid = case.get("id")
        names = case.get("files")
        expect = case.get("expect")
        if not isinstance(cid, str) or not cid:
            raise CrossCaseSetupError(f"case[{index}] requires a non-empty string id")
        if cid in seen_ids:
            raise CrossCaseSetupError(f"duplicate case id {cid}")
        seen_ids.add(cid)
        if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
            raise CrossCaseSetupError(f"case {cid}: files must be a non-empty list of names")
        if len(set(names)) != len(names):
            raise CrossCaseSetupError(f"case {cid}: duplicate file names")
        if not isinstance(expect, dict) or set(expect) != set(names):
            raise CrossCaseSetupError(f"case {cid}: expect must declare exactly the listed files")
        resolved = {}
        entries = {}
        for n in names:
            w = expect.get(n)
            if not isinstance(w, dict) or not isinstance(w.get("fail"), bool):
                raise CrossCaseSetupError(f"case {cid}: {n}: expect entry needs boolean fail")
            extra_expect = sorted(set(w) - CROSS_EXPECT_KEYS)
            if extra_expect:
                raise CrossCaseSetupError(f"case {cid}: {n}: unknown expect key(s) {extra_expect}")
            if w["fail"]:
                reasons = w.get("reasons")
                if not isinstance(reasons, list) or not reasons or not all(isinstance(r, str) and r for r in reasons):
                    raise CrossCaseSetupError(f"case {cid}: {n}: fail=true requires non-empty reasons")
                if len(set(reasons)) != len(reasons):
                    raise CrossCaseSetupError(f"case {cid}: {n}: duplicate reasons")
            elif w.get("reasons") not in (None, []):
                raise CrossCaseSetupError(f"case {cid}: {n}: fail=false must not declare reasons")
            resolved[n] = _validate_case_path(base_dir, cid, n)
            entries[n] = w
        missing = [n for n in names if not resolved[n].is_file()]
        if missing:
            raise CrossCaseSetupError(f"case {cid}: missing files {missing}")
        validated.append({"id": cid, "files": [(n, resolved[n]) for n in names], "expect": entries})
    return base_dir, validated


def _match_case_result(case, errs_by_file):
    """Exact expectation matching for one validated cross-record case.

    `reasons` are exact full error strings: every declared reason must be present
    and no other error may appear. Returns a list of problem strings (empty = matched).
    """
    details = []
    for n, p in case["files"]:
        errs = errs_by_file[str(p)]
        w = case["expect"][n]
        if any("Traceback" in e or e.startswith("internal:") for e in errs):
            details.append(f"{n}: internal/traceback error {errs[:2]}")
            continue
        if w["fail"]:
            reasons = w.get("reasons") or []
            miss = [r for r in reasons if r not in errs]
            extra = [e for e in errs if e not in reasons]
            if not errs:
                details.append(f"{n}: expected FAIL got PASS")
            if miss:
                details.append(f"{n}: missing reasons {miss}")
            if extra:
                details.append(f"{n}: undeclared errors {extra}")
        elif errs:
            details.append(f"{n}: expected PASS got {errs[:2]}")
    return details


def cmd_record_cross(schema_p, sm_p, cases_p):
    """Explicit cross-record check over a case manifest (cases.json).

    Manifest: JSON array of {id, files:[...], expect:{<filename>:{fail:bool, reasons:[...]}}}.
    Each case is evaluated as ONE group with SINGLE_USE replay rules enabled. A case passes
    only when every file matches its expectation exactly: fail flag matches, every declared
    reason appears verbatim (exact error set), and no undeclared error appears. Input paths
    must be relative to the cases.json directory (absolute paths, '..' traversal, symlinks
    and paths resolving outside the directory are setup errors). Exit codes: 0 all cases
    matched, 1 at least one case mismatch, 2 setup/usage error.
    """
    try:
        v, sm = _prepare_contract(schema_p, sm_p)
    except ValueError as exc:
        print(f"FAIL  setup: {exc}")
        return 2
    try:
        _base_dir, cases = _load_cross_cases(cases_p)
    except ValueError as exc:
        print(f"FAIL  setup: {exc}")
        return 2
    bad = 0
    for case in cases:
        cid = case["id"]
        files = [str(p) for _, p in case["files"]]
        try:
            errs_by_file, _ = _evaluate_group(files, v, sm)
        except ValueError as exc:
            print(f"FAIL  setup: case {cid}: {exc}")
            return 2
        details = _match_case_result(case, errs_by_file)
        if details:
            bad += 1
            print(f"FAIL  case: {cid}")
            for d in details:
                print(f"      - {d}")
        else:
            print(f"PASS  case: {cid}")
    if bad:
        print(f"FAIL  record-cross: {bad} of {len(cases)} case(s) mismatched")
        return 1
    print(f"PASS  record-cross: {len(cases)} case(s) matched")
    return 0


def _load_docs_expectations():
    path = Path(__file__).parent / "docs_cases" / "expected_docs.json"
    exp = _load_json(path, "docs expectation manifest")
    if not isinstance(exp, dict) or not isinstance(exp.get("by_dir_name"), dict):
        raise ValueError("docs expectation manifest must be an object with a 'by_dir_name' mapping")
    return exp["by_dir_name"]


REVIEW_NORMATIVE_MODAL = r"(?:只能|仅能|仅限|仅允许|仅可|必须|不得|不能|不应|禁止)"
REVIEW_NORMATIVE_COND = r"(?:只有|除非|若|例外)"
REVIEW_AFTER_RE = re.compile(r"^[`\s]{0,3}" + REVIEW_NORMATIVE_MODAL)
REVIEW_BEFORE_MODAL_RE = re.compile(REVIEW_NORMATIVE_MODAL + r"[^。；，、\n]{0,10}$")
REVIEW_BEFORE_COND_RE = re.compile(REVIEW_NORMATIVE_COND + r"[^。；\n]{0,14}$")


def _review_suppressed(line):
    """A COMPLETED x non-VERIFIED line is suppressed only for structural or normative reasons.

    Structural: a WORKFLOW violation-table row (| V-<n> |).
    Normative: a modal/conditional operator directly governing the token COMPLETED
    (within 3 chars after it, or within 10/14 chars before it without sentence breaks).
    """
    if re.match(r"^\|\s*V-\d+\s*\|", line.strip()):
        return True
    for m in re.finditer(r"COMPLETED", line):
        before = line[max(0, m.start() - 16):m.start()]
        after = line[m.end():m.end() + 4]
        if REVIEW_AFTER_RE.search(after):
            return True
        if REVIEW_BEFORE_MODAL_RE.search(before) or REVIEW_BEFORE_COND_RE.search(before):
            return True
    return False


def cmd_docs(docs_dir, schema_p, sm_p):
    d = Path(docs_dir)
    if not d.is_dir():
        print(f"FAIL  docs dir not found: {d}")
        return 2
    try:
        schema = _load_json(schema_p, "schema")
        sm = _load_json(sm_p, "state machine")
        Draft202012Validator.check_schema(schema)
    except ValueError as exc:
        print(f"FAIL  docs setup: {exc}")
        return 2
    except SchemaError as exc:
        first_line = str(exc).strip().splitlines()[0] if str(exc).strip() else "SchemaError"
        print(f"FAIL  docs setup: schema invalid: {first_line[:200]}")
        return 2
    bad = 0
    machine_errors = _state_machine_errors(sm)
    if machine_errors:
        print("FAIL  " + "; ".join(machine_errors[:8]))
        return 2
    try:
        expectations = _load_docs_expectations()
    except ValueError as exc:
        print(f"FAIL  docs expectation: {exc}")
        return 2
    files = sorted(p for p in d.rglob("*.md") if p.is_file())
    print("== A. forbidden vocabulary ==")
    for name, rx in FORBIDDEN_TOKENS:
        hits = []
        for f in files:
            rel = f.relative_to(d).as_posix()
            for i, masked in _markdown_visible_lines(f.read_text(encoding="utf-8")):
                if rx.search(_unescape_markdown(masked)):
                    hits.append(f"{rel}:{i}")
        if hits:
            bad += 1
            print(f"FAIL  {name}: {len(hits)} hit(s) -> {', '.join(hits[:6])}")
        else:
            print(f"PASS  {name}: 0 hit")
    print("== B. local links ==")
    total = 0
    nonabs, missing, isdir, unresolved = [], [], [], []
    for f in files:
        rel = f.relative_to(d).as_posix()
        dests, unres = _markdown_analysis(f.read_text(encoding="utf-8"))
        for u in unres:
            unresolved.append(f"{rel}: [{u}]")
        for t in dests:
            t = t.strip()
            if not t or t.startswith(("http://", "https://", "#")):
                continue
            total += 1
            if not t.startswith("/"):
                nonabs.append(f"{rel}: {t[:60]}")
                continue
            if not os.path.exists(t):
                missing.append(f"{rel}: {t}")
            elif os.path.isdir(t):
                isdir.append(f"{rel}: {t}")
    for label, arr in (("non-absolute", nonabs), ("missing target", missing),
                       ("target is dir", isdir), ("unresolved reference", unresolved)):
        if arr:
            bad += 1
            print(f"FAIL  {label}: {len(arr)} -> {arr[:5]}")
        else:
            print(f"PASS  {label}: 0")
    print(f"INFO  total local links checked: {total} in {len(files)} file(s)")
    exp_entry = expectations.get(d.name)
    if exp_entry is None:
        print(f"INFO  no docs expectation for directory name {d.name!r}; file/link counts are informational")
    else:
        exp_files = exp_entry.get("markdown_files") if isinstance(exp_entry, dict) else None
        exp_links = exp_entry.get("local_links") if isinstance(exp_entry, dict) else None
        if (not isinstance(exp_files, int) or isinstance(exp_files, bool) or exp_files < 0
                or not isinstance(exp_links, int) or isinstance(exp_links, bool) or exp_links < 0):
            print(f"FAIL  docs expectation: entry for {d.name!r} needs non-negative integer markdown_files and local_links")
            return 2
        if len(files) != exp_files:
            bad += 1
            print(f"FAIL  markdown file count: expected {exp_files}, found {len(files)}")
        else:
            print(f"PASS  markdown file count: {len(files)}")
        if total != exp_links:
            bad += 1
            print(f"FAIL  local link count: expected {exp_links}, found {total}")
        else:
            print(f"PASS  local link count: {total}")
    print("== C. required field / rule coverage ==")
    for fname, tokens in DOC_RULES:
        p = d / fname
        if not p.exists():
            bad += 1
            print(f"FAIL  {fname}: missing")
            continue
        txt = p.read_text(encoding="utf-8")
        miss = [t for t in tokens if t not in txt]
        if miss:
            bad += 1
            print(f"FAIL  {fname}: missing {miss}")
        else:
            print(f"PASS  {fname}: {len(tokens)} tokens present")
    print("== D. COMPLETED x non-VERIFIED (review-only) ==")
    review = 0
    for f in files:
        rel = f.relative_to(d).as_posix()
        for i, line in _markdown_prose_lines(f.read_text(encoding="utf-8")):
            if "COMPLETED" in line and re.search(r"PARTIAL|FAILED|NOT_TESTED", line):
                if not _review_suppressed(line):
                    review += 1
                    print(f"REVIEW {rel}:{i}: {line[:120]}")
    if not review:
        print("PASS  no unreviewed COMPLETED x non-VERIFIED line")
    print("== E. WORKFLOW 1.1 transition table vs state_machine.json ==")
    wf = d / "WORKFLOW.md"
    if not wf.exists():
        bad += 1
        print("FAIL  WORKFLOW.md: missing")
    else:
        sm = _load_json(sm_p, "state machine")
        lines = wf.read_text(encoding="utf-8").splitlines()
        start = next((i for i, l in enumerate(lines)
                      if re.fullmatch(r"###\s+1\.1(?:\s+.*)?", l.strip())), None)
        end = next((i for i, l in enumerate(lines)
                    if start is not None and i > start
                    and re.fullmatch(r"##\s+2\.\s+状态定义与进入条件。?", l.strip())), None)
        if start is None or end is None:
            bad += 1
            print("FAIL  WORKFLOW.md: section 1.1 heading or section 2 boundary not found")
        else:
            doc, dups = {}, []
            row_re = re.compile(r"^\|\s*`([A-Z_]+)`\s*\|\s*(.*?)\s*\|\s*$")
            for l in lines[start:end]:
                m = row_re.match(l)
                if not m:
                    continue
                st, cell = m.group(1), m.group(2)
                if st in doc:
                    dups.append(st)
                doc[st] = set(re.findall(r"`([A-Z_]+)`", cell))
            machine = {}
            for st in sm["states"]:
                s_ = set(sm["transitions"].get(st, []))
                if st in sm["universal_transitions"]["to_BLOCKED_from"]:
                    s_.add("BLOCKED")
                if st in sm["universal_transitions"]["to_CANCELLED_from"]:
                    s_.add("CANCELLED")
                machine[st] = s_
            errs = [f"duplicate row {x}" for x in dups]
            for st in sm["states"]:
                if st not in doc:
                    errs.append(f"missing row {st}")
                    continue
                miss = sorted(machine[st] - doc[st])
                extra = sorted(doc[st] - machine[st])
                if miss:
                    errs.append(f"{st}: doc missing {miss}")
                if extra:
                    errs.append(f"{st}: doc extra {extra}")
            for st in doc:
                if st not in machine:
                    errs.append(f"unknown state row {st}")
            if errs:
                bad += 1
                print(f"FAIL  drift: {len(errs)} -> {errs[:5]}")
            else:
                print(f"PASS  drift: {len(doc)} state rows match state_machine.json")
    return 1 if bad else 0


def _run_simulate(sim_dir, out_dir):
    """Run simulate.py into out_dir only; returns (rc, stdout, stderr)."""
    sim = Path(sim_dir) / "simulate.py"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    r = subprocess.run([sys.executable, str(sim), "--out", str(out_dir)],
                       capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout or ""), (r.stderr or "")


def _sim_snapshot(sim_dir):
    """Snapshot the whole tree under sim_dir: relative path -> typed entry tuple.

    Covers the directory itself, every subdirectory (mtime_ns), regular files
    (size, mtime_ns, sha256) and symlinks (link target, lstat mtime_ns; never
    followed). A missing sim_dir yields an empty snapshot.
    """
    sim = Path(sim_dir)
    snap = {}
    try:
        root_st = sim.lstat()
    except OSError:
        return snap
    if not stat.S_ISDIR(root_st.st_mode):
        return snap
    snap["."] = ("dir", root_st.st_mtime_ns)
    for dirpath, dirnames, filenames in os.walk(sim, followlinks=False):
        base = Path(dirpath)
        for name in sorted(dirnames) + sorted(filenames):
            p = base / name
            rel = str(p.relative_to(sim))
            try:
                st = p.lstat()
            except OSError as exc:
                snap[rel] = ("error", type(exc).__name__)
                continue
            if stat.S_ISLNK(st.st_mode):
                try:
                    target = os.readlink(p)
                except OSError as exc:
                    target = f"<unreadable: {type(exc).__name__}>"
                snap[rel] = ("symlink", target, st.st_mtime_ns)
            elif stat.S_ISDIR(st.st_mode):
                snap[rel] = ("dir", st.st_mtime_ns)
            elif stat.S_ISREG(st.st_mode):
                try:
                    digest = hashlib.sha256(p.read_bytes()).hexdigest()
                except OSError as exc:
                    digest = f"<unreadable: {type(exc).__name__}>"
                snap[rel] = ("file", st.st_size, st.st_mtime_ns, digest)
            else:
                snap[rel] = ("other", st.st_mode)
    return snap


def _resolve_sim_contract(sim_dir, schema_p=None, sm_p=None):
    sim = Path(sim_dir).resolve()
    root = sim.parent
    candidates_schema = [Path(schema_p)] if schema_p else [
        root / "deliverables" / "TASK_RECORD.schema.json",
        root / "schema" / "TASK_RECORD.schema.json",
    ]
    candidates_sm = [Path(sm_p)] if sm_p else [
        root / "updef" / "state_machine.json",
        Path(__file__).resolve().parent / "state_machine.json",
    ]
    schema = next((p for p in candidates_schema if p.is_file()), None)
    sm = next((p for p in candidates_sm if p.is_file()), None)
    return schema, sm


def cmd_sim(sim_dir, schema_p=None, sm_p=None):
    """Read-only simulation verification with a post-integrity snapshot on every path.

    Validates the committed sim/records/*.json with the checker's own record rules,
    then regenerates into a temporary directory and requires byte-identical records,
    log and report. A whole-tree snapshot (directories, files, symlinks) is taken
    before and after the check on every success/failure/exception path; any change
    to sim_dir fails the command. Never writes into sim_dir.
    """
    sim = Path(sim_dir)
    before = _sim_snapshot(sim)
    try:
        rc = _cmd_sim_impl(sim, sim_dir, schema_p, sm_p)
    except Exception as exc:  # integrity snapshot must still run on internal errors
        print(f"FAIL  simulation: internal error: {type(exc).__name__}: {exc}")
        rc = 2
    try:
        after = _sim_snapshot(sim)
    except Exception as exc:
        print(f"FAIL  simulation: post-integrity snapshot failed: {type(exc).__name__}: {exc}")
        return 1
    if before != after:
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        print(f"FAIL  simulation: sim tree changed during read-only check: {changed[:5]}")
        return 1
    if rc == 0:
        print("PASS  simulation: ALL_OK")
    return rc


def _cmd_sim_impl(sim, sim_dir, schema_p=None, sm_p=None):
    """Body of cmd_sim; returns rc without doing the before/after tree comparison."""
    if not (sim / "simulate.py").is_file() or not (sim / "records").is_dir():
        print(f"FAIL  simulation assets not found in {sim_dir}")
        return 2
    schema_path, sm_path = _resolve_sim_contract(sim_dir, schema_p, sm_p)
    if schema_path is None or sm_path is None:
        print(f"FAIL  simulation contract not found for {sim_dir} (need schema + state_machine)")
        return 2
    try:
        v, sm = _prepare_contract(schema_path, sm_path)
    except ValueError as exc:
        print(f"FAIL  simulation setup: {exc}")
        return 2
    committed = sorted((sim / "records").glob("*.json"))
    if not committed:
        print("FAIL  simulation: no committed records found")
        return 1
    problems = []
    for path in committed:
        try:
            rec = _load_json(path, "record")
        except ValueError as exc:
            problems.append(str(exc))
            continue
        errs = _evaluate_record(rec, v, sm)
        if errs:
            problems.append(f"{path.name}: {errs[0]}")
    with tempfile.TemporaryDirectory(prefix="updef_sim_") as td:
        tmp = Path(td)
        rc, out, err = _run_simulate(sim_dir, tmp)
        tail = (out or "").strip().splitlines()[-1:] or ["<no output>"]
        if rc != 0 or tail[0] != "ALL_OK":
            print(f"FAIL  simulation: generator rc={rc} last={tail[0]}")
            if err:
                print(err.strip()[:400])
            return 1
        generated = sorted((tmp / "records").glob("*.json"))
        gen_names = [p.name for p in generated]
        com_names = [p.name for p in committed]
        if gen_names != com_names:
            problems.append(f"record set drift: committed={com_names} generated={gen_names}")
        for name in sorted(set(gen_names) & set(com_names)):
            gen_p, com_p = tmp / "records" / name, sim / "records" / name
            try:
                gen_b, com_b = gen_p.read_bytes(), com_p.read_bytes()
            except OSError as exc:
                problems.append(f"{name}: unreadable: {exc}")
                continue
            if gen_b != com_b:
                try:
                    same_json = json.loads(gen_b.decode("utf-8")) == json.loads(com_b.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError):
                    same_json = False
                suffix = "; JSON semantics equal" if same_json else "; JSON semantics differ"
                problems.append(f"{name}: committed record differs from regenerated output (byte mismatch{suffix})")
        for name in ("sim_run.log", "SIMULATION_REPORT.md"):
            gen_p, com_p = tmp / name, sim / name
            if not com_p.is_file():
                problems.append(f"{name}: committed file missing")
            elif not gen_p.is_file():
                problems.append(f"{name}: generator did not produce it")
            elif gen_p.read_bytes() != com_p.read_bytes():
                problems.append(f"{name}: committed file differs from regenerated output (byte mismatch)")
    if problems:
        print(f"FAIL  simulation: {len(problems)} problem(s)")
        for p in problems[:8]:
            print(f"      - {p}")
        return 1
    return 0


def cmd_sim_generate(sim_dir, out_dir):
    """Generate simulation artifacts into an explicit output directory (never sim_dir by default)."""
    if not (Path(sim_dir) / "simulate.py").is_file():
        print(f"FAIL  simulate.py not found in {sim_dir}")
        return 2
    out = Path(out_dir)
    sim_root = Path(sim_dir).resolve()
    out_res = out.resolve()
    if out_res == sim_root or sim_root in out_res.parents:
        print(f"FAIL  simulation generate: refusing to write inside the committed sim directory ({out})")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rc, stdout, stderr = _run_simulate(sim_dir, out)
    tail = (stdout or "").strip().splitlines()[-1:] or ["<no output>"]
    if rc == 0 and tail[0] == "ALL_OK":
        print(f"PASS  simulation generated: {out} (ALL_OK)")
        return 0
    print(f"FAIL  simulation generate: rc={rc} last={tail[0]}")
    if stderr:
        print(stderr.strip()[:400])
    return 1


def _quiet_docs(docs_dir, schema_p, sm_p):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cmd_docs(str(docs_dir), schema_p, sm_p)
    return rc, buf.getvalue()


def _selftest_docs_case(name, docs_dir, schema_p, sm_p, mutate, expected_rc,
                        expected_text=None, forbidden_text=None):
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "docs"
        shutil.copytree(docs_dir, tmp)
        local_sm = Path(td) / "state_machine.json"
        shutil.copyfile(sm_p, local_sm)
        mutate(tmp, local_sm)
        rc, out = _quiet_docs(tmp, schema_p, local_sm)
        ok = rc == expected_rc
        if expected_text:
            ok = ok and expected_text in out
        if forbidden_text:
            ok = ok and forbidden_text not in out
        if ok:
            print(f"PASS  docs case: {name}")
            return 0
        print(f"FAIL  docs case: {name} (rc={rc}, expected={expected_rc})")
        return 1


def cmd_selftest(docs_dir, schema_p, sm_p, sim_dir):
    """Negative tests proving the checker actually catches drift/regressions."""
    bad = 0
    d = Path(docs_dir)
    try:
        sm_errors = _state_machine_errors(_load_json(sm_p, "state machine"))
    except ValueError as exc:
        print(f"FAIL  selftest setup: {exc}")
        return 1
    if sm_errors:
        print("FAIL  selftest setup: " + "; ".join(sm_errors[:8]))
        return 1
    print("== selftest 1: baseline docs must PASS ==")
    rc, out = _quiet_docs(d, schema_p, sm_p)
    if rc == 0:
        print("PASS  baseline docs rc=0")
    else:
        bad += 1
        print("FAIL  baseline docs rc=%s\n%s" % (rc, out[-400:]))

    print("== selftest 2: WORKFLOW 1.1 drift must be caught ==")
    wf_rel = "WORKFLOW.md"
    cases = [
        ("drop edge RECEIVED->CANCELLED", "| `RECEIVED` | `UNDERSTANDING`、`BLOCKED`、`CANCELLED` |",
         "| `RECEIVED` | `UNDERSTANDING`、`BLOCKED` |"),
        ("add illegal edge COMPLETED->BLOCKED", "| `COMPLETED` | `ROLLBACK` |",
         "| `COMPLETED` | `ROLLBACK`、`BLOCKED` |"),
        ("delete TRIAGED row", "| `TRIAGED` | `DIRECT_EXECUTION`、`CLARIFYING`、`RESEARCHING`、`PLANNING`、`BLOCKED`、`CANCELLED` |", ""),
    ]
    for name, old, new in cases:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "docs"
            shutil.copytree(d, tmp)
            p = tmp / wf_rel
            txt = p.read_text(encoding="utf-8")
            if old not in txt:
                bad += 1
                print(f"FAIL  drift case '{name}': anchor not found (doc changed?)")
                continue
            p.write_text(txt.replace(old, new, 1), encoding="utf-8")
            rc, out = _quiet_docs(tmp, schema_p, sm_p)
            if rc != 0 and "== E." in out and "FAIL" in out.split("== E.")[1]:
                print(f"PASS  drift case caught: {name}")
            else:
                bad += 1
                print(f"FAIL  drift case NOT caught: {name} (rc={rc})")

    print("== selftest 3: docs parser and machine mutations ==")

    def append_to_readme(text):
        def mutate(tmp, _local_sm):
            p = tmp / "README.md"
            p.write_text(p.read_text(encoding="utf-8") + "\n" + text + "\n", encoding="utf-8")
        return mutate

    def add_subdir_doc(rel, text):
        def mutate(tmp, _local_sm):
            p = tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        return mutate

    def append_title_link_to_readme():
        def mutate(tmp, _local_sm):
            p = tmp / "README.md"
            target = tmp / "README.md"
            p.write_text(p.read_text(encoding="utf-8") + f"\n[title]({target} \"valid title\")\n", encoding="utf-8")
        return mutate

    def mutate_workflow(old, new):
        def mutate(tmp, _local_sm):
            p = tmp / wf_rel
            contents = p.read_text(encoding="utf-8")
            if old not in contents:
                raise ValueError(f"workflow anchor not found: {old}")
            p.write_text(contents.replace(old, new, 1), encoding="utf-8")
        return mutate

    def mutate_machine(fn):
        def mutate(_tmp, local_sm):
            machine = _load_json(local_sm, "state machine")
            fn(machine)
            local_sm.write_text(json.dumps(machine, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return mutate

    docs_cases = [
        ("FAIL / BLOCKED spacing", append_to_readme("Forbidden spelling: FAIL / BLOCKED."), 1, "FAIL  FAIL/BLOCKED:", None),
        ("link title accepted", append_title_link_to_readme(), 0, "INFO  total local links checked:", "FAIL  missing target"),
        ("fenced link ignored", append_to_readme("```text\n[x](/definitely/missing-updef-fixture)\n```"), 0, "INFO  total local links checked:", "FAIL  missing target"),
        ("image destination ignored", append_to_readme("![image](relative-image.png)"), 0, "INFO  total local links checked:", "FAIL  non-absolute"),
        ("review suppression does not hide review", append_to_readme("COMPLETED + PARTIAL outcome with 仅 marker"), 0, "REVIEW README.md:", None),
        ("1.10 heading is not 1.1", mutate_workflow("### 1.1 状态迁移表（机器可读契约）", "### 1.10 状态迁移表（机器可读契约）"), 1, "section 1.1 heading", None),
        ("missing section 2 boundary", mutate_workflow("## 2. 状态定义与进入条件", "### 2. 状态定义与进入条件"), 1, "section 2 boundary", None),
        ("unknown universal state rejected", mutate_machine(lambda m: m["universal_transitions"]["to_BLOCKED_from"].append("FOO")), 2, "invalid state in to_BLOCKED_from", None),
        ("unknown transition source rejected", mutate_machine(lambda m: m["transitions"].update({"FOO": []})), 2, "unknown transition source FOO", None),
        ("duplicate state rejected", mutate_machine(lambda m: m["states"].append("RECEIVED")), 2, "duplicate state entries", None),
        ("version wrong type rejected", mutate_machine(lambda m: m.__setitem__("version", 123)), 2, "version must be a non-empty string", None),
        ("terminal set wrong rejected", mutate_machine(lambda m: m.__setitem__("terminal_states", ["COMPLETED"])), 2, "terminal_states must be COMPLETED and CANCELLED", None),
        ("missing transition source rejected", mutate_machine(lambda m: m["transitions"].pop("RECEIVED")), 2, "missing transition source RECEIVED", None),
        ("unknown transition target rejected", mutate_machine(lambda m: m["transitions"]["RECEIVED"].append("FOO")), 2, "invalid transition targets for RECEIVED", None),
        ("universal content emptied rejected", mutate_machine(lambda m: m["universal_transitions"].__setitem__("to_BLOCKED_from", [])), 2, "universal_transitions do not match the canonical map", None),
        ("legal_result content widened rejected", mutate_machine(lambda m: m["legal_result"]["REPLANNING"].append("VERIFIED")), 2, "legal_result does not match the canonical matrix", None),
        ("legal_result invalid value rejected", mutate_machine(lambda m: m["legal_result"]["COMPLETED"].append("BOGUS")), 2, "invalid legal_result values for COMPLETED", None),
        ("claim_scope content widened rejected", mutate_machine(lambda m: m["claim_scope_evidence"]["REAL_BEHAVIOR"].append("SIMULATION")), 2, "claim_scope_evidence does not match the canonical map", None),
        ("evidence_order reversed rejected", mutate_machine(lambda m: m.__setitem__("evidence_order", ["REAL_RUN", "SIMULATION", "DESKTOP_CHECK"])), 2, "evidence_order must be DESKTOP_CHECK < SIMULATION < REAL_RUN", None),
        ("blocked statuses widened rejected", mutate_machine(lambda m: m["blocked_approval_statuses"].append("APPROVED")), 2, "blocked_approval_statuses must match its canonical set", None),
        ("unknown top-level key rejected", mutate_machine(lambda m: m.__setitem__("extra_key", 1)), 2, "unknown key extra_key", None),
        ("duplicate transition entries rejected", mutate_machine(lambda m: m["transitions"]["RECEIVED"].append("UNDERSTANDING")), 2, "duplicate transition target for RECEIVED", None),
        ("claim_scope mapping key dropped rejected", mutate_machine(lambda m: m["claim_scope_evidence"].pop("REAL_BEHAVIOR")), 2, "missing claim scope(s) ['REAL_BEHAVIOR']", None),
        ("inline code forbidden token ignored", append_to_readme("Code mention: `SIMULATED_ONLY` is literal."), 0, "PASS  SIMULATED_ONLY: 0 hit", "FAIL  SIMULATED_ONLY"),
        ("fenced forbidden token ignored", append_to_readme("```text\nVERIFIED_LIMITED\n```"), 0, "PASS  VERIFIED_LIMITED: 0 hit", "FAIL  VERIFIED_LIMITED"),
        ("escaped forbidden token caught", append_to_readme("Escaped spelling: SIMULATED\\_ONLY."), 1, "FAIL  SIMULATED_ONLY:", None),
        ("reference link missing target caught", append_to_readme("[see][ref-missing]\n\n[ref-missing]: /definitely/missing-ref-updef"), 1, "FAIL  missing target:", None),
        ("reference definition in fence ignored", append_to_readme("```text\n[ref-fence]: /definitely/missing-ref-updef\n```"), 0, "INFO  total local links checked:", "FAIL  missing target"),
        ("inline code link ignored", append_to_readme("Literal: `[x](/definitely/missing-inline)`."), 0, "INFO  total local links checked:", "FAIL  missing target"),
        ("subdirectory doc scanned", add_subdir_doc("sub/NOTE.md", "Forbidden: SIMULATED_ONLY."), 1, "sub/NOTE.md:1", None),
        ("review suppression requires normative phrase", append_to_readme("COMPLETED with PARTIAL — 必须尽快修复"), 0, "REVIEW README.md:", None),
        ("normative COMPLETED rule suppressed", append_to_readme("`COMPLETED` 只能与 `VERIFIED` 搭配，`PARTIAL` 不得作为完成。"), 0, "PASS  no unreviewed COMPLETED x non-VERIFIED line", "REVIEW README.md:"),
        ("unresolved reference label reported", append_to_readme("Broken: [text][no-such-label]"), 1, "FAIL  unresolved reference:", None),
    ]
    s3_executed = []
    for name, mutate, expected_rc, expected_text, forbidden_text in docs_cases:
        s3_executed.append(name)
        try:
            bad += _selftest_docs_case(name, d, schema_p, sm_p, mutate, expected_rc,
                                       expected_text, forbidden_text)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            bad += 1
            print(f"FAIL  docs case: {name} ({exc})")

    with tempfile.TemporaryDirectory() as td:
        rc, out = _quiet_docs(d, Path(td) / "missing-schema.json", sm_p)
        s3_executed.append("missing schema path returns rc=2")
        if rc == 2 and "schema not found" in out:
            print("PASS  docs case: missing schema path returns rc=2")
        else:
            bad += 1
            print(f"FAIL  docs case: missing schema path (rc={rc})")

    with tempfile.TemporaryDirectory() as td:
        bad_schema = Path(td) / "bad-schema.json"
        bad_schema.write_text("[]\n", encoding="utf-8")
        rc, out = _quiet_docs(d, bad_schema, sm_p)
        s3_executed.append("schema invalid returns rc=2")
        if rc == 2 and "schema invalid" in out:
            print("PASS  docs case: schema invalid returns rc=2")
        else:
            bad += 1
            print(f"FAIL  docs case: schema invalid returns rc=2 (rc={rc})")

    try:
        dcm = _load_json(Path(__file__).parent / "docs_cases" / "cases.json", "docs cases manifest")
        declared3 = dcm.get("selftest3_cases") if isinstance(dcm, dict) else None
        if not isinstance(declared3, list) or len(declared3) != len(set(declared3)) or set(declared3) != set(s3_executed):
            bad += 1
            print(f"FAIL  docs case manifest: selftest3 missing={sorted(set(declared3 or []) - set(s3_executed))} extra={sorted(set(s3_executed) - set(declared3 or []))}")
        else:
            print(f"PASS  docs case manifest: {len(s3_executed)} cases match docs_cases/cases.json")
    except ValueError as exc:
        bad += 1
        print(f"FAIL  docs case manifest: {exc}")

    print("== selftest 4: record fixtures behave as declared ==")
    try:
        v, sm = _prepare_contract(schema_p, sm_p)
    except ValueError as exc:
        print(f"FAIL  fixture setup: {exc}")
        return 1
    tdir = Path(__file__).parent / "tests"
    if not tdir.is_dir():
        print(f"FAIL  fixture directory missing: {tdir}")
        return 1
    try:
        manifest = _load_json(tdir / "manifest.json", "fixture manifest")
    except ValueError as exc:
        print(f"FAIL  fixture manifest: {exc}")
        return 1
    if not isinstance(manifest, dict) or not isinstance(manifest.get("fixtures"), dict):
        print("FAIL  fixture manifest: top-level object with a 'fixtures' mapping is required")
        return 1
    declared = manifest["fixtures"]
    actual = {p.name for p in tdir.glob("*.json")} - {"manifest.json"}
    expected_names = set(declared)
    if actual != expected_names:
        bad += 1
        print(f"FAIL  fixture set: manifest={len(expected_names)} disk={len(actual)}; missing_on_disk={sorted(expected_names - actual)} undeclared={sorted(actual - expected_names)}")
    TEST_MANIFEST_KEYS = {"category", "expected_rc", "must_errors", "allowed_errors", "forbidden_errors", "cross_group_allowed"}
    n_bad = n_ok = n_setup = 0
    for name in sorted(expected_names & actual):
        entry = declared[name]
        f = tdir / name
        if not isinstance(entry, dict):
            bad += 1
            print(f"FAIL  fixture {name}: manifest entry must be an object")
            continue
        unknown_keys = sorted(set(entry) - TEST_MANIFEST_KEYS)
        if unknown_keys:
            bad += 1
            print(f"FAIL  fixture {name}: unknown manifest key(s) {unknown_keys}")
            continue
        cat = entry.get("category")
        must = entry.get("must_errors")
        allowed = entry.get("allowed_errors")
        forbidden = entry.get("forbidden_errors")
        exp_rc = entry.get("expected_rc")
        xga = entry.get("cross_group_allowed")
        if (cat not in ("invalid", "valid", "malformed")
                or not isinstance(must, list) or not all(isinstance(x, str) for x in must)
                or not isinstance(allowed, list) or not all(isinstance(x, str) for x in allowed)
                or not isinstance(forbidden, list) or not all(isinstance(x, str) for x in forbidden)
                or not isinstance(exp_rc, int) or isinstance(exp_rc, bool)
                or not isinstance(xga, bool)):
            bad += 1
            print(f"FAIL  fixture {name}: manifest entry fields malformed")
            continue
        if xga:
            bad += 1
            print(f"FAIL  fixture {name}: ordinary fixture must set cross_group_allowed=false")
            continue
        if cat == "malformed":
            if exp_rc != 2:
                bad += 1
                print(f"FAIL  fixture {name}: malformed fixture must declare expected_rc=2")
                continue
            # Malformed JSON is a SETUP FAILURE (observed rc=2), never counted as an invalid fixture caught.
            try:
                _evaluate_files([str(f)], v, sm)
            except ValueError:
                n_setup += 1
                continue
            bad += 1
            print(f"FAIL  fixture {name}: declared malformed but parsed as JSON (setup failure expected)")
            continue
        try:
            errs_by_file, _ = _evaluate_files([str(f)], v, sm)
        except ValueError as exc:
            bad += 1
            print(f"FAIL  fixture {name}: unreadable JSON is a setup failure, not counted as {cat}: {exc}")
            continue
        errs = errs_by_file[str(f)]
        observed_rc = 1 if errs else 0
        hit_forbidden = [tok for tok in forbidden if any(tok in e for e in errs)]
        if hit_forbidden:
            bad += 1
            print(f"FAIL  fixture {name}: forbidden error token(s) {hit_forbidden}")
            continue
        if cat == "invalid":
            if exp_rc != 1:
                bad += 1
                print(f"FAIL  fixture {name}: invalid fixture must declare expected_rc=1")
                continue
            if not errs:
                bad += 1
                print(f"FAIL  fixture {name}: expected FAIL, got PASS")
                continue
            if observed_rc != exp_rc:
                bad += 1
                print(f"FAIL  fixture {name}: expected_rc={exp_rc} but observed rc={observed_rc}")
                continue
            missing = [e for e in must if e not in errs]
            unexpected = [e for e in errs if e not in must and not any(a in e for a in allowed)]
            if missing or unexpected:
                bad += 1
                print(f"FAIL  fixture {name}: error set mismatch; missing={missing} unexpected={unexpected}")
                continue
            n_bad += 1
        else:
            if exp_rc != 0 or must:
                bad += 1
                print(f"FAIL  fixture {name}: valid fixture must declare expected_rc=0 and no must_errors")
                continue
            if errs:
                bad += 1
                print(f"FAIL  fixture {name}: expected PASS, got {len(errs)} error(s): {errs[:3]}")
                continue
            if observed_rc != exp_rc:
                bad += 1
                print(f"FAIL  fixture {name}: expected_rc={exp_rc} but observed rc={observed_rc}")
                continue
            n_ok += 1
    summary = f"PASS  fixtures: {n_bad} invalid caught, {n_ok} valid passed" if bad == 0 else f"INFO  fixtures: {n_bad} invalid caught, {n_ok} valid passed"
    if n_setup:
        summary += f", {n_setup} malformed counted as setup failure"
    print(summary)

    # Isolation proof: single-record batch results must equal per-file isolated results
    # (cross-record SINGLE_USE rules are never applied by the ordinary record path).
    files_all = sorted(str(p) for p in tdir.glob("*.json")
                       if p.name != "manifest.json"
                       and declared.get(p.name, {}).get("category") != "malformed")
    batch_errs, _ = _evaluate_files(files_all, v, sm)
    bleed = [Path(p).name for p in files_all if batch_errs[p] != _evaluate_files([p], v, sm)[0][p]]
    if bleed:
        bad += 1
        print(f"FAIL  isolation: batch single-record differs from per-file for {bleed}")
    else:
        print("PASS  isolation: batch single-record results equal per-file isolated results (no cross-record bleed)")

    # Malformed JSON must be classified as a setup failure, never as "invalid caught".
    with tempfile.TemporaryDirectory() as td:
        broken = Path(td) / "broken.json"
        broken.write_text("{ not json", encoding="utf-8")
        try:
            _evaluate_files([str(broken)], v, sm)
            bad += 1
            print("FAIL  malformed fixture: broken JSON was not rejected as setup failure")
        except ValueError:
            print("PASS  malformed fixture: broken JSON rejected as setup failure (not counted as invalid caught)")

    # Explicit cross-record cases (tests_cross/cases.json), evaluated group by group.
    # Setup validation is shared with `record-cross` via _load_cross_cases (P2/P6);
    # expectations are exact error sets (P5); tests_cross/manifest.json carries no
    # expectation fields (cases.json is the single expectation authority, P4).
    cdir = Path(__file__).parent / "tests_cross"
    try:
        _cbase, cases = _load_cross_cases(cdir / "cases.json")
        cmanifest = _load_json(cdir / "manifest.json", "cross-record manifest")
    except ValueError as exc:
        bad += 1
        print(f"FAIL  cross-record setup: {exc}")
        cases, cmanifest = [], {}
    if not isinstance(cmanifest, dict):
        bad += 1
        print("FAIL  cross-record manifest: top-level object is required")
        cmanifest = {}
    else:
        if cmanifest.get("expectation_authority") != "cases.json":
            bad += 1
            print("FAIL  cross-record manifest: expectation_authority must be 'cases.json'")
        if cmanifest.get("cases_file") != "cases.json":
            bad += 1
            print("FAIL  cross-record manifest: cases_file must be 'cases.json'")
        extra_top = sorted(set(cmanifest) - {"version", "description", "cases_file", "expectation_authority", "fixtures"})
        if extra_top:
            bad += 1
            print(f"FAIL  cross-record manifest: unknown top-level key(s) {extra_top}")
    cdeclared = cmanifest.get("fixtures")
    cdisk = {p.relative_to(cdir).as_posix() for p in cdir.rglob("*.json")} - {"cases.json", "manifest.json"}
    if not isinstance(cdeclared, dict) or set(cdeclared) != cdisk:
        bad += 1
        print(f"FAIL  cross-record fixture set: manifest={sorted((cdeclared or {}).keys())} disk={sorted(cdisk)}")
        cdeclared = cdeclared if isinstance(cdeclared, dict) else {}
    stale_expect_keys = {"expected_rc", "must_errors", "allowed_errors"}
    allowed_cross_manifest_keys = {"category", "forbidden_errors", "cross_group_allowed", "note"}
    for cname, centry in sorted(cdeclared.items()):
        if not isinstance(centry, dict):
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: entry must be an object")
            continue
        stale = sorted(set(centry) & stale_expect_keys)
        if stale:
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: expectation field(s) {stale} must not be declared (cases.json is the single expectation authority)")
            continue
        extra = sorted(set(centry) - allowed_cross_manifest_keys)
        if extra:
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: unknown key(s) {extra}")
            continue
        if centry.get("cross_group_allowed") is not True:
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: cross_group_allowed must be true")
            continue
        if centry.get("category") != "cross-record":
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: category must be 'cross-record'")
            continue
        forb = centry.get("forbidden_errors")
        if not isinstance(forb, list) or not all(isinstance(x, str) for x in forb):
            bad += 1
            print(f"FAIL  cross-record manifest {cname}: forbidden_errors must be a list of strings")
    referenced = {n for c in cases for n, _ in c["files"]}
    if cases and referenced != cdisk:
        bad += 1
        print(f"FAIL  cross-record coverage: unreferenced={sorted(cdisk - referenced)} unknown={sorted(referenced - cdisk)}")
    n_cross = 0
    for case in cases:
        cid = case["id"]
        files = [str(p) for _, p in case["files"]]
        try:
            errs_by_file, _ = _evaluate_group(files, v, sm)
        except ValueError as exc:
            bad += 1
            print(f"FAIL  cross-record case {cid}: unreadable input ({exc})")
            continue
        details = _match_case_result(case, errs_by_file)
        for n, p in case["files"]:
            centry = cdeclared.get(n)
            forb = centry.get("forbidden_errors", []) if isinstance(centry, dict) else []
            hit = [t for t in forb if any(t in e for e in errs_by_file[str(p)])]
            if hit:
                details.append(f"{n}: forbidden token(s) {hit}")
        if details:
            bad += 1
            print(f"FAIL  cross-record case: {cid} ({'; '.join(details)})")
        else:
            n_cross += 1
            print(f"PASS  cross-record case: {cid}")
    print(f"PASS  cross-record cases: {n_cross} passed" if bad == 0 else f"INFO  cross-record cases: {n_cross} passed")

    print("== selftest 5: simulation must be ALL_OK (read-only) ==")
    sim_root = Path(sim_dir).resolve()
    probe = sim_root / "selftest_out_probe"
    s5_executed = []

    def _s5(label, ok, detail):
        nonlocal bad
        s5_executed.append(label)
        if ok:
            print(f"PASS  {label}")
        else:
            bad += 1
            print(f"FAIL  {label}: {detail}")

    before_probe = _sim_snapshot(sim_root)
    for label, target in (("sim dir itself rejected", sim_root),
                          ("sim subdirectory rejected", probe),
                          ("sim/records rejected", sim_root / "records")):
        rc_p, _, _ = _run_simulate(sim_dir, target)
        created = target == probe and probe.exists()
        _s5(label, rc_p == 2 and not created, f"rc={rc_p} created={created}")
    with tempfile.TemporaryDirectory(prefix="updef_simlink_") as td:
        link_sim = Path(td) / "link_to_sim"
        link_rec = Path(td) / "link_to_records"
        os.symlink(sim_root, link_sim)
        os.symlink(sim_root / "records", link_rec)
        for label, target in (("symlink to sim rejected", link_sim),
                              ("symlink to sim/records rejected", link_rec)):
            rc_p, _, _ = _run_simulate(sim_dir, target)
            _s5(label, rc_p == 2, f"rc={rc_p}")
        for label, target in (("sim-generate sim subdirectory rejected", probe),
                              ("sim-generate symlink to sim rejected", link_sim)):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_g = cmd_sim_generate(sim_dir, target)
            _s5(label, rc_g == 2 and not probe.exists(), f"rc={rc_g}")
        legal = Path(td) / "legal_out"
        rc_l, out_l, _ = _run_simulate(sim_dir, legal)
        legal_ok = rc_l == 0 and (out_l or "").strip().splitlines()[-1:] == ["ALL_OK"] and (legal / "records").is_dir()
        _s5("legal temp out accepted", legal_ok, f"rc={rc_l}")
    after_probe = _sim_snapshot(sim_root)
    _s5("sim tree unchanged after probes", before_probe == after_probe and not probe.exists(), "sim tree changed or probe dir created")
    if probe.exists():
        bad += 1
        print(f"FAIL  sim --out guard: probe directory was created ({probe})")
        shutil.rmtree(probe, ignore_errors=True)
    try:
        dcm = _load_json(Path(__file__).parent / "docs_cases" / "cases.json", "docs cases manifest")
        declared5 = dcm.get("selftest5_guard_cases") if isinstance(dcm, dict) else None
        if not isinstance(declared5, list) or len(declared5) != len(set(declared5)) or set(declared5) != set(s5_executed):
            bad += 1
            print(f"FAIL  docs case manifest: selftest5 missing={sorted(set(declared5 or []) - set(s5_executed))} extra={sorted(set(s5_executed) - set(declared5 or []))}")
        else:
            print(f"PASS  docs case manifest: {len(s5_executed)} sim guard cases match docs_cases/cases.json")
    except ValueError as exc:
        bad += 1
        print(f"FAIL  docs case manifest: {exc}")
    rc = cmd_sim(sim_dir, schema_p, sm_p)
    if rc != 0:
        bad += 1
    if bad == 0:
        print("SELFTEST_OK")
        return 0
    print(f"SELFTEST_FAIL ({bad} problem(s))")
    return 1


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "record":
        args = argv[2:]
        explain = False
        if args and args[0] == "--explain":
            explain = True
            args = args[1:]
        if len(args) < 3:
            print(__doc__)
            return 2
        return cmd_record(args[0], args[1], args[2:], explain)
    if cmd == "record-cross":
        if len(argv) != 5:
            print(__doc__)
            return 2
        return cmd_record_cross(argv[2], argv[3], argv[4])
    if cmd == "docs":
        if len(argv) != 5:
            print(__doc__)
            return 2
        return cmd_docs(argv[2], argv[3], argv[4])
    if cmd == "sim":
        if len(argv) != 3:
            print(__doc__)
            return 2
        return cmd_sim(argv[2])
    if cmd == "sim-generate":
        if len(argv) != 4:
            print(__doc__)
            return 2
        return cmd_sim_generate(argv[2], argv[3])
    if cmd == "selftest":
        if len(argv) != 6:
            print(__doc__)
            return 2
        return cmd_selftest(argv[2], argv[3], argv[4], argv[5])
    if cmd == "all":
        if len(argv) != 6:
            print(__doc__)
            return 2
        rc1 = cmd_docs(argv[2], argv[4], argv[5])
        print("--")
        up = Path(__file__).resolve().parent
        root = up.parent
        example = root / "examples" / "example_task_record.json"
        # `all` must exit 0 on a healthy tree: run record on the example (must PASS), not on
        # the intentionally-invalid fixtures; selftest covers the fixture matrix.
        rc2 = cmd_record(argv[4], argv[5], [str(example)]) if example.is_file() else 2
        print("--")
        cases = up / "tests_cross" / "cases.json"
        rc3 = cmd_record_cross(argv[4], argv[5], str(cases)) if cases.is_file() else 2
        print("--")
        rc4 = cmd_sim(argv[3], argv[4], argv[5])
        print("--")
        return 1 if (rc1 or rc2 or rc3 or rc4) else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
