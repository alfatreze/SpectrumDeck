#!/usr/bin/env python3
"""Version physical inventory with isolated DDIO QIP and linked diagnostic config."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 base=ROOT/'research/companion/diagnostic-target/physical-source-manifest-v1.json';record=json.loads(base.read_text())
 for group in record['groups'].values():
  for n,h in group.items():assert sha(ROOT/n)==h,'V1 input drift '+n
 groups={g:dict(v) for g,v in record['groups'].items()}
 old='src/fpga/apf/mf_ddio_bidir_12.qip';new='src/fpga/diagnostic/ip/ddio/mf_ddio_bidir_12.qip'
 rtl_old='src/fpga/apf/mf_ddio_bidir_12.v';rtl_new='src/fpga/diagnostic/ip/ddio/mf_ddio_bidir_12.v'
 assert sha(ROOT/rtl_old)==sha(ROOT/rtl_new),'DDIO RTL changed'
 groups['apfMemoryIP'].pop(old);groups['apfMemoryIP'][new]=sha(ROOT/new)
 groups['synthesisRTL'].pop(rtl_old);groups['synthesisRTL'][rtl_new]=sha(ROOT/rtl_new)
 ep=ROOT/'research/companion/diagnostic-target/diagnostic-firmware-build-results.json';firm=json.loads(ep.read_text())
 for n,h in firm['sourceSHA256'].items():assert sha(ROOT/n)==h,'Firmware source drift '+n
 groups['configuredDiagnosticFirmware']={**firm['sourceSHA256'],'configs/diagnostic-target.json':sha(ROOT/'configs/diagnostic-target.json')}
 groups['isolatedIpAndManifestReview']={n:sha(ROOT/n) for n in ['tools/prepare_diagnostic_ddio_ip.py','tools/prepare_companion_configured_manifest.py']}
 refs=[r for r in record['resolvedQipReferences'] if r['qip']!=old]+[{'qip':new,'target':rtl_new,'sha256':sha(ROOT/rtl_new)}]
 record.update(state='configured-firmware-linked-source-references-resolved-constraints-physical-pending',groups=groups,
 resolvedQipReferences=refs,unresolvedQipReferences=[],baseManifestSHA256=sha(base),
 ddioReviewSHA256=sha(ROOT/'research/companion/diagnostic-target/ddio-source-review.json'),firmwareBuildEvidenceSHA256=sha(ep),
 configuration={'default':'generic wrapper remains disabled; generated configured wrapper explicitly binds diagnostic profile','values':firm['configuration'],'productionValuesAllocated':False},
 generatedFirmware=firm['generatedSHA256'],qualification='V2 preserves V1 and inherited QIP. Diagnostic source QIP omits only missing MISC_FILE reference; vendorRTL identical. Marker-free configured firmware linked. No QSF/SDC/map/fit/assembly/deployment.')
 record['gates']=record['gates'][3:]
 record['gates'].insert(0,'Reviewed APF diagnostic data/core/video/input JSON and package/project initializer exports under diagnostic/; no production allocation change')
 record['gates'].insert(1,'Initialization-failure/restart/full catalog/worstcase stack and frame cost qualification; finite native evidence is narrower')
 native=ROOT/'research/companion/diagnostic-target/diagnostic-entrypoint-results.json'
 if native.exists():
  proof=json.loads(native.read_text());assert proof['firmwareBuildEvidenceSHA256']==sha(ep)
  record['nativeEntrypointEvidenceSHA256']=sha(native);record['nativeEntrypointMeasurements']=proof['measurements']
 crc=ROOT/'research/companion/diagnostic-target/diagnostic-entrypoint-crc-results.json'
 if crc.exists():
  proof=json.loads(crc.read_text());assert proof['firmwareBuildEvidenceSHA256']==sha(ep)
  record['nativeCRCErrorEvidenceSHA256']=sha(crc);record['nativeCRCErrorMeasurements']=proof['measurements']
 dest=ROOT/'research/companion/diagnostic-target/physical-source-manifest-v2.json'
 if dest.exists():raise ValueError('Preserve existing versioned manifest')
 dest.write_text(json.dumps(record,indent=2)+'\n');print('Configured V2: explicit firmware, source-only DDIO QIP; project/constraints/physical gates remain')
if __name__=='__main__':main()
