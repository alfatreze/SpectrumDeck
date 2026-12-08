"""Drift-guard tests locking docs/specs/sd-catalog-contract.v1.json to core sources."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import catalog as c


class SdCatalogContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract_path = ROOT / 'docs/specs/sd-catalog-contract.v1.json'
        cls.contract = json.loads(cls.contract_path.read_text(encoding='utf-8'))
        cls.data_json = json.loads(
            (ROOT / 'dist/Cores/alfatreze.SpectrumDeck/data.json').read_text(encoding='utf-8')
        )
        cls.main_c = (ROOT / 'src/firmware/main.c').read_text(encoding='utf-8')
        cls.sd_shell_h = (ROOT / 'src/companion/sd_shell.h').read_text(encoding='utf-8')
        cls.sd_shell_c = (ROOT / 'src/companion/sd_shell.c').read_text(encoding='utf-8')
        cls.catalog_reader_h = (ROOT / 'src/companion/catalog_reader.h').read_text(encoding='utf-8')
        cls.catalog_reader_c = (ROOT / 'src/companion/catalog_reader.c').read_text(encoding='utf-8')
        cls.sd_font_art_c = (ROOT / 'src/companion/sd_font_art.c').read_text(encoding='utf-8')
        cls.sd_save_store_h = (ROOT / 'src/companion/sd_save_store.h').read_text(encoding='utf-8')
        cls.real_lib_py = (ROOT / 'tools/build_real_test_library.py').read_text(encoding='utf-8')

    def test_apf_data_slots_match_contract(self):
        slots_by_id = {s['id']: s for s in self.data_json['data']['data_slots']}
        layout = self.contract['sdLayout']
        core_dir = layout['coreAssetsDir']

        for entry in layout['writableBySync'] + layout['protectedNeverModify']:
            slot_id = entry['apfSlotId']
            self.assertIn(slot_id, slots_by_id, f'missing APF slot {slot_id}')
            slot = slots_by_id[slot_id]
            self.assertEqual(slot['filename'], entry['filename'])
            self.assertEqual(entry['path'], f"{core_dir}/{entry['filename']}")
            if entry.get('nonvolatile'):
                self.assertTrue(slot.get('nonvolatile'))
                self.assertEqual(slot['size_maximum'], entry['maxBytes'])

        # Launchable format slots and extensions must exist in data.json.
        for fmt in self.contract['formats']['launchableFromLibrary']:
            slot = slots_by_id[str(fmt['apfSlotId'])]
            for ext in fmt['extensions']:
                self.assertIn(ext, slot['extensions'])

    def test_firmware_path_limits_match_contract_and_compiler(self):
        m_root = re.search(r'k_root\[\]\s*=\s*"([^"]+)"', self.main_c)
        m_common = re.search(r'k_common\[\]\s*=\s*"([^"]+)"', self.main_c)
        m_cap = re.search(r'if\s*\(\s*i\s*\+\s*1u\s*>=\s*(\d+)u\s*\)\s*return\s*4;', self.main_c)
        self.assertIsNotNone(m_root)
        self.assertIsNotNone(m_common)
        self.assertIsNotNone(m_cap)

        root_prefix = m_root.group(1)
        common_prefix = m_common.group(1)
        full_max = int(m_cap.group(1)) - 1  # excludes trailing NUL

        paths = self.contract['paths']
        self.assertEqual(paths['firmwareFullPathMaxBytes'], full_max)

        common_form = paths['forms']['common-relative']
        self.assertEqual(common_form['prefixPrependedByFirmware'], common_prefix)
        self.assertEqual(common_form['prefixBytes'], len(common_prefix))
        self.assertEqual(common_form['maxRelPathBytes'], full_max - len(common_prefix))
        self.assertEqual(paths['universalSafeRelPathMaxBytes'], common_form['maxRelPathBytes'])

        root_form = paths['forms']['assets-root-prefixed']
        self.assertEqual(root_form['prefixPrependedByFirmware'], root_prefix)
        self.assertEqual(root_form['prefixBytes'], len(root_prefix))
        self.assertEqual(root_form['maxRelPathBytes'], full_max - len(root_prefix))

        # Verify tools/catalog.py enforces exact boundary lengths.
        ok_common = 'Games/' + 'a' * (common_form['maxRelPathBytes'] - len('Games/') - 4) + '.tzx'
        self.assertEqual(len(ok_common.encode('utf-8')), common_form['maxRelPathBytes'])
        self.assertEqual(c.relative_path(ok_common), ok_common)
        with self.assertRaises(ValueError):
            c.relative_path(ok_common + 'x')

        ok_root = 'common/Games/' + 'a' * (root_form['maxRelPathBytes'] - len('common/Games/') - 4) + '.tzx'
        self.assertEqual(len(ok_root.encode('utf-8')), root_form['maxRelPathBytes'])
        self.assertEqual(c.relative_path(ok_root), ok_root)
        with self.assertRaises(ValueError):
            c.relative_path(ok_root + 'x')

    def test_launchable_formats_and_models_match_core(self):
        formats = self.contract['formats']
        seen_ids = {}
        for item in formats['launchableFromLibrary']:
            name = item['name']
            fmt_id = item['formatId']
            seen_ids[name] = fmt_id
            self.assertEqual(c.FORMATS[name], fmt_id)
            enum_pat = rf'SD_FMT_{name.upper()}\s*=\s*{fmt_id}u'
            self.assertRegex(self.sd_shell_h, enum_pat)
            case_pat = (
                rf'case\s+SD_FMT_{name.upper()}:\s*slot\s*=\s*SD_SLOT_(?:TAPE|SNAPSHOT);\s*'
                rf'idx\s*=\s*{item["ioctlIndex"]}u;'
            )
            self.assertRegex(self.sd_shell_c, case_pat)

        for item in formats['indexSchemaOnlyNotLaunchable']:
            seen_ids[item['name']] = item['formatId']
            self.assertEqual(c.FORMATS[item['name']], item['formatId'])

        self.assertEqual(seen_ids, c.FORMATS)
        self.assertEqual(formats['models'], c.MODELS)

    def test_containers_and_save_store_constants_match_core(self):
        idx = self.contract['containers']['index']
        self.assertEqual(idx['acceptedMinors'], [0, 1, 2])
        self.assertEqual(idx['recommendedMinor'], 2)
        self.assertEqual(idx['headerBytes'], c.HEADER.size)
        self.assertEqual(idx['gameRecordMinStride'], c.GAME.size)
        self.assertEqual(idx['releaseRecordMinStride'], c.RELEASE.size)
        self.assertEqual(idx['navTrailer']['bytes'], c.NAV_HEADER.size)
        self.assertEqual(idx['navTrailer']['headerFlagBit'], c.FLAG_V11_NAV)
        self.assertEqual(idx['maxFileBytes'], c.MAX_BYTES)
        self.assertEqual(idx['maxGames'], c.MAX_GAMES)
        self.assertIn("{'S','D','E','K','I','D','X','1'}", self.catalog_reader_c)
        self.assertIn("{'N','A','V','1'}", self.catalog_reader_c)

        ctl = idx['ctlTrailer']
        self.assertEqual(ctl['magic'], 'CTL1')
        self.assertEqual(ctl['headerBytes'], c.CTL_HEADER.size)
        self.assertEqual(ctl['entryBytes'], c.CTL_ENTRY_BYTES)
        self.assertEqual(ctl['headerFlagBit'], c.FLAG_V12_CTL)
        self.assertEqual(ctl['requiredMinMinor'], 2)
        self.assertEqual(ctl['radialMaxSlots'] * (ctl['bindingBytes'] + ctl['radialLabelBytes']), 96)
        self.assertIn("{'C','T','L','1'}", self.catalog_reader_c)
        self.assertIn(f"c->ctl_stride<{ctl['entryBytes']}u", self.catalog_reader_c)
        self.assertIn(f"char name[{ctl['schemeNameBytes']}];", self.catalog_reader_h)
        self.assertIn(f"sd_ctl_bind bindings[{ctl['schemeButtons']}];", self.catalog_reader_h)
        self.assertIn(f"sd_ctl_scheme schemes[{ctl['maxSchemes']}];", self.catalog_reader_h)
        self.assertIn(f"sd_ctl_bind layer_binds[{ctl['layerBinds']}];", self.catalog_reader_h)
        self.assertIn(f"sd_ctl_macro_step macro[{ctl['macroMaxSteps']}];", self.catalog_reader_h)
        self.assertIn(f"sd_ctl_radial_slot radial[{ctl['radialMaxSlots']}];", self.catalog_reader_h)
        self.assertIn(f"char label[{ctl['radialLabelBytes']}];", self.catalog_reader_h)

        bind_enum = {
            'none': 'SD_BIND_NONE',
            'zx_key': 'SD_BIND_ZX_KEY',
            'kempston': 'SD_BIND_KEMPSTON',
            'layer': 'SD_BIND_LAYER',
            'radial': 'SD_BIND_RADIAL',
            'macro': 'SD_BIND_MACRO',
            'vkb': 'SD_BIND_VKB',
        }
        self.assertEqual(set(ctl['bindingKinds'].keys()), set(bind_enum.keys()))
        for key, sym in bind_enum.items():
            self.assertIn(f"{sym} = {ctl['bindingKinds'][key]}u", self.sd_save_store_h)

        preset_enum = {
            'kempston': 'SD_PRESET_KEMPSTON',
            'sinclair_1': 'SD_PRESET_SINCLAIR_1',
            'sinclair_2': 'SD_PRESET_SINCLAIR_2',
            'cursor': 'SD_PRESET_CURSOR',
            'qaop_space': 'SD_PRESET_QAOP_SPACE',
        }
        self.assertEqual(set(ctl['presetIds'].keys()), set(preset_enum.keys()))
        for key, sym in preset_enum.items():
            self.assertIn(f"{sym} = {ctl['presetIds'][key]}u", self.sd_save_store_h)
        self.assertIn(f"SD_SAVE_MAX_BUTTONS = {ctl['schemeButtons']}u", self.sd_save_store_h)

        art = self.contract['containers']['artwork']
        self.assertEqual(art['headerBytes'], c.ART_HEADER.size)
        self.assertEqual(art['variants']['v1.0']['tileStrideBytes'], c.TILE_V10_BYTES)
        self.assertEqual(art['variants']['v1.1']['tileStrideBytes'], c.TILE_V11_BYTES)
        self.assertIn('"SDEKART1"', self.sd_font_art_c)
        self.assertIn('(16u + 672u + 8320u)', self.sd_font_art_c)

        gid = self.contract['gameId']
        self.assertIn(f"SD_SAVE_VERSION = {gid['saveStoreVersion']}u", self.sd_save_store_h)
        self.assertIn(f"SD_SAVE_MAX_PROFILES = {gid['saveStoreMaxProfiles']}u", self.sd_save_store_h)
        self.assertIn(f"uint8_t game_id[{gid['byteLength']}];", self.sd_save_store_h)
        self.assertIn(gid['uuid5Namespace'], self.real_lib_py)

    def test_referenced_docs_exist(self):
        issue_path = ROOT / self.contract['knownMediaCaveats']['tzxPlayer']['trackedIssue']
        self.assertTrue(issue_path.is_file(), f'missing tracked issue {issue_path}')
        self.assertTrue((ROOT / 'docs/specs/SD_CATALOG_CONTRACT.md').is_file())


if __name__ == '__main__':
    unittest.main()
