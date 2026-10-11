import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from quartus_reports import timing_result


class TimingReportTests(unittest.TestCase):
    def test_violated_label_does_not_hide_negative_slack(self):
        text = ('Report Timing: Found 20 setup paths (20 violated).  Worst case slack is -0.892\n'
                '; Slack (VIOLATED) ; -0.892 ;\n')
        self.assertEqual(timing_result(text), {'paths': 20, 'violatedPaths': 20, 'minimumSlackNs': -0.892})

    def test_positive_and_empty_are_distinct(self):
        self.assertEqual(timing_result('Report Timing: Found 3 hold paths (0 violated).  Worst case slack is 0.109')['minimumSlackNs'], 0.109)
        self.assertIsNone(timing_result('Nothing to report.')['minimumSlackNs'])

    def test_unknown_format_fails_closed(self):
        with self.assertRaises(ValueError):
            timing_result('; Slack ; 5.0 ;')


if __name__ == '__main__':
    unittest.main()
