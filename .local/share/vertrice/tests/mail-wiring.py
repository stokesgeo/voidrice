#!/usr/bin/env python3
"""Every test method of mutt-wizard.py runs in the suite: each is a case in
cases/mutt-wizard.sh, and each case there names a method.
Usage: mail-wiring.py"""
import importlib.util
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def methods():
    spec = importlib.util.spec_from_file_location('mail_wiring_mw', HERE / 'mutt-wizard.py')
    mw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mw)
    loader = unittest.TestLoader()
    return {(cls.__name__, n) for cls in (mw.Mw, mw.Tls, mw.Native, mw.Runtime) for n in loader.getTestCaseNames(cls)}


def wired():
    return set(re.findall(r'\bmutt_wizard_case (\w+)\.(test_\w+)', (HERE / 'cases/mutt-wizard.sh').read_text()))


def main():
    found, cases = methods(), wired()
    bad = False
    for what, names in (('not a case', found - cases), ('a case names no method', cases - found)):
        for cls, name in sorted(names):
            print(f'mail-wiring: {what}: {cls}.{name}')
            bad = True
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
