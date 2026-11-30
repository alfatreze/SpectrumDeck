#!/usr/bin/env python3
"""Package an assembled, reviewed measurement build; never install or program."""
import argparse,hashlib,json,shutil,sys,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();raw=a.raw.resolve();out=a.output.resolve()
 assert not out.exists()
 review=json.loads((raw/'assembly-review.json').read_text());assert review['state']=='authorized-measurement-image-with-documented-limitations'
 status=json.loads((raw/'stage-asm/status.json').read_text());assert status['state']=='completed'
 for n,h in status['reportSHA256'].items():assert sha(raw/n)==h,n
 for n,h in json.loads((raw/'inputs.json').read_text()).items():assert sha(raw/'project'/n)==h,n
 sof=raw/'project/output_files/diagnostic.sof';rbf=raw/'project/output_files/diagnostic.rbf';assert sof.is_file() and rbf.is_file()
 out.mkdir();shutil.copyfile(sof,out/'diagnostic.sof')
 stp=ET.parse(raw/'project/diagnostic/spi_capture.stp');stp.getroot().set('sof_file','diagnostic.sof');stp.write(out/'spi_capture.stp',encoding='UTF-8',xml_declaration=True)
 shutil.copyfile(ROOT/'tools/capture_diagnostic_signaltap.tcl',out/'capture.tcl')
 for sld in (raw/'project/output_files').glob('*.sld'):shutil.copyfile(sld,out/sld.name)
 parent=json.loads((ROOT/'research/companion/diagnostic-target/project-export-v12-results.json').read_text())
 for n,h in parent['exportSHA256'].items():
  if n.startswith('sd-skeleton/'):
   assert sha(ROOT/'build/diagnostic-export-v12'/n)==h,n
 sd=out/'sd';shutil.copytree(ROOT/'build/diagnostic-export-v12/sd-skeleton',sd)
 (sd/'NOT_DEPLOYABLE.json').unlink()
 core=sd/'Cores/SpectrumDeck.Diagnostic';meta=json.loads((core/'core.json').read_text());meta['core']['metadata'].update(version='0.1.0-signaltap.v13',date_release='2026-10-15',description='SignalTap SPI measurement build; not timing-qualified')
 meta['core']['framework']['dock']['supported']=False
 meta['core']['metadata']['platform_ids']=['spectrumdeck']
 platform=sd/'Platforms/spectrumdeck.json';platform.parent.mkdir(parents=True,exist_ok=True)
 platform.write_text(json.dumps({'platform':{'category':'Tools','name':'SpectrumDeck Diagnostic','year':2026,'manufacturer':'SpectrumDeck'}},indent=2)+'\n')
 (core/'core.json').write_text(json.dumps(meta,indent=2)+'\n')
 reverse=bytes(int(f'{v:08b}'[::-1],2) for v in range(256));assert reverse[1]==128 and reverse[0x96]==0x69
 data=rbf.read_bytes();flipped=data.translate(reverse);assert flipped.translate(reverse)==data
 (core/'bitstream.rbf_r').write_bytes(flipped)
 sys.path.insert(0,str(ROOT/'tools'))
 from test_catalog_reader import synthetic
 from catalog import decode_catalog
 catalog=synthetic(1);decoded=decode_catalog(catalog);assert decoded['games'][0]['title']=='Café 00000'
 assets=sd/'Assets/spectrumdeck/SpectrumDeck.Diagnostic';assets.mkdir(parents=True,exist_ok=True);(assets/'catalog.bin').write_bytes(catalog)
 (assets/'README.txt').write_text('Synthetic one-entry diagnostic catalog. Games/0.tap is a reference only; no game media is supplied or launched.\n')
 notice={'state':'measurement-only-not-production-timing-qualified','purpose':'JTAG/SignalTap APF receiver observation; not Spectrum gameplay','limitations':review,'catalog':'Synthetic one-entry catalog for transfer exercise; referenced Games/0.tap is not supplied or launched.','no_install_or_program_performed':True}
 (sd/'MEASUREMENT_ONLY.json').write_text(json.dumps(notice,indent=2)+'\n');(out/'MEASUREMENT_ONLY.json').write_text(json.dumps(notice,indent=2)+'\n')
 for name in ['DIAGNOSTIC_SIGNALTAP_BUILD.md','DIAGNOSTIC_SPI_HOST_REQUIREMENTS.md','SPI_CAPTURE_ANALYZER.md']:
  shutil.copyfile(ROOT/'docs'/name,out/name)
 reports=out/'reports';reports.mkdir()
 shutil.copyfile(ROOT/'research/companion/diagnostic-target/signaltap-v13-probe-connections.json',reports/'probe-connections.json')
 for name in ['map-review.json','assembly-review.json']:
  shutil.copyfile(raw/name,reports/name)
 for folder in ['fitted-review','fitted-atoms','fitted-clock-review']:
  if (raw/folder).exists():shutil.copytree(raw/folder,reports/folder)
 for stage in ['map','fit','timing','asm']:
  shutil.copytree(raw/('stage-'+stage),reports/('stage-'+stage))
 (out/'README.txt').write_text('SpectrumDeck V13 SignalTap measurement kit\n\nNot production timing-qualified. No programming or card installation was performed.\nRead DIAGNOSTIC_SIGNALTAP_BUILD.md and MEASUREMENT_ONLY.json before hardware use.\nTwo rx_latch_idx binary probes are unavailable/tied low; see reports/probe-connections.json.\nThe .sof and .stp are a matched pair. Configure the USB-Blaster and identify the Primary Core Cyclone V explicitly.\nThe sd/ folder is an isolated diagnostic package with a synthetic catalog; it does not contain Spectrum gameplay.\nSelect the matching SpectrumDeck.Diagnostic JSON/profile before loading this SOF; do not inherit another core data-slot configuration.\nFor a retry capture, press B to cancel, wait for the operation to drain, arm SignalTap, then press A to retry.\nUse the Linux Quartus VM and USB passthrough for your cable. Current hardware connection has not been verified.\nAcquisition-only command after the matching image is loaded:\nquartus_stp -t capture.tcl \'EXACT HARDWARE NAME\' \'EXACT DEVICE NAME\' NEW_CAPTURE_DIRECTORY\nThis command does not program the device. Preserve exported CSV/VCD and the saved session.\n')
 manifest={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
 record={'state':'assembled-measurement-kit-not-installed','filesSHA256':manifest,'assemblerStatusSHA256':sha(raw/'stage-asm/status.json'),'assemblyReviewSHA256':sha(raw/'assembly-review.json'),'rawRbfSHA256':sha(rbf),'portableSTPChange':'Only SOF relative path metadata changed; trigger/data/acquisition configuration preserved.','syntheticCatalogBytes':len(catalog),'toolSHA256':sha(Path(__file__)),'limits':'No physical capture, programming/deployment or production timing acceptance. See measurement-only report.'}
 (out/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
 archive=out.with_suffix('.zip');assert not archive.exists()
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
  for f in out.rglob('*'):
   if f.is_file():z.write(f,str(f.relative_to(out)))
 record.update(archiveSHA256=sha(archive),archive=str(archive))
 (ROOT/'research/companion/diagnostic-target/signaltap-v13-package.json').write_text(json.dumps(record,indent=2)+'\n')
 print('Packaged measurement kit:',archive)
if __name__=='__main__':main()
