#!/usr/bin/env python3
"""Measure annotated digital SPI traces; never emit SDC or declare closure."""
import argparse
from bisect import bisect_left, bisect_right
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

SIGNALS=('spiss','spiclk','spimosi','spimiso')

def number(value):
    try:
        result=Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError('invalid timestamp') from error
    if not result.is_finite() or result<0:
        raise ValueError('timestamps and error must be finite and nonnegative')
    return result

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def summary(values,error):
    return {'count':len(values),'minimumNs':str(min(values)) if values else None,
            'maximumNs':str(max(values)) if values else None,
            'minimumMinusTimestampErrorNs':str(max(Decimal(0),min(values)-2*error)) if values else None}

def analyze(trace,metadata):
    for field in ('pocket_model','os_version','core_bitstream_sha256','acquisition_method','thresholds','probe_loading'):
        if not isinstance(metadata.get(field),str) or not metadata[field].strip():
            raise ValueError('missing acquisition metadata: '+field)
    if len(metadata['core_bitstream_sha256'])!=64 or any(c not in '0123456789abcdef' for c in metadata['core_bitstream_sha256'].lower()):
        raise ValueError('invalid core bitstream SHA256')
    error=number(metadata['timestamp_error_ns'])
    windows=[(number(w['start']),number(w['end'])) for w in metadata['host_receive_windows_ns']]
    if not windows or any(a>=b for a,b in windows) or any(a[1]>b[0] for a,b in zip(windows,windows[1:])):
        raise ValueError('host windows must be nonempty, ordered and nonoverlapping')
    with trace.open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=['time_ns',*SIGNALS]:
            raise ValueError('expected canonical time_ns,spiss,spiclk,spimosi,spimiso CSV')
        rows=[]
        for row in reader:
            if any(row.get(k) not in ('0','1') for k in SIGNALS) or None in row:
                raise ValueError('digital signals must be 0 or 1')
            time=number(row['time_ns'])
            if rows and time<=rows[-1][0]:
                raise ValueError('timestamps must strictly increase; use one snapshot per timestamp')
            rows.append((time,tuple(int(row[k]) for k in SIGNALS)))
    if len(rows)<2 or rows[0][1][0]!=1:
        raise ValueError('trace must start with select high before a complete transaction')
    if windows[0][0]<rows[0][0] or windows[-1][1]>rows[-1][0]:
        raise ValueError('host window outside trace')
    changes={i:[] for i in (2,3)}
    for previous,current in zip(rows,rows[1:]):
        for i in changes:
            if previous[1][i]!=current[1][i]:changes[i].append(current[0])
    frames=[];frame=None
    for previous,current in zip(rows,rows[1:]):
        t,state=current;old=previous[1]
        select_change=state[0]!=old[0]
        rising=old[1]==0 and state[1]==1
        if select_change and rising:
            raise ValueError('ambiguous select/rising-clock coincidence')
        if select_change:
            if state[0]==0:
                frame={'start':t,'edges':[],'rises':[]}
            elif frame is not None:
                frame['end']=t;frames.append(frame);frame=None
        if frame is not None and state[0]==0 and state[1]!=old[1]:
            frame['edges'].append((t,state[1]))
            if rising:frame['rises'].append(t)
    if frame is not None:
        raise ValueError('trace ends in incomplete selected transaction')
    metrics={k:[] for k in ('clockHigh','clockLow','risingSpacing','bytePublicationSpacing','selectToFirstRise','lastRiseToSelect')}
    data={name:{'setup':[],'hold':[],'setupCensored':[],'holdCensored':[]} for name in SIGNALS[2:]}
    samples=0;publications=0;selected_frames=0
    for f in frames:
        used=False
        for a,b in windows:
            start=max(a,f['start']);end=min(b,f['end'])
            if start>=end:continue
            rises=[t for t in f['rises'] if start<=t<end]
            if not rises:continue
            used=True;samples+=len(rises)
            for (t,level),(u,_) in zip(f['edges'],f['edges'][1:]):
                if start<=t and u<end:metrics['clockHigh' if level else 'clockLow'].append(u-t)
            # Windows cannot supply a serial-byte phase. Track all edges from
            # observed select assertion, then retain only host-owned edges.
            for t,u in zip(f['rises'],f['rises'][1:]):
                if start<=t and u<end:metrics['risingSpacing'].append(u-t)
            byte_edges=f['rises'][3::4]
            publications+=sum(start<=t<end for t in byte_edges)
            for t,u in zip(byte_edges,byte_edges[1:]):
                if start<=t and u<end:metrics['bytePublicationSpacing'].append(u-t)
            if f['rises'] and a<=f['start'] and f['rises'][0]<b:
                metrics['selectToFirstRise'].append(f['rises'][0]-f['start'])
            if f['rises'] and a<=f['rises'][-1] and f['end']<=b:
                metrics['lastRiseToSelect'].append(f['end']-f['rises'][-1])
            for t in rises:
                for index,name in ((2,'spimosi'),(3,'spimiso')):
                    ts=changes[index];left=bisect_right(ts,t)-1;right=bisect_left(ts,t)
                    before=ts[left] if left>=0 and ts[left]>=start else None
                    after=ts[right] if right<len(ts) and ts[right]<end else None
                    data[name]['setup' if before is not None else 'setupCensored'].append(t-(before if before is not None else start))
                    data[name]['hold' if after is not None else 'holdCensored'].append((after if after is not None else end)-t)
        selected_frames+=used
    if not samples:raise ValueError('no host receive rising edges in annotated windows')
    return {'state':'observed-digital-capture-only-not-a-guaranteed-timing-contract',
            'metadata':metadata,'traceSHA256':sha(trace),'toolSHA256':sha(Path(__file__)),
            'selectedTransactions':selected_frames,'hostReceiveRisingEdges':samples,'inferredBytePublications':publications,
            'observedIntervals':{k:summary(v,error) for k,v in metrics.items()},
            'observedDataStability':{n:{k:summary(v,error) for k,v in sets.items()} for n,sets in data.items()},
            'limits':['Host ownership is supplied annotation, not inferred or electrically measured.',
                      'Byte publication spacing is inferred from every fourth receive edge after select, not an internal register measurement.',
                      'Censored stability intervals are observed lower bounds, not exact setup/hold samples.',
                      'Timestamp subtraction accounts only for supplied per-edge error; omitted glitches, bandwidth, channel skew and threshold/probe effects need separate review.',
                      'Measured extrema do not guarantee all devices, OS versions or conditions. No manufacturer limits, internal route/metastability bounds, SDC, fit gate clearance or device qualification.']}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trace',type=Path);p.add_argument('metadata',type=Path);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result=analyze(args.trace,json.loads(args.metadata.read_text()))
    result['metadataSHA256']=sha(args.metadata)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print('Observed capture analyzed; no timing contract or SDC generated.')

if __name__=='__main__':main()
