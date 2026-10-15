#!/usr/bin/env python3
"""Verify pinned official sources; record the reviewed SPI contract's limits."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    raw = ROOT/'build/official-spi-contract-review'
    downloads=json.loads((raw/'downloads.json').read_text())
    for d in downloads:
        assert sha(raw/d['file']) == d['sha256'],d['file']
    repositories=[]
    for repo in ('core-template','core-example-basicassets','core-example-interact'):
        revision=json.loads((raw/repo/'commit.json').read_text())['sha']
        comparisons={}
        for name in ('io_bridge_peripheral.v','common.v','apf_constraints.sdc'):
            official=raw/repo/'apf'/name
            local=ROOT/'src/fpga/apf'/name
            assert official.read_text() == local.read_text(), (repo,name)
            comparisons[name]={'officialSHA256':sha(official),'localSHA256':sha(local),
                               'equalAfterUniversalNewlineDecode':True}
            metadata=next(d for d in downloads if d['file']==str(official.relative_to(raw)))
            assert '/'+revision+'/' in metadata['url']
        core=(raw/repo/'core/core_constraints.sdc').read_text()
        assert 'set_clock_groups -asynchronous' in core
        assert '-group { bridge_spiclk }' in core and '-group { clk_74a }' in core
        # SDRAM I/O delay and multicycle commands in basicassets concern dram,
        # not evidence of a bridge SPI pin timing specification.
        sdc_lines=[s.strip() for s in core.splitlines() if s.strip() and not s.lstrip().startswith('#')]
        repositories.append({'repository':'open-fpga/'+repo,'revision':revision,
                             'comparisons':comparisons,'coreConstraintsSHA256':sha(raw/repo/'core/core_constraints.sdc'),
                             'templateSeparatesSPIAndBridgeGroups':True,'coreConstraintLines':sdc_lines})
    bridge=(raw/'core-template/apf/io_bridge_peripheral.v').read_text()
    assert 'every 88 cycles @ 74.25mhz' in bridge
    documentation=(raw/'bus-communication.html').read_text()
    assert 'few megabytes per second' in documentation
    assert 'up until the next read strobe' in documentation
    evidence=ROOT/'research/companion/diagnostic-target'
    result={'state':'verified-official-source-classification-host-electrical-bounds-not-established',
            'downloads':downloads,'repositories':repositories,
            'reviewFindings':[
                'The reviewed template and examples separate SPI and bridge clock groups; their broad group treatment is not adopted.',
                'The three local APF files match each reviewed official source after newline decoding; raw hashes remain distinct where line endings differ.',
                'The source comment gives aggregate 88-cycle word service timing, not minimum intraframe SPI pulse widths or source-byte hold.',
                'The reviewed bus documentation abstracts the physical adapter and documents buffered read completion, not the required SPI pin-level limits.',
                'No numerical host minimum SPI pulse/byte-hold contract was established by this bounded source review. This is not a claim that none exists elsewhere.'
            ],
            'remainingRequirements':['host SPI high/low and byte-spacing bounds','MOSI/MISO setup and hold at receive pins','select assertion/deassertion and turnaround/OE timing','physical internal control/data differential delay and synchronizer reliability'],
            'fetchToolSHA256':sha(raw/'fetch.py'),'reviewToolSHA256':sha(Path(__file__)),
            'fetchRecovery':{'failureRecordSHA256':sha(raw/'fetch-urllib-failure.json'),'initialToolSHA256':sha(raw/'fetch-urllib-attempt.py'),'action':'System curl with normal TLS verification; no certificate-check bypass.'},
            'limits':'Three commit-pinned official repos and one current official docs page reviewed. No manufacturer guarantee, physical measurement, SDC adoption, fit, assembly or deployment. No third-party cadence figure promoted to official SPI timing.'}
    (evidence/'official-spi-contract-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Verified 16 downloads, 3 pinned repos and 9 normalized local/APF comparisons; no numerical host pulse contract established.')

if __name__ == '__main__':
    main()
