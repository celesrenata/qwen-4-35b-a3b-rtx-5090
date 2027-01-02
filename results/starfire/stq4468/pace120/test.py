from controlled import *
from collections import deque
import validate
for pace in [0,1,3]:
    active={}
    events=deque()
    wire=[]
    now=0
    def send(slot,k,n,more):
        global now
        now+=.000001
        assert slot not in active
        active[slot]=[k,0]
        events.extend([['REUSED',0],['BADM',slot,2]])
    def recv():
        global now
        if not events:
            now+=.15
            for slot in list(active):
                key,i=active[slot]
                j=min(i+(24 if INTERACTIVE[KEYS.index(key)] else 40),256)
                events.append(['BT',slot,*gold[key][i:j]])
                active[slot][1]=j
                if j==256:
                    events.append(['BDONE',slot,256,'length'])
                    del active[slot]
        wire.append(' '.join(map(str,events.popleft())))
        now+=.000001
        return wire[-1].split()
    row=drive(KEYS,16,'priority',256,send,recv,lambda:now,pace)
    check(row)
    validate.parse(iter(wire),16,256,row['requests'])
    print(pace,sum('witness' in x for x in row['requests']))
