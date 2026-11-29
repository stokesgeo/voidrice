#!/usr/bin/env python3
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import tomllib

from packaging.markers import Marker, default_environment
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name


def selection(lock, groups, extras):
    index = defaultdict(list)
    for package in lock['package']:
        index[canonicalize_name(package['name'])].append(package)
    environment = default_environment()
    if 'requires-python' not in lock or not SpecifierSet(lock['requires-python']).contains(environment['python_full_version'], prereleases=True):
        raise ValueError('interpreter does not satisfy lock requires-python')
    supported = lock.get('supported-markers', [])
    if supported and not any(Marker(marker).evaluate(environment) for marker in supported):
        raise ValueError('interpreter is outside lock supported environments')
    selected = {}
    seen_extras = defaultdict(set)
    pending = [({'name': 'hermes-agent', 'extra': extras}, set())]
    root = next(package for package in lock['package'] if package['name'] == 'hermes-agent')
    for group in groups:
        if group not in root.get('dev-dependencies', {}):
            raise ValueError('unknown dependency group: ' + group)
        pending.extend((edge, set()) for edge in root['dev-dependencies'][group])
    while pending:
        edge, parent_extras = pending.pop()
        contexts = parent_extras | {''}
        if edge.get('marker') and not any(Marker(edge['marker']).evaluate(environment | {'extra': extra}) for extra in contexts):
            continue
        name = canonicalize_name(edge['name'])
        candidates = [package for package in index[name]
                      if ('version' not in edge or package.get('version') == edge['version'])
                      and ('source' not in edge or package.get('source') == edge['source'])
                      and (not package.get('resolution-markers') or any(Marker(marker).evaluate(environment) for marker in package['resolution-markers']))]
        if len(candidates) != 1:
            raise ValueError('ambiguous or missing lock edge: ' + repr(edge))
        package = candidates[0]
        if name in selected and selected[name] != package:
            raise ValueError('conflicting lock selection: ' + name)
        fresh = name not in selected
        new_extras = set(edge.get('extra', [])) - seen_extras[name]
        selected[name] = package
        seen_extras[name].update(new_extras)
        if fresh or new_extras:
            pending.extend((dependency, seen_extras[name].copy()) for dependency in package.get('dependencies', []))
            for extra in new_extras:
                if extra not in package.get('optional-dependencies', {}):
                    raise ValueError('unknown locked extra: ' + name + '[' + extra + ']')
                pending.extend((dependency, seen_extras[name].copy()) for dependency in package['optional-dependencies'][extra])
    selected.pop('hermes-agent')
    return selected, {name: sorted(seen_extras[name]) for name in selected}


def main():
    parser = argparse.ArgumentParser(description='Select the native Hermes application closure. Not artifact admission, installation or PM-runtime bootstrap.')
    parser.add_argument('--lock', required=True, type=Path)
    parser.add_argument('--group', action='append', default=[])
    parser.add_argument('--extra', action='append', default=[])
    parser.add_argument('--wheelhouse', type=Path)
    parser.add_argument('--artifacts', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    data = args.lock.read_bytes()
    packages, activated = selection(tomllib.loads(data.decode()), args.group, args.extra)
    result = {'lock_sha256': hashlib.sha256(data).hexdigest(), 'groups': args.group,
              'extras': args.extra, 'target': default_environment(),
              'packages': {name: {'version': package['version'], 'source': package['source'], 'extras': activated[name]} for name, package in sorted(packages.items())}}
    if args.wheelhouse:
        if not args.artifacts:
            parser.error('--wheelhouse requires --artifacts hash inventory')
        admitted = {}
        for row in json.loads(args.artifacts.read_text())['wheels']:
            filename = row['filename']
            if not isinstance(filename, str) or not filename or filename in ('.', '..') or any(value in filename for value in ('/', '\\', '\0')):
                raise ValueError('artifact filename must be a basename')
            if filename in admitted:
                raise ValueError('duplicate artifact filename: ' + filename)
            admitted[filename] = row
        wheelhouse = args.wheelhouse.resolve(strict=True)
        wheels = []
        for name, package in sorted(packages.items()):
            candidates = [row for row in admitted.values() if canonicalize_name(row['name']) == name and row['version'] == package['version']]
            if len(candidates) != 1:
                raise ValueError('missing or ambiguous manifested wheel: ' + name + '==' + package['version'])
            row = candidates[0]
            path = wheelhouse / row['filename']
            if not path.resolve(strict=True).is_relative_to(wheelhouse):
                raise ValueError('artifact path escapes wheelhouse')
            if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError('wheel checksum mismatch: ' + path.name)
            wheels.append(row)
        result['wheels'] = wheels
    with args.out.open('x') as output:
        output.write(json.dumps(result, indent=2) + '\n')
    print('PASS selected', len(packages), 'locked packages; no acquisition or installation')


if __name__ == '__main__':
    main()
