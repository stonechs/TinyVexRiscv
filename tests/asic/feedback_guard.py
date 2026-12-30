"""Control-state check for the falling-edge fetch and serial feedback mux.

Use Python 3 with assertions enabled. This over-approximates legal stalls
and flushes. It checks synchronous reachability, not post-route delays.
"""
from itertools import product

if not __debug__:
    raise SystemExit("Assertions must be enabled")

# Sample immediately after each rising edge. Valid is the last falling
# edge's registered fetch. Pending is the board's one-cycle read response.
# Instruction class is retained across a stalled EX or a serial step.
# OTHER includes branches, jumps and stores. A load cannot be serial.
EMPTY, OTHER, LOAD, SERIAL = range(4)
start = (EMPTY, False, False, False)
seen = {start}
todo = [start]
edges = set()
while todo:
    state = todo.pop()
    ex, running, valid, pending = state
    assert not running or (ex == SERIAL and not valid)
    assert not pending or ex == EMPTY
    for ready, stall, kill, more, accept, decode in product(
            (False, True), (False, True), (False, True), (False, True),
            (False, True), range(4)):
        # MEM blocking, loader ownership and fetch halt can all suppress
        # ready. Decode may discard an accepted response on a redirect.
        fetched = ready and ex == EMPTY and not valid
        if fetched != valid:
            assert not running
        # No fetch can replace the held instruction during a serial EX.
        if running:
            assert not fetched and ex != LOAD
        # Execute may be held by a bus wait or other backpressure.
        cont = ex == SERIAL and more
        blocked = stall or (ex == LOAD and not accept)
        issue_read = ex == LOAD and not blocked and not kill
        next_run = not kill and (running if stall else cont)
        if kill:
            next_ex = EMPTY
        elif ex != EMPTY and (blocked or cont):
            next_ex = ex
        else:
            next_ex = decode if fetched and not stall else EMPTY
        if issue_read != pending:
            assert not running and not next_run
        nxt = (next_ex, next_run, fetched, issue_read)
        edges.add((state, nxt))
        if nxt not in seen:
            todo.append(nxt)
            seen.add(nxt)

assert any(x[1] for x in seen) and any(x[3] for x in seen)
assert {(s[2], t[2]) for s, t in edges} == {(0, 0), (1, 0), (0, 1)}
print(f"PASS feedback gate: {len(seen)} states, {len(edges)} transitions")
