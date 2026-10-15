#!/usr/bin/env python3
"""Isolated 256-byte native callback cost probe; preserves all older profiles."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    runner = ROOT / 'tools/test_companion_c_cpu_chain.py'
    probe = ROOT / 'tests/firmware_diagnostic_transport_probe.c'
    assert sha(runner) == '8717ec597308523392496ee52e36a5268c7f4d0da3ba6837caeef73f425895bb'
    assert sha(probe) == '774afb8d000b78573ed21a0909238c2abdae16c5807756b0da5ad643c2de8282'
    out = ROOT / 'build/diagnostic-max-copy-native'
    out.mkdir(exist_ok=False)
    base_evidence = ROOT / 'research/companion/catalog-reader/bus-chain-results.json'
    prior = json.loads(base_evidence.read_text())
    assert prior['state'] == 'passed'
    base = ROOT / 'build/companion-bus-chain-test'
    for name, digest in prior['generatedSHA256'].items():
        assert sha(base / name) == digest, name
    c = probe.read_text().replace('transfer(128,65)', 'transfer(128,256)').replace('i<65;', 'i<256;')
    old = 'result=sd_catalog_transport_poll(&transport,offset,output,n);'
    assert c.count(old) == 1
    c = c.replace(old, '(*(volatile uint32_t *)0x60000008u)=1;' + old + '(*(volatile uint32_t *)0x60000008u)=0;')
    generated_c = out / 'max-copy-probe.c'
    generated_c.write_text(c)
    text = runner.read_text()
    call = " subprocess.run(['python3','tools/test_companion_bus_chain.py'],cwd=ROOT,capture_output=True,text=True,check=True)"
    assert text.count(call) == 1
    text = text.replace(call, ' # Base APF fixture was hash-verified by the parent; no rerun or overwrite.')
    text = text.replace("else 'build/companion-c-cpu-chain-test');out.mkdir", "else 'build/diagnostic-max-copy-native');out.mkdir")
    text = text.replace("c_sources=['tests/firmware_diagnostic_transport_probe.c'", 'c_sources=[' + repr(str(generated_c)))
    text = text.replace('    integer cycles=0,host_commands=0;', '    integer poll_start=0,max_poll=0;\n    integer cycles=0,host_commands=0;', 1)
    text = text.replace('     if(cpu_trap)', "     if(cpu_valid && cpu_ready && cpu_address==32'h60000008 && |cpu_strobes)begin if(cpu_data[0])poll_start<=cycles;else if(cycles-poll_start>max_poll)max_poll<=cycles-poll_start;end\n     if(cpu_trap)", 1)
    text = text.replace('$display("PASS linked C/Pico/APF:', '$display("MAX_COPY bytes=256 max_poll_cycles=%0d",max_poll);$display("PASS linked C/Pico/APF:', 1)
    text = text.replace("else 'research/companion/catalog-reader/c-cpu-chain-results.json'", "else 'research/companion/diagnostic-target/max-copy-native-chain-results.json'")
    generated_runner = out / 'runner-at-run.py'
    generated_runner.write_text(text)
    # Execute with the original tools directory's import path and ROOT identity.
    bootstrap = "import runpy,sys;sys.path.insert(0,'tools');runner_path=sys.argv[1];sys.argv=[runner_path];exec(compile(open(runner_path).read(),runner_path,'exec'),{'__name__':'__main__','__file__':'tools/test_companion_c_cpu_chain.py'})"
    result = subprocess.run(['python3', '-c', bootstrap, str(generated_runner)], cwd=ROOT,
                            capture_output=True, text=True, timeout=180)
    (out / 'driver.log').write_text(result.stdout + result.stderr)
    assert result.returncode == 0, result.stdout + result.stderr
    m = re.search(r'MAX_COPY bytes=256 max_poll_cycles=(\d+)', result.stdout)
    assert m
    cycles = int(m[1])
    record = {'state': 'passed-native-256-byte-private-copy-cost-probe', 'maximumObservedPollCycles': cycles,
              'millisecondsOnlyAtActual7MHz': cycles / 7000,
              'baseRunnerSHA256': sha(runner), 'baseProbeSHA256': sha(probe),
              'baseFixtureEvidenceSHA256': sha(base_evidence),
              'generatedSHA256': {p.name: sha(p) for p in [generated_c, generated_runner, out / 'driver.log']},
              'toolSHA256': sha(Path(__file__)),
              'limits': 'Finite native linked C/Pico/APF transfer/cancel/seeded-string profile. Instrumented callback polling cost, not full application/input/title/CRC worst-case or physical frequency/CDC/device guarantee.'}
    (ROOT / 'research/companion/diagnostic-target/max-copy-native-results.json').write_text(json.dumps(record, indent=2) + '\n')
    print(result.stdout.strip())


if __name__ == '__main__':
    main()
