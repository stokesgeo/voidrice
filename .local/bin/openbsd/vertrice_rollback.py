"""The rollback `vertrice rollback TOOL` makes, and the skip it leaves for
the setups beside this file (vertrice-TOOL-setup), which import it.

A setup keeps two generations in APP/generations: the current one and the
one before it. A rollback points APP/current back at the one before and
writes the release it left to APP/skip. A setup run without a release named
then stays where it is while the newest release is still the skipped one.
A newer release ends the skip, and the run goes on as before: the new
generation and the current one (the rolled-back one) are kept. The skip
is not a pin."""
import json
import os


def release(gen):
    """The release a generation's receipt names: Pi's version, the others' tag."""
    receipt = json.loads((gen / 'installation.json').read_text())
    return receipt.get('tag') or receipt.get('version')


def skipped(app, newest):
    """True while newest is the release a rollback left. Any other release
    ends the skip."""
    skip = app / 'skip'
    if skip.is_file() and skip.read_text().strip() == newest:
        return True
    skip.unlink(missing_ok=True)
    return False


def rollback(app):
    """Point app/current at the generation kept before it and skip the release
    it leaves; return (left, now), the two releases. ValueError says why there
    is nothing to go back to."""
    if not (app / 'current').is_symlink():
        raise ValueError('it is not installed')
    current = os.readlink(app / 'current')
    left = release(app / current)
    skip = app / 'skip'
    skipping = skip.read_text().strip() if skip.is_file() else None
    # The generation kept before current: never the release already skipped
    # (after a rollback, that one is the newer generation).
    kept = [g for g in (app / 'generations').iterdir()
            if 'generations/' + g.name != current and (g / 'installation.json').is_file()
            and release(g) != skipping]
    if not kept:
        raise ValueError(f'no generation before {left} is kept')
    gen = max(kept, key=lambda g: (g / 'installation.json').stat().st_mtime)
    skip.write_text(left + '\n')
    staged = app / ('current.' + gen.name)
    os.symlink('generations/' + gen.name, staged)
    os.rename(staged, app / 'current')
    return left, release(gen)
