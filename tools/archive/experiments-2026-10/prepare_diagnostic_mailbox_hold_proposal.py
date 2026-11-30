#!/usr/bin/env python3
"""Isolate hold-only bundle treatment supported by the held-through-ack proof."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target';parent=evidence/'mailbox-proposal-preparation.json';prior=json.loads(parent.read_text())
 source=ROOT/'build/diagnostic-mailbox-proposal/audit-mailboxes.tcl';assert sha(source)==prior['scriptSHA256']
 proof=evidence/'diagnostic-mailbox-age-test-results.json';age=json.loads(proof.read_text());assert age['state']=='passed'
 assert 'HOLD checks=297' in age['result'] and 'minimum_margin_ns=1.999000' in age['result']
 cdc=ROOT/'src/fpga/core/cdc_mailbox.sv';assert sha(cdc)==age['sourceSHA256']['src/fpga/core/cdc_mailbox.sv']
 assert sha(cdc)==sha(ROOT/'build/diagnostic-export-v8/project/core/cdc_mailbox.sv')
 text=source.read_text();old='set_min_delay 0.000 -from $held -to $capture';assert text.count(old)==10
 text=text.replace(old,'# Data held through consumption and returned ack; setup max remains checked.\nset_false_path -hold -from $held -to $capture')
 text=text.replace('../mailbox-proposal','../mailbox-proposal-v2')
 out=ROOT/'build/diagnostic-mailbox-hold-proposal';out.mkdir(exist_ok=False);script=out/'audit-mailboxes-v2.tcl';script.write_text(text)
 record={**prior,'state':'prepared-held-through-ack-hold-only-proposal-not-adopted','scriptSHA256':sha(script),'parentEvidenceSHA256':sha(parent),'holdProofEvidenceSHA256':sha(proof),'bundleHoldOnlyFalsePaths':10,
 'sourceSHA256':{'tools/prepare_diagnostic_mailbox_hold_proposal.py':sha(Path(__file__))},
 'limits':'Exact held bundle hold-only treatment, not a bundle setup falsepath. Four-period clock-aware maxima remain active. Requires physical latency/setup margins, destination consume/ack/sync-stage timing and joint reset lifetime before adoption. No CPU/reset/PLL/I/O exclusions.'}
 (evidence/'mailbox-proposal-v2-preparation.json').write_text(json.dumps(record,indent=2)+'\n');print('PreparedV2: retain10setupmaxima/20control first-stage scopes; only10held-bundle hold checks treated separately')
if __name__=='__main__':main()
