#!/usr/bin/env python3
"""Run programmatic assertions for this Harbor office task."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from office_verifier import main
if __name__ == '__main__':
    deliveries = sys.argv[1] if len(sys.argv) > 1 else '/workspace/deliveries'
    extra = sys.argv[2:]
    raise SystemExit(main(['--assertions', str(HERE / 'assertions.json'), '--deliveries', deliveries, *extra]))
