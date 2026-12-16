#!/usr/bin/env python3
"""Every mail test method runs in the suite: each is a case in
cases/mutt-wizard.sh, cases/mutt-wizard-integration.sh or
cases/mail-runtime.sh, or is listed below as run only standalone, with the
reason. A case that names a missing method fails too.
Usage: mail-wiring.py"""
import importlib.util
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent

# Run only by hand (python3 mutt-wizard.py Overlay.NAME), with the reason.
STANDALONE = {
    ('Overlay', 'test_lifecycle_edit_default_remove_ABC'): 'longer than the per-case watchdog',
    ('Overlay', 'test_namespace_lifecycle_ABC'): 'longer than the per-case watchdog',
    # Upgrades of older Vertrice mail state: they need the historical mw,
    # which is not shipped. Whether that upgrade code stays is the owner's call.
    ('Overlay', 'test_afterrepair_old_consent_ctrl_c_resume'): 'historical executable not shipped',
    ('Overlay', 'test_afterrepair_old_password_ctrl_c_resume'): 'historical executable not shipped',
    ('Overlay', 'test_afterrepair_old_saved_eacces_resume'): 'historical executable not shipped',
    ('Overlay', 'test_afterrepair_legacy_printf_ordinary_edit'): 'historical executable not shipped',
}


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def methods():
    loader = unittest.TestLoader()
    overlay = module('mail_wiring_overlay', 'mutt-wizard.py')
    runtime = module('mail_wiring_runtime', 'mutt-wizard-runtime.py')
    integration = module('mail_wiring_integration', 'mutt-wizard-integration.py')
    found = {('Overlay', n) for n in loader.getTestCaseNames(overlay.Overlay)}
    found |= {('Runtime', n) for n in loader.getTestCaseNames(runtime.Runtime)}
    # The integration file runs only its test_integration_ methods (load_tests).
    for cls in (integration.Plumbing, integration.Profile):
        found |= {(cls.__name__, n) for n in loader.getTestCaseNames(cls) if n.startswith('test_integration_')}
    return found


def wired():
    text = ''.join((HERE / 'cases' / f).read_text()
                   for f in ('mutt-wizard.sh', 'mutt-wizard-integration.sh', 'mail-runtime.sh'))
    cases = set(re.findall(r'\b(Overlay|Plumbing|Profile)\.(test_\w+)', text))
    cases |= {('Runtime', n) for n in re.findall(r'\bmail_runtime(?:_native)?_case (test_\w+)', text)}
    return cases


def main():
    found, cases = methods(), wired()
    problems = [('neither a case nor standalone', found - cases - set(STANDALONE)),
                ('a case names no method', cases - found),
                ('a case and standalone', cases & set(STANDALONE)),
                ('standalone names no method', set(STANDALONE) - found)]
    bad = False
    for what, names in problems:
        for cls, name in sorted(names):
            print(f'mail-wiring: {what}: {cls}.{name}')
            bad = True
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
