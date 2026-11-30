#!/usr/bin/env python3
"""Review one raw SignalTap SPI CSV in sample positions, never calibrated time."""
import argparse,collections,csv,hashlib,io,json
from pathlib import Path

P='io_bridge_peripheral:ibs|'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def review(path):
 text=path.read_text();start=text.index('time unit:')
 rows=list(csv.reader(io.StringIO(text[start:]),skipinitialspace=True))
 header=[x.strip() for x in rows[0]]
 if header[-1]=='':header=header[:-1]
 assert len(header)==105 and len(set(header))==105
 indices={name:i for i,name in enumerate(header)}
 snapshots=[];discarded=[]
 for row in rows[1:]:
  if row and row[-1]=='':row=row[:-1]
  if len(row)!=len(header):raise ValueError('Malformed CSV row')
  index=int(row[0])
  if not all(v in ['0','1'] for v in row[1:]):
   discarded.append(index);continue
  if snapshots and index<=snapshots[-1][0]:raise ValueError('Nonincreasing export position')
  snapshots.append((index,row))
 assert snapshots and discarded==[0],('Unexpected unknown rows',discarded)
 assert all(b[0]-a[0]==1 for a,b in zip(snapshots,snapshots[1:]))
 data=[r for _,r in snapshots]
 def bit(i,name):return int(data[i][indices[name]])
 def word(i,stem,width):return sum(bit(i,P+f'{stem}[{j}]')<<j for j in range(width))
 def rises(name,a,b):return [i for i in range(max(a,1),b) if bit(i-1,name)==0 and bit(i,name)==1]
 windows=[];begin=None
 for i in range(1,len(data)):
  if bit(i-1,'bridge_spiss')==1 and bit(i,'bridge_spiss')==0:begin=i
  if bit(i-1,'bridge_spiss')==0 and bit(i,'bridge_spiss')==1 and begin is not None:
   windows.append((begin,i));begin=None
 assert windows,'No complete selected transactions'
 transactions=[];latencies=[]
 for window_index,(a,b) in enumerate(windows):
  # The receiver/parser pipeline can drain after raw select deasserts.
  # Bound ownership by the next select assertion, never by another transaction.
  drain_end=windows[window_index+1][0] if window_index+1<len(windows) else len(data)
  edges=rises('bridge_spiclk',a+1,b)
  assert len(edges)%4==0 and len(edges)>=16,('Incomplete byte phase',a,edges)
  pairs=[2*bit(i,'bridge_spimosi')+bit(i,'bridge_spimiso') for i in edges]
  wire=[sum(v<<(6-2*j) for j,v in enumerate(pairs[k:k+4])) for k in range(0,len(pairs),4)]
  source=rises(P+'rx_byte_done',a,b);delayed=rises(P+'rx_byte_done_r_2',a,drain_end)
  assert len(source)==len(delayed)==len(wire),('Byte event count differs',a)
  assert [word(i,'rx_byte',8) for i in source]==wire,('Source byte mismatch',a)
  assert [word(i,'rx_byte_2',8) for i in delayed]==wire,('Parser byte mismatch',a)
  latencies.extend(j-i for i,j in zip(source,delayed))
  address=int.from_bytes(bytes(wire[:4]),'big');write=bool(address&1);address&=0xfffffffc
  strobes=rises(P+('pmp_wr' if write else 'pmp_rd'),a,drain_end)
  assert len(strobes)==1,('Expected one parser strobe',a,write)
  assert word(strobes[0],'pmp_addr',32)==address,('Parser address mismatch',a)
  if write:
   assert len(wire)==8
   assert word(strobes[0],'pmp_wr_data_latch',32)==int.from_bytes(bytes(wire[4:]),'big')
  owner=[bit(edges[k*4+3],P+'spis_tx') for k in range(len(wire))]
  assert owner[:4]==[0]*4,('Host address ownership inconsistent',a)
  if not write:assert owner[4:]==[1]*(len(wire)-4),('FPGA return ownership inconsistent',a)
  transactions.append({'selectStartPosition':snapshots[a][0],'selectEndPosition':snapshots[b][0],
   'serialRisingEdges':len(edges),'wireBytesHex':bytes(wire).hex(),'address':f'0x{address:08x}',
   'operation':'write' if write else 'read','hostAddressBytes':4,'fpgaReturnBytes':0 if write else len(wire)-4,
   'wireReturnWordHex':None if write else bytes(wire[4:]).hex(),'parserStrobePosition':snapshots[strobes[0]][0],
   'parserStrobeAfterSelectPositions':max(0,strobes[0]-b),
   'sourceAndParserBytesMatchSampledPins':True})
 return {'state':'sampled-wire-receiver-parser-comparison-passed','rawCSVSHA256':digest(path),
  'knownExportSnapshots':len(snapshots),'excludedUnknownPositions':discarded,'configuredSampleDepth':4096,
  'completeTransactions':len(transactions),'sourceToDelayedDonePositionDeltas':dict(collections.Counter(latencies)),
  'transactions':transactions,'readTransactions':sum(t['operation']=='read' for t in transactions),
  'writeTransactions':sum(t['operation']=='write' for t in transactions),
  'limits':'Export coordinates are sample positions/display convention, not calibrated ns. Initial X and exporter boundary rows retained in raw CSV. Only complete visible transactions checked; delayed parser events may drain after raw select, bounded by next selected transaction. Sampled pins can miss short transitions; no electrical setup/hold, metastability, arbitrary protocol or full application qualification. Read return bytes are FPGA-driven, not host input payload. Unavailable binary phase probes are not used.'}
def main():
 p=argparse.ArgumentParser();p.add_argument('csv',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 assert not a.output.exists();result=review(a.csv);result['reviewerSHA256']=digest(Path(__file__));a.output.write_text(json.dumps(result,indent=2)+'\n')
 print(result['completeTransactions'],'transactions:',result['readTransactions'],'read,',result['writeTransactions'],'write; comparisons pass')
if __name__=='__main__':main()
