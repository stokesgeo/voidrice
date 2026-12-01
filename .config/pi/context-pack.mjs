// The packaged context: the files context/manifest.json names, each read only
// while its SHA-256 still matches. Lexical search; no shell, network or sync.
import * as fs from 'node:fs';
import * as path from 'node:path';
import { createHash } from 'node:crypto';

export const digest = data => createHash('sha256').update(data).digest('hex');
const cap = 128 * 1024;

// Every component a real directory: a symlink anywhere in the path is refused.
function directory(dir) {
  const absolute = path.resolve(dir);
  for (let current = path.parse(absolute).root, parts = absolute.slice(current.length).split(path.sep), i = 0; i < parts.length; i++) {
    current = path.join(current, parts[i]);
    if (!fs.lstatSync(current).isDirectory()) throw new Error('Context directory is not a real directory');
  }
  return absolute;
}

function readFile(file) {
  const fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
  try {
    const stat = fs.fstatSync(fd);
    if (!stat.isFile() || stat.size > cap || stat.nlink !== 1) throw new Error('Context file must be a bounded regular, non-hardlinked file');
    return fs.readFileSync(fd, 'utf8');
  } finally { fs.closeSync(fd); }
}

export function openPack(dir) {
  const root = directory(dir);
  directory(path.join(root, 'context'));
  const manifest = JSON.parse(readFile(path.join(root, 'context', 'manifest.json')));
  if (manifest.schema !== 1 || !Array.isArray(manifest.files) || manifest.files.length > 100) throw new Error('Invalid context manifest');
  const files = manifest.files, seen = new Set();
  for (const file of files) {
    if (typeof file.path !== 'string' || !/^[a-zA-Z0-9_./-]+\.md$/.test(file.path) || path.isAbsolute(file.path) || file.path.split('/').includes('..') || seen.has(file.path) || !/^[a-f0-9]{64}$/.test(file.sha256)) throw new Error('Invalid context entry');
    seen.add(file.path);
  }
  const source = name => {
    const entry = files.find(file => file.path === name);
    if (!entry) throw new Error('Context path not in package manifest');
    directory(path.dirname(path.join(root, name)));
    return { path: name, sha256: entry.sha256, text: readFile(path.join(root, name)) };
  };
  const read = name => {
    const doc = source(name);
    if (digest(doc.text) !== doc.sha256) throw new Error('Context changed since manifest generation; refresh package index');
    return doc;
  };
  const search = (query, limit = 8) => {
    if (typeof query !== 'string' || query.length > 200 || /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/.test(query)) throw new Error('Invalid query');
    const terms = [...new Set(query.toLowerCase().match(/[\p{L}\p{N}_-]+/gu) ?? [])];
    if (!terms.length) throw new Error('Search needs words');
    return files.flatMap(file => {
      const doc = read(file.path), lines = doc.text.split('\n'), hits = [];
      for (let i = 0; i < lines.length; i++) {
        const lower = lines[i].toLowerCase(), score = terms.filter(term => lower.includes(term)).length;
        if (score) hits.push({ line: i + 1, score, text: lines[i].slice(0, 500) });
      }
      const score = hits.reduce((sum, hit) => sum + hit.score, 0);
      return score ? [{ path: file.path, sha256: doc.sha256, score, excerpts: hits.sort((a, b) => b.score - a.score || a.line - b.line).slice(0, 3) }] : [];
    }).sort((a, b) => b.score - a.score || a.path.localeCompare(b.path)).slice(0, limit);
  };
  return { manifest, files, source, read, search };
}
