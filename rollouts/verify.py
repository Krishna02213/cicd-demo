#!/usr/bin/env python3
"""Exercise the deployed versions through the public ALB and save measured results."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time

from control import bluegreen, canary, sample

results = []

def check(label, route, requests, expected_percent):
    for attempt in range(3):
        time.sleep(3)
        result = sample(route, requests)
        errors = sum(value for key, value in result['counts'].items() if key not in ('v1', 'v2'))
        observed = result['counts'].get('v2', 0)
        probability = expected_percent / 100
        tolerance = 5 * math.sqrt(requests * probability * (1 - probability))
        valid = errors == 0 and abs(observed - requests * probability) <= tolerance
        if valid:
            result.update(stage=label, expectedV2Percent=expected_percent, passed=True)
            results.append(result)
            print('PASS:', label, flush=True)
            return
        print('Waiting for route convergence:', label, 'attempt', attempt + 1, flush=True)
    raise RuntimeError(f'{label} failed: {result}')

if __name__ == '__main__':
    try:
        for percent, label in [(0, 'Canary baseline'), (10, 'Canary 10%'), (50, 'Canary 50%'),
                               (100, 'Canary promotion'), (0, 'Canary rollback'), (10, 'Canary final demo')]:
            canary(percent)
            check(label, 'canary', 300, percent)
        bluegreen('blue')
        check('Blue-green baseline', 'bluegreen', 100, 0)
        check('Green preview before promotion', 'bluegreen-preview', 100, 100)
        bluegreen('green')
        check('Blue-green promotion', 'bluegreen', 100, 100)
        check('Blue standby after promotion', 'bluegreen-preview', 100, 0)
        bluegreen('blue')
        check('Blue-green rollback', 'bluegreen', 100, 0)
        bluegreen('green')
        check('Blue-green final demo', 'bluegreen', 100, 100)
    except Exception:
        canary(0)
        bluegreen('blue')
        raise
    finally:
        report = {'checkedAtUTC': datetime.now(timezone.utc).isoformat(), 'results': results}
        Path(__file__).with_name('test-results.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Both strategies passed promotion and rollback checks. Final state: canary 90/10; green active.')
