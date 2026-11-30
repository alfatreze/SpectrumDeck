#!/usr/bin/env python3
"""Hash-bind R19's unchanged candidate sources to their component proofs."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "research/companion/diagnostic-target"
R19_PREP = EV / "native-cpu-bank-grouped-r19-preparation.json"
R11_PREP = EV / "native-cpu-bank-grouped-r11-preparation.json"
R11_PROOF = EV / "native-cpu-bank-grouped-r11-proof.json"
R18_PREP = EV / "native-cpu-bank-grouped-r18-preparation.json"
R18_REVIEW = EV / "native-cpu-bank-grouped-r18-map-rejected.json"
FDC_PROOFS = [
    ROOT / "build/u765-seek-register-process-minimal-proof-standard-20261026/results.json",
    ROOT / "build/u765-seek-register-process-minimal-proof-protected-20261026/results.json",
]


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return sha_bytes(path.read_bytes())


def load(path):
    return json.loads(path.read_text())


def main():
    r19 = load(R19_PREP)
    r11 = load(R11_PREP)
    r11_proof = load(R11_PROOF)
    r18 = load(R18_PREP)
    r18_review = load(R18_REVIEW)
    candidate = Path(r19["candidate"])
    cpu = "src/fpga/core/T80/T80.vhd"
    fdc = "src/fpga/core/u765.sv"

    # Freeze integrity: all 224 sources, manifest, and delivered archive.
    assert r19["inputCount"] == 224
    assert len(r19["sourceSHA256"]) == 224
    assert all(sha(candidate / name) == digest for name, digest in r19["sourceSHA256"].items())
    assert sha(candidate / "build/quartus-input-manifest.json") == r19["sourceManifestSHA256"]
    assert sha(Path(r19["archive"])) == r19["archiveSHA256"]

    # CPU proof was generated from joint-r2's exact baseline and the same
    # checked-in transformation; the resulting R11 source is R19's T80 input.
    baseline = ROOT / "build/native-joint-r2-retrieved/src/fpga/core/T80"
    baseline_hash = {name + ".vhd": sha(baseline / (name + ".vhd"))
                     for name in ["T80_Pack", "T80_ALU", "T80_MCode", "T80_Reg", "T80", "T80pa"]}
    block_result = load(ROOT / "build/native-cpu-bank-grouped-r11-proof-retrieved/block/results.json")
    from prepare_t80_bank_reused_onehot_grouped import cpu_transform
    transformed_cpu = cpu_transform((baseline / "T80.vhd").read_text())
    r11_cpu_hash = r11["sourceSHA256"][cpu]
    assert sha_bytes(transformed_cpu.encode()) == r11_cpu_hash == r19["sourceSHA256"][cpu]
    assert block_result["baselineSHA256"] == baseline_hash
    assert r11_proof["state"] == "passed-grouped-priority-r11-paired-actual-T80"
    assert all(r11_proof["profiles"][name]["state"] == "passed"
               for name in ["block", "extended", "ports", "instruction", "interrupt"])
    assert r11_proof["profiles"]["negative-instruction"]["state"] == "failed"

    # FDC proof runs transformed the exact R13 baseline into R18. The proof
    # uses test-only module renames; reversing those two names restores the
    # exact RTL file carried by R19. Confirm both proof profiles independently.
    fdc_proof_rows = [load(path) for path in FDC_PROOFS]
    r18_fdc_hash = r18["sourceSHA256"][fdc]
    assert r18_fdc_hash == r19["sourceSHA256"][fdc]
    assert r18_review["state"] == "rejected-no-fit"
    fdc_proof_binding = []
    for path, row in zip(FDC_PROOFS, fdc_proof_rows):
        generated = path.parent / "u765_byte_predicate.sv"
        proof_hash = row["generatedSHA256"]["u765_byte_predicate.sv"]
        assert sha(generated) == proof_hash
        source = generated.read_text()
        restored = re.sub(r"\bu765_byte_predicate_dpram\b", "u765_dpram", source)
        restored = re.sub(r"\bmodule u765_byte_predicate\b", "module u765", restored)
        # The paired fixture names one procedural block for hierarchical
        # observation; remove only this test-harness label when restoring RTL.
        assert restored.count("always @(posedge clk_sys) begin : fdc_test") == 1
        restored = restored.replace("always @(posedge clk_sys) begin : fdc_test",
                                    "always @(posedge clk_sys) begin")
        assert sha_bytes(restored.encode()) == r19["sourceSHA256"][fdc]
        assert row["state"] == "passed-native-controller-media-fixture"
        fdc_proof_binding.append({
            "results": str(path.relative_to(ROOT)),
            "resultsSHA256": sha(path),
            "generatedRTL": str(generated.relative_to(ROOT)),
            "generatedRTL_SHA256": proof_hash,
            "reversibleTestRenameMatchesR19": True,
            "productionParameters": row["productionParameters"],
            "protectedProfile": row["protectedProfile"],
        })

    result = {
        "state": "passed-exact-source-component-lineage",
        "auditScriptSHA256": sha(Path(__file__)),
        "preservedAuditInvestigation": [
            "Initial check used an incorrect extra T80 path component and stopped before writing a result; corrected to the verified joint-r2 source directory.",
            "Initial profile assertion treated the intentional wrong-bank negative test's expected failure as a proof failure; corrected to require five positive profiles plus the expected negative assertion.",
            "Initial U765 normalization did not remove the single test-only fdc_test procedural label; restored that label and the two module names, then confirmed exact byte equality. Candidate RTL was never changed.",
        ],
        "candidate": str(candidate),
        "candidateArchiveSHA256": r19["archiveSHA256"],
        "candidateManifestSHA256": r19["sourceManifestSHA256"],
        "verifiedSourceCount": 224,
        "changedInputs": r19["changedInputs"],
        "cpu": {
            "R19SourceSHA256": r19["sourceSHA256"][cpu],
            "R11SourceSHA256": r11_cpu_hash,
            "jointR2BaselineSourceSHA256": baseline_hash["T80.vhd"],
            "proofTransformReproducesCandidateSource": True,
            "proofSHA256": sha(R11_PROOF),
            "proofProfiles": list(r11_proof["profiles"]),
        },
        "fdc": {
            "R19SourceSHA256": r19["sourceSHA256"][fdc],
            "R18SourceSHA256": r18_fdc_hash,
            "proofs": fdc_proof_binding,
        },
        "limits": "These are independent component-level differential proofs with exact source lineage. They are not an integrated R19 CPU+FDC functional simulation, and do not predict combined timing, prove unknown-state behavior, or qualify device/physical timing.",
    }
    out = EV / "native-cpu-bank-grouped-r19-provenance-audit.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"state": result["state"], "candidateArchiveSHA256": result["candidateArchiveSHA256"],
                      "changedInputs": result["changedInputs"], "output": str(out)}, indent=2))


if __name__ == "__main__":
    main()
