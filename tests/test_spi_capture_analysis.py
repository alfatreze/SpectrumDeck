#!/usr/bin/env python3
"""Independent trace goldens for capture analysis; no Pocket measurements."""
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('capture',ROOT/'tools/analyze_spi_capture.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

META={'pocket_model':'SYNTHETIC','os_version':'SYNTHETIC','core_bitstream_sha256':'0'*64,
      'acquisition_method':'synthetic event snapshots','thresholds':'ideal digital','probe_loading':'none, synthetic',
      'timestamp_error_ns':'1','host_receive_windows_ns':[{'start':'10','end':'180'}]}

def fixture():
    events={0:{},10:{'spiss':0},220:{'spiss':1},230:{}}
    for i,t in enumerate(range(20,180,20)):
        events[t]={'spiclk':1};events[t+10]={'spiclk':0}
        events[t-5]={'spimosi':(i+1)%2,'spimiso':(i+1)%2}
    events[175]={'spimosi':1,'spimiso':1}
    # Faster, externally annotated FPGA return clock. It must be excluded.
    for t in range(185,206,4):
        events[t]={'spiclk':1};events[t+2]={'spiclk':0}
    state={'spiss':1,'spiclk':0,'spimosi':0,'spimiso':0};rows=[]
    for t,delta in sorted(events.items()):
        state.update(delta);rows.append([str(t),*[str(state[n]) for n in module.SIGNALS]])
    return rows

class CaptureTests(unittest.TestCase):
    def run_trace(self,rows=None,meta=None):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'trace.csv'
            with p.open('w',newline='') as stream:
                writer=csv.writer(stream);writer.writerow(['time_ns',*module.SIGNALS]);writer.writerows(fixture() if rows is None else rows)
            return module.analyze(p,META if meta is None else meta)

    def test_golden_and_direction(self):
        r=self.run_trace()
        self.assertEqual((r['hostReceiveRisingEdges'],r['inferredBytePublications']),(8,2))
        for name,value,count in [('clockHigh','10',8),('clockLow','10',7),('risingSpacing','20',7),('bytePublicationSpacing','80',1)]:
            s=r['observedIntervals'][name]
            self.assertEqual((s['minimumNs'],s['maximumNs'],s['count']),(value,value,count))
        self.assertEqual(r['observedIntervals']['clockHigh']['minimumMinusTimestampErrorNs'],'8')
        for name in ('spimosi','spimiso'):
            self.assertEqual(r['observedDataStability'][name]['setup']['minimumNs'],'5')
            self.assertEqual(r['observedDataStability'][name]['hold']['minimumNs'],'15')
        self.assertEqual(r['observedIntervals']['lastRiseToSelect']['count'],0)

    def test_window_does_not_reset_byte_phase(self):
        meta={**META,'host_receive_windows_ns':[{'start':'40','end':'180'}]}
        r=self.run_trace(meta=meta)
        self.assertEqual((r['hostReceiveRisingEdges'],r['inferredBytePublications']),(7,2))
        self.assertEqual(r['observedIntervals']['bytePublicationSpacing']['minimumNs'],'80')

    def test_simultaneous_data_change_is_zero_margin(self):
        rows=fixture()
        for row in rows:
            if row[0]=='15':row[3:]=['0','0']
        r=self.run_trace(rows)
        for name in ('spimosi','spimiso'):
            self.assertEqual(r['observedDataStability'][name]['setup']['minimumNs'],'0')
            self.assertEqual(r['observedDataStability'][name]['hold']['minimumNs'],'0')

    def test_unseen_transition_is_censored(self):
        rows=fixture()
        for row in rows:row[3:]=['0','0']
        r=self.run_trace(rows)
        s=r['observedDataStability']['spimosi']
        self.assertEqual(s['setup']['count'],0);self.assertEqual(s['hold']['count'],0)
        self.assertEqual(s['setupCensored']['count'],8);self.assertEqual(s['holdCensored']['count'],8)
        self.assertEqual(s['setupCensored']['minimumNs'],'10')

    def test_invalid_acquisition_and_timestamps_rejected(self):
        for change in ({'timestamp_error_ns':'NaN'},{'pocket_model':''},{'host_receive_windows_ns':[]},
                       {'host_receive_windows_ns':[{'start':'0','end':'300'}]},
                       {'host_receive_windows_ns':[{'start':'10','end':'100'},{'start':'80','end':'180'}]}):
            with self.subTest(change=change),self.assertRaises((ValueError,KeyError)):
                self.run_trace(meta={**META,**change})
        rows=fixture()
        for bad in ([rows[0],rows[0],*rows[1:]],[[*rows[0][:1],'0',*rows[0][2:]],*rows[1:]],rows[:-2]):
            with self.assertRaises(ValueError):self.run_trace(bad)
        bad=fixture();bad[2][3]='x'
        with self.assertRaises(ValueError):self.run_trace(bad)

    def test_fractional_timestamps_and_error_floor(self):
        rows=fixture()
        for row in rows:row[0]=str(module.Decimal(row[0])+module.Decimal('0.125'))
        meta={**META,'timestamp_error_ns':'8','host_receive_windows_ns':[{'start':'10.125','end':'180.125'}]}
        r=self.run_trace(rows,meta)
        self.assertEqual(module.Decimal(r['observedIntervals']['clockHigh']['minimumNs']),module.Decimal('10'))
        self.assertEqual(module.Decimal(r['observedIntervals']['clockHigh']['minimumMinusTimestampErrorNs']),module.Decimal('0'))
        rows[1][0]='NaN'
        with self.assertRaises(ValueError):self.run_trace(rows,meta)

    def test_select_clock_ambiguity_rejected(self):
        rows=fixture()
        next(r for r in rows if r[0]=='10')[2]='1'
        with self.assertRaisesRegex(ValueError,'ambiguous'):self.run_trace(rows)

if __name__=='__main__':unittest.main()
