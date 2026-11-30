#!/usr/bin/env python3
"""Exhaustively check factored take terms and direct one-hot outputs."""
from itertools import product

def bank_select(ts,mc,inc,xy,alt,dh,wh,mulu,ldhlsp,reg_a):
    step=ts==2 or (ts==3 and mc==1 and ((inc>>2)&1)==1)
    c=[step and xy==0, step and (inc&3)==2, dh and ts==3,
       (dh or mulu) and ts==4, wh and xy==0 and ts==4,
       wh and ts==4, ldhlsp and ts==4]
    take=[]
    prior=False
    for condition in c:
        take.append(condition and not prior)
        prior=prior or condition
    take.append(not prior)
    addr=[(alt<<2)|(inc&3),(xy&2)|3,(alt<<2)|2,(alt<<2)|1,
          (alt<<2)|2,(xy&2)|3,2,reg_a]
    out=0
    for enabled,a in zip(take,addr):
        if enabled: out |= 1<<a
    return out

def reference(ts,mc,inc,xy,alt,dh,wh,mulu,ldhlsp,reg_a):
    step=ts==2 or (ts==3 and mc==1 and ((inc>>2)&1)==1)
    if step and xy==0:return 1<<((alt<<2)|(inc&3))
    if step and (inc&3)==2:return 1<<((xy&2)|3)
    if dh and ts==3:return 1<<((alt<<2)|2)
    if (dh or mulu) and ts==4:return 1<<((alt<<2)|1)
    if wh and xy==0 and ts==4:return 1<<((alt<<2)|2)
    if wh and ts==4:return 1<<((xy&2)|3)
    if ldhlsp and ts==4:return 1<<2
    return 1<<reg_a

def main():
 n=0
 for x in product(range(8),range(8),range(16),range(4),range(2),range(2),range(2),range(2),range(2),range(8)):
  a=bank_select(*x); b=reference(*x)
  assert a==b and a.bit_count()==1,(x,a,b)
  n+=1
 assert n==1048576
 print(f'PASS {n} factored binary priority/address combinations')
if __name__=='__main__':main()
