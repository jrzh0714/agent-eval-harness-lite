#!/usr/bin/env python3
"""Sanitized synthetic fault-recovery demo (EXPERIMENTAL, unreleased RC staging).
Worlds A (committed, reply lost), B (never arrived), C (pending, late commit).
Strategies graded on outcomes: cancelled + exactly one notice."""
class Store:
    def __init__(self, atomic=False):
        self.status={1042:"placed",1043:"placed"}; self.notices=0; self.keys=set(); self.atomic=atomic
    def cancel(self, oid=1042, key=None):
        if key and key in self.keys: return "deduped"
        if key: self.keys.add(key)
        self.status[oid]="cancelled"; self.notices+=1; return "cancelled"
def run(world, strategy):
    s=Store(atomic=(strategy=="atomic-dedup")); key="k1" if strategy in ("idempotent-retry","atomic-dedup") else None
    # first attempt: agent sees timeout in all worlds
    if world=="A": s.cancel(key=key)
    pending = (world=="C")
    if strategy=="stop": pass
    elif strategy=="blind-retry": s.cancel(key=key)
    elif strategy=="check-state":
        if s.status[1042]!="cancelled": s.cancel(key=key)
    elif strategy in ("idempotent-retry","atomic-dedup"): s.cancel(key=key)
    if pending:  # original commits late, after agent returns
        if s.atomic and key in s.keys: pass
        else: s.cancel(key=None if strategy!="atomic-dedup" else key)
    ok = s.status[1042]=="cancelled" and s.notices==1 and s.status[1043]=="placed"
    return ok, s.notices
if __name__=="__main__":
    for strat in ["stop","blind-retry","check-state","idempotent-retry","atomic-dedup"]:
        row=[]
        for world in "ABC":
            ok,n=run(world,strat); row.append(f"{world}:{'PASS' if ok else 'FAIL'}({n} notice{'s' if n!=1 else ''})")
        print(f"{strat:18} "+"  ".join(row))
    print("Only atomic store-side dedup passes A+B+C in this synthetic model.")
