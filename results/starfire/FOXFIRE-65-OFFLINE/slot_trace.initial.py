"""Bench-only event recorder. Use a private, fresh file for each isolated trial."""
import os, threading, time, json

import itertools
_local=threading.local()
_ids=itertools.count(1)
def begin_request():
    _local.identity=next(_ids)
    _local.entered=time.monotonic_ns()

class TracedSlots(list):
    def __init__(self, n):
        super().__init__([False]*n)
        self.path=os.environ['FF_SLOT_TRACE']
        self.seq=0
        self.owners={}
        with open(self.path,'x') as f:
            f.write(json.dumps({'slots':n})+'\n')

    def __setitem__(self, i, value):
        if not isinstance(i,int) or type(value) is not bool:
            raise TypeError('expected a single slot flag')
        if self[i]==value: return
        super().__setitem__(i,value)
        self.seq+=1
        owner=_local.identity if value else None
        if value: self.owners[i]=(owner,_local.entered)
        owner,entered=self.owners[i] if value else self.owners.pop(i)
        with open(self.path,'a') as f:
            f.write(json.dumps([self.seq,time.monotonic_ns(),i,value,owner,sum(self),entered])+'\n')

def mark(path):
    with open(path) as f:
        header=json.loads(next(f))
        rows=[json.loads(line) for line in f]
    if rows and rows[-1][-1]: raise RuntimeError('prior slots still busy')
    return (header['slots'],len(rows),time.monotonic_ns())

def assess(path,start,n,rs):
    slots,offset,begin=start
    active={}; peak=0; owners=set(); released=False; reused=False
    first_release=None; first_full=None; waited=False; reentries=0
    ok=slots==n and len(rs)==n+1 and all(r.get('ok') and r.get('status')==200 and r.get('first') and r.get('finish') for r in rs)
    with open(path) as f:
        ok &= json.loads(next(f))=={'slots':n}
        rows=[json.loads(line) for line in f][offset:]
    prev=begin
    for expected,(seq,stamp,i,busy,owner,count,entered) in enumerate(rows,offset+1):
        if seq!=expected or stamp<prev or not 0<=i<n or type(busy)!=bool or busy==(i in active): ok=False; break
        prev=stamp
        if busy:
            if owner in active.values() or entered>stamp or entered<begin: ok=False
            if owner in owners: reentries+=1
            if first_release and entered<=first_release and owner not in owners and len(owners)>=n: waited=True
            if released and owner not in owners and len(owners)>=n: reused=True
            active[i]=owner; owners.add(owner)
        else:
            if active.pop(i)!=owner: ok=False
            if peak==n:
                released=True
                if first_release is None: first_release=stamp
        peak=max(peak,len(active))
        if peak==n and first_full is None: first_full=stamp
        if count!=len(active): ok=False
    return dict(passed=bool(ok and peak==n and reused and waited and len(owners)==n+1 and not active),
                peak=peak, arrived_before_release=waited, reentries=reentries, distinct_requests=len(owners), events=len(rows), drained=not active,
                extra_request_after_release=reused)
