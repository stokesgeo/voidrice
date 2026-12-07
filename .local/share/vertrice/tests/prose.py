#!/usr/bin/env python3
"""prose on synthetic text: its sites, its measures, and targets measured
from one text checked against another."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROSE = Path(__file__).resolve().parents[4] / '.local/bin/prose'
SAMPLE = '''---
state: locked
---
# A heading

The boat sat low in the water. She saw the gull—it turned like a kite on a string, slowly and carefully.
"Hold the line," he said. Mr. Bell looked as if he had swallowed the lake.

[EDIT]
It was a magnificent demonstration of organizational determination and the realization of an ambition that the whole collection of observers had been waiting for through the entire long afternoon of the regatta and beyond.
The boat came round. The boat held.
'''
# Two hands, each varied enough to have real bands: short plain sentences,
# and long Latinate ones.
PLAIN_SENTENCES = ['Tom ran to the dock.', 'The dog sat by the door and watched the gulls.', 'Rain fell.',
                   'Ann pulled the boat up on the sand and tied it off.', 'Wind came over the lake.',
                   'They ate bread and cold fish on the rock.', 'Night came early.', 'Ben laughed at that.']
WORDY_SENTENCES = ['Considering the administration of the regulation, the committee concluded that implementation '
                   'would be impossible without considerable reorganization.',
                   'The commission, after extensive deliberation, recommended the immediate formation of a '
                   'subcommittee responsible for the evaluation of alternative proposals.']


def hand(sentences, first, count):
    return ' '.join(sentences[(i * 5 + i // 7) % len(sentences)] for i in range(first, first + count))


PLAIN = hand(PLAIN_SENTENCES, 0, 900)
WORDY = hand(WORDY_SENTENCES, 0, 40)


class Prose(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(prefix='prose-test-')
        self.path = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def prose(self, *args, text=None):
        return subprocess.run([sys.executable, str(PROSE), *args], input=text, capture_output=True, text=True)

    def put(self, name, text):
        (self.path / name).write_text(text)
        return str(self.path / name)

    def test_sites(self):
        out = self.prose('sites', text=SAMPLE).stdout.splitlines()
        self.assertEqual(out, [
            '-:6:36: filter: saw', '-:6:48: dash: —', '-:6:59: like: like a', '-:6:84: adverb: slowly',
            '-:6:95: adverb: carefully', '-:7:43: as-if: as if', '-:10:1: long-sentence: 34 words',
            '-:11:26: repeat: boat'])

    def test_measures(self):
        got = dict(line.split('\t')[1:] for line in self.prose('measure', text=SAMPLE).stdout.splitlines())
        self.assertEqual(got['words'], '78')  # frontmatter, heading and [EDIT] skipped
        self.assertEqual(got['sentences'], '7')  # "Mr." does not end one; a quote's comma does not
        self.assertEqual(got['sentence_words_mean'], '11.14')
        self.assertEqual(got['dash_per_1k'], '12.82')

    def test_inline_notes_are_not_prose(self):
        got = dict(line.split('\t')[1:] for line in self.prose('measure', text='We made the beach. [idiom? like a dream]\n').stdout.splitlines())
        self.assertEqual(got['words'], '4')
        self.assertEqual(self.prose('sites', text='We made it [like a dream] home.\n').stdout, '')

    def test_markup_is_not_prose(self):
        text = 'See [the essay](https://x.example/a_b) here. ![a cat](cat.png) <em>Yes</em> &amp; https://y.example/z\n'
        got = dict(line.split('\t')[1:] for line in self.prose('measure', text=text).stdout.splitlines())
        self.assertEqual(got['words'], '5')  # See the essay here Yes
        sites = self.prose('sites', text='Go [like a fool](http://e.example) now.\n').stdout
        self.assertEqual(sites, '-:1:5: like: like a\n')  # columns still match the original line

    def test_like_as_a_verb_is_not_a_comparison(self):
        self.assertEqual(self.prose('sites', text='I would like a drink. They like the sea.\n').stdout, '')

    def test_targets_from_one_hand_check_another(self):
        plain, wordy = self.put('plain.txt', PLAIN), self.put('wordy.txt', WORDY)
        made = self.prose('target', plain)
        self.assertEqual(made.returncode, 0, made.stderr)
        targets = json.loads(made.stdout)
        self.assertEqual(targets['sources'], [plain])
        self.assertGreaterEqual(targets['stretches'], 5)
        low, mid, high = targets['sentence_words_mean']
        self.assertTrue(low <= mid <= high < 10, (low, mid, high))
        tfile = self.put('targets.json', made.stdout)
        sample = self.put('more-plain.txt', hand(PLAIN_SENTENCES, 1000, 48))  # the same hand, later, one stretch long
        same = self.prose('check', '-t', tfile, sample)
        self.assertEqual(same.returncode, 0, same.stdout)
        self.assertIn('all within the target', same.stdout)
        other = self.prose('check', '-t', tfile, wordy)
        self.assertEqual(other.returncode, 1)
        self.assertRegex(other.stdout, r'sentence_words_mean +[\d.]+ +target .* high')
        self.assertRegex(other.stdout, r'latinate_share .* high')

    def test_too_little_corpus(self):
        r = self.prose('target', self.put('short.txt', 'One line only.'))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('need at least 5', r.stderr)


if __name__ == '__main__':
    unittest.main()
