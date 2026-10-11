"""Read report_timing results without losing violated Slack table labels."""
import re


def timing_result(text):
    match = re.search(r'Report Timing:\s*Found\s+(\d+)\s+.*?paths\s*\((\d+) violated\)\.\s*Worst case slack is\s*(-?\d+(?:\.\d+)?)',
                      text, flags=re.IGNORECASE)
    if match:
        return {'paths': int(match[1]), 'violatedPaths': int(match[2]),
                'minimumSlackNs': float(match[3])}
    if 'Nothing to report.' in text:
        return {'paths': 0, 'violatedPaths': 0, 'minimumSlackNs': None}
    raise ValueError('Unrecognized report_timing summary; inspect report instead of assuming a pass')
