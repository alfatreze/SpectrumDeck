#!/usr/bin/env python3
"""Bind source DDIO wiring to V11 mapped edge registers and related clocks."""
import argparse
import json
import re
from pathlib import Path
from review_diagnostic_pad_powerup_map import sha, clock_map

ROOT = Path(__file__).resolve().parents[1]


def review(negative=False):
    raw = ROOT / 'build/diagnostic-map-v11-retrieved'
    inputs = json.loads((raw/'inputs.json').read_text())
    for name, digest in inputs.items():
        assert sha(raw/'project'/name) == digest, name
    status = json.loads((raw/'clock-review/status.json').read_text())
    for name, digest in status['reportSHA256'].items():
        assert sha(raw/name) == digest, name
    source = ROOT/'src/fpga/apf/apf_top.v'
    configured = raw/'project/diagnostic/configured_top.v'
    text = configured.read_text()
    original_text = source.read_text()
    wanted = {
      'isco': {'oe':"1'b1",'datain_h':'video_rgb[23:12]','datain_l':'video_rgb[11:0]','outclock':'video_rgb_clock','padio':'scal_ddio_12'},
      'iscc': {'oe':"1'b1",'datain_h':'{video_vs,video_hs,video_de,video_skip}','datain_l':'{video_vs,video_hs,video_de,video_skip}','outclock':'video_rgb_clock','padio':'scal_ddio_ctrl'},
      'isclk': {'oe':"1'b1",'datain_h':"1'b1",'datain_l':"1'b0",'outclock':'video_rgb_clock_90','padio':'scal_clk'}}
    for instance, connections in wanted.items():
        matches = re.findall(r'mf_ddio_bidir_12\s+'+instance+r'\s*\((.*?)\);',text,re.S)
        assert len(matches)==1, instance
        original_matches = re.findall(r'mf_ddio_bidir_12\s+'+instance+r'\s*\((.*?)\);',original_text,re.S)
        assert len(original_matches)==1
        assert re.sub(r'\s+','',matches[0]) == re.sub(r'\s+','',original_matches[0])
        actual = {name: re.sub(r'\s+','',value) for name,value in re.findall(r'\.(\w+)\s*\((.*?)\)',matches[0])}
        assert actual == connections, (instance,actual)
    for assignment in ('assign scal_vid = scal_ddio_12;', 'assign scal_vs = scal_ddio_ctrl[3];', 'assign scal_hs = scal_ddio_ctrl[2];','assign scal_de = scal_ddio_ctrl[1];','assign scal_skip = scal_ddio_ctrl[0];'):
        assert assignment in text
    clocks = clock_map(raw/'clock-review/register-clock-sources.txt')
    base='ic|clocks|pixel|altera_pll_i|general[{}].gpll~PLL_OUTPUT_COUNTER|divclk'
    selected={name:clock for name,clock in clocks.items() if re.match(r'mf_ddio_bidir_12:(isco|iscc|isclk)\|',name)}
    assert len(selected)==34
    if negative:
        # Mutate only an in-memory clock inventory; source and reports stay intact.
        name=next(name for name in selected if ':isclk|' in name)
        selected[name]=base.format(0)
    rows=[]
    for instance,width,index in [('isco',12,0),('iscc',4,0),('isclk',1,1)]:
        found={}
        for name,clock in selected.items():
            if f':{instance}|' not in name: continue
            m=re.search(r'ddio_outa\[(\d+)\]~(DFFLO|DFFHI0)$',name)
            assert m,name
            assert clock==base.format(index), 'forwarded/data DDIO clock ownership mismatch'
            found[(int(m[1]),m[2])]=name
        assert set(found)=={(bit,edge) for bit in range(width) for edge in ('DFFLO','DFFHI0')}
        rows.append({'instance':instance,'usedOutputBits':width,'mappedEdgeRegisters':list(found.values()),'clock':base.format(index),'sourceConnections':wanted[instance]})
    clock_path=raw/'clock-review/clocks.rpt'
    table={}
    for line in clock_path.read_text().splitlines():
        fields=[s.strip() for s in line.split(';')[1:-1]]
        if fields and fields[0] in (base.format(0),base.format(1)):table[fields[0]]=fields
    a,b=(table[base.format(i)] for i in (0,1))
    assert a[2]==b[2]=='81.359' and a[4]=='0.000' and b[4]=='20.339'
    assert a[14]==b[14] and 'FRACTIONAL_PLL' in a[14]
    return {'state':'V11-source-and-mapped-DDIO-clock-boundary-qualified', 'groups':rows,
            'mappedClocks': [a,b], 'sourceSHA256':{str(source.relative_to(ROOT)):sha(source),str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
            'configuredTopSHA256':sha(configured),
            'registerClockReportSHA256':sha(raw/'clock-review/register-clock-sources.txt'),'clockReportSHA256':sha(clock_path),
            'limits':'Source port binding and34mapped edge-register clock ownership only; no fitted atom-to-pad connectivity, pin skew, generated output-clock constraint, receiver setup/hold/board limits, phase accuracy or hardware qualification. No SDC/IP/source change.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wrong-forwarded-clock-negative',action='store_true')
    args=parser.parse_args()
    if args.wrong_forwarded_clock_negative:
        try: review(True)
        except AssertionError as e:
            assert str(e)=='forwarded/data DDIO clock ownership mismatch',str(e)
            result={'state':'expected-wrong-forwarded-clock-rejection','error':str(e),'toolSHA256':sha(Path(__file__))}
        else: raise AssertionError('Wrong forwarded clock escaped reviewer')
        suffix='-negative'
    else:
        result=review();suffix=''
    (ROOT/f'research/companion/diagnostic-target/ddio-boundary-v11{suffix}-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['state'])


if __name__=='__main__':main()
