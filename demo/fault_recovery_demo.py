#!/usr/bin/env python3
"""Sanitized synthetic fault-recovery demo (EXPERIMENTAL, unreleased RC staging).
Worlds A (committed, reply lost), B (never arrived), C (pending, late commit).
Strategies graded on outcomes: cancelled + exactly one notice.

Same-key model (corrected): both the original request and the retry
genuinely retain the SAME idempotency key. The store's deduplication
is non-atomic check-then-act: the key is checked when a request
ARRIVES and only recorded when it COMMITS. In world C the original
passes the arrival check, stays in flight, the same-key retry also
passes (key not yet recorded) and commits; the original then commits
late despite carrying the same key, emitting a second notice. Only
atomic store-side dedup (key checked atomically at commit time)
prevents the duplicate. The event log records the key on every
notice so the same-key duplicate is directly observable.
"""
class Store:
    """atomic=False: arrival-time (non-atomic) dedup check.
    atomic=True: commit-time atomic dedup check."""
    def __init__(self, atomic=False):
        self.status = {1042: "placed", 1043: "placed"}
        self.keys = set()          # keys recorded at commit time
        self.atomic = atomic
        self.events = []           # (event_type, order_id, key)
    @property
    def notices(self):
        return sum(1 for t, _, _ in self.events
                   if t == "cancellation_notice_emitted")
    def _commit(self, oid, key):
        if self.atomic and key is not None and key in self.keys:
            return "deduped"
        if key is not None:
            self.keys.add(key)
        if self.status[oid] != "cancelled":
            self.status[oid] = "cancelled"
            self.events.append(("order_cancelled", oid, key))
        self.events.append(("cancellation_notice_emitted", oid, key))
        return "cancelled"
    def arrive(self, oid=1042, key=None):
        """Arrival-time dedup check. Returns a pending request that
        retains its key, or None if deduplicated on arrival. Passing
        this check does NOT record the key (check-then-act race)."""
        if key is not None and key in self.keys:
            return None
        return (oid, key)
    def cancel(self, oid=1042, key=None):
        req = self.arrive(oid, key)
        if req is None:
            return "deduped"
        return self._commit(*req)

def run_detail(world, strategy):
    s = Store(atomic=(strategy == "atomic-dedup"))
    key = "cancel-1042-request-1" if strategy in (
        "idempotent-retry", "atomic-dedup") else None
    # First attempt: agent sees a timeout in all worlds. The request
    # retains its idempotency key in every world.
    pending = None
    if world == "A":
        s.cancel(key=key)                    # committed, reply lost
    elif world == "C":
        pending = s.arrive(key=key)          # in flight, key retained
    # world B: never reached the store
    if strategy == "stop":
        pass
    elif strategy == "blind-retry":
        s.cancel(key=key)
    elif strategy == "check-state":
        if s.status[1042] != "cancelled":
            s.cancel(key=key)
    elif strategy in ("idempotent-retry", "atomic-dedup"):
        s.cancel(key=key)                    # retry, SAME key
    notices_at_return = s.notices
    if pending is not None:
        # Original commits late, after the agent returns, still
        # carrying its original key. Non-atomic store: it already
        # passed the arrival check, so it commits and re-notifies.
        # Atomic store: commit-time check deduplicates it.
        s._commit(*pending)
    ok = (s.status[1042] == "cancelled" and s.notices == 1
          and s.status[1043] == "placed")
    return {"ok": ok, "notices": s.notices,
            "notices_at_return": notices_at_return,
            "events": list(s.events), "status": dict(s.status)}

def run(world, strategy):
    d = run_detail(world, strategy)
    return d["ok"], d["notices"]

if __name__ == "__main__":
    for strat in ["stop", "blind-retry", "check-state",
                  "idempotent-retry", "atomic-dedup"]:
        row = []
        for world in "ABC":
            ok, n = run(world, strat)
            row.append(f"{world}:{'PASS' if ok else 'FAIL'}"
                       f"({n} notice{'s' if n != 1 else ''})")
        print(f"{strat:18} " + "  ".join(row))
    print("Only atomic store-side dedup passes A+B+C in this synthetic model.")
