#!/usr/bin/env python3
"""Bind diagnostic silence and inactive-pin source contracts to frozen V12."""
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path
from review_diagnostic_pad_powerup_map import clock_map
from review_io_coverage import coverage_ports, uncomment

ROOT=Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def connections(text,pattern):
    matches=re.findall(pattern,text,re.S)
    assert len(matches)==1
    return {k:re.sub(r'\s+','',v) for k,v in re.findall(r'\.(\w+)\s*\((.*?)\)',matches[0])}

def verify_bindings(actual,expected):
    assert actual==expected,'inactive pin binding mismatch'

def verify_audio_clock(actual,expected):
    assert actual==expected,'audio counter clock mismatch'

def main():
    raw=ROOT/'build/diagnostic-map-v12-retrieved'
    project=raw/'project'
    inputs=json.loads((raw/'inputs.json').read_text())
    for n,h in inputs.items():
        assert sha(project/n)==h,n
    for folder in ('analysis','clock-review'):
        status=json.loads((raw/folder/'status.json').read_text())
        assert status['state']=='completed'
        for n,h in status['reportSHA256'].items():
            assert sha(raw/n)==h,n
    evidence=ROOT/'research/companion/diagnostic-target'
    safe_path=project/'diagnostic/companion_diagnostic_safe_pins.sv'
    silence_path=project/'diagnostic/companion_diagnostic_silence.sv'
    safe_proof=evidence/'safe-pins-results.json'
    silence_proof=evidence/'clock-silence-interface-results.json'
    safe=json.loads(safe_proof.read_text());silence=json.loads(silence_proof.read_text())
    assert safe['state']=='passed' and safe['outputChecks']==65
    assert sha(safe_path)==safe['sourceSHA256']['src/fpga/diagnostic/companion_diagnostic_safe_pins.sv']
    assert sha(silence_path)==silence['sourceSHA256']['src/fpga/diagnostic/companion_diagnostic_silence.sv']
    top=uncomment((project/'diagnostic/companion_diagnostic_core_top.sv').read_text())
    wrapper=uncomment((project/'diagnostic/configured_top.v').read_text())
    body=uncomment((project/'diagnostic/companion_diagnostic_core_body.svh').read_text())
    declarations=re.findall(r'^(input|output|inout)\s+wire\s*(\[[^\]]+\])?\s*(\w+)',uncomment(safe_path.read_text()),re.M)
    expected={n:n for direction,width,n in declarations}
    outputs=[n for direction,width,n in declarations if direction!='input']
    assert len(outputs)==65
    binding=connections(top,r'companion_diagnostic_safe_pins\s+inactive\s*\((.*?)\);')
    verify_bindings(binding,expected)
    core=connections(wrapper,r'companion_diagnostic_core_top\s*#\(.*?\)\s+ic\s*\((.*?)\);')
    for name in outputs:
        assert core[name]==name,name
        assert not re.search(r'\b'+name+r'\b',body),'extra inactive-pin body reference: '+name
    audio={'audio_mclk':'scal_audmclk','audio_lrck':'scal_audlrck','audio_dac':'scal_auddac'}
    assert all(core[k]==v for k,v in audio.items())
    assert re.search(r'assign\s+audio_mclk\s*=\s*pixel\s*;',body)
    assert re.search(r'companion_diagnostic_silence\s+silence\(pixel,pr,audio_lrck,audio_dac\);',re.sub(r'\s+',' ',body))
    assert re.search(r"assign\s+audio_dac\s*=\s*1'b0\s*;",silence_path.read_text())
    clocks=clock_map(raw/'clock-review/register-clock-sources.txt')
    pixel='ic|clocks|pixel|altera_pll_i|general[0].gpll~PLL_OUTPUT_COUNTER|divclk'
    phase={n:c for n,c in clocks.items() if n.startswith('companion_diagnostic_core_top:ic|companion_diagnostic_silence:silence|phase[')}
    assert set(phase)=={f'companion_diagnostic_core_top:ic|companion_diagnostic_silence:silence|phase[{i}]' for i in range(8)}
    for c in phase.values():
        verify_audio_clock(c,pixel)
    prior_path=evidence/'io-inventory-v6-results.json'
    prior=json.loads(prior_path.read_text())
    ports=coverage_ports((raw/'analysis/coverage.rpt').read_text())
    actual={(d,n) for d,names in ports.items() for n in names}
    assert actual=={(r['direction'],r['port']) for r in prior['ports']}
    counts=Counter(r['classification'] for r in prior['ports'])
    assert any(r['port']=='scal_auddac' and r['classification']=='active-APF-audio' for r in prior['ports'])
    counts['active-APF-audio']-=1
    counts['static-source-constant-or-high-impedance']+=1
    assert sum(counts.values())==218
    # This is arithmetic on pre-fit model ratios and a nominal input frequency,
    # never a claim that these are the silicon PLL counters or observed frequency.
    clock_rows=[]
    for line in (raw/'clock-review/clocks.rpt').read_text().splitlines():
        f=[x.strip() for x in line.split(';')[1:-1]]
        if len(f)>9 and f[0] in (pixel,'ic|clocks|pixel|altera_pll_i|general[0].gpll~FRACTIONAL_PLL|vcoph[0]'):
            clock_rows.append(f)
    vco=next(f for f in clock_rows if 'FRACTIONAL_PLL' in f[0])
    output=next(f for f in clock_rows if f[0]==pixel)
    assert (vco[7],vco[8],output[7],output[8])==('512','4153','49','1')
    frequency=Fraction(74250000*4153,512*49)
    negatives=[]
    wrong=dict(binding);wrong['cram0_we_n']="1'b0"
    for label,fn,args in [('incorrect-inactive-write-enable-binding',verify_bindings,(wrong,expected)),
                           ('audio-clock-moved-to-CPU',verify_audio_clock,('supervisor-clock',pixel))]:
        try:
            fn(*args)
        except AssertionError as error:
            negatives.append({'case':label,'state':'expected-rejection','error':str(error)})
        else:
            raise AssertionError('negative audit accepted '+label)
    result={'state':'verified-V12-source-pin-bindings-and-mapped-audio-clock-not-physical',
            'frozenInputManifestSHA256':sha(raw/'inputs.json'),'safePinOutputBindings':len(outputs),
            'safePinPriorProofSHA256':sha(safe_proof),'silencePriorProofSHA256':sha(silence_proof),
            'mappedAudioCounterClocks':phase,'audioPortBindings':audio,
            'reclassifiedPort':{'port':'scal_auddac','direction':'output','from':'active-APF-audio','to':'static-source-constant-or-high-impedance','expression':"1'b0",'physicalTreatment':'Fitted fan-in/OE/pin-level confirmation still required; no exclusion emitted.'},
            'sourceClassificationCounts':dict(counts),'parentInventorySHA256':sha(prior_path),
            'nominalRatioArithmetic':{'referenceHz':74250000,'modeledMCLKHz':float(frequency),'modeledLRCKHz':float(frequency/256),'errorVersus12288000ppm':float((frequency/Fraction(12288000)-1)*1000000),'limits':'Requested reference and pre-fit ratio arithmetic only. Not observed frequency, realized PLL counter parameters or audio acceptance.'},
            'negativeChecks':negatives,'reviewToolSHA256':sha(Path(__file__)),
            'sourceSHA256':{n:h for n,h in inputs.items() if n in ['diagnostic/companion_diagnostic_core_top.sv','diagnostic/configured_top.v','diagnostic/companion_diagnostic_core_body.svh','diagnostic/companion_diagnostic_safe_pins.sv','diagnostic/companion_diagnostic_silence.sv']},
            'limits':'Source integration plus existing mapped register-clock ownership only; no fitted fan-in/OE/electrical/PLL frequency/phase/startup/device proof. Silence does not waive active MCLK/LRCK timing. No SDC/IP/source change or fit.'}
    (evidence/'audio-safe-pins-v12-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('65 inactive outputs source-bound; 8 audio FFs on pixel; DAC constant; 191 static/Z + 27 active delay-gap entries, no exclusions.')

if __name__=='__main__':
    main()
