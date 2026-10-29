import { lstat, readdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join, relative, sep, isAbsolute, resolve } from 'node:path';
import { createHash } from 'node:crypto';

const args = process.argv.slice(2);
if (args.length && (args.length !== 2 || args[0] !== '--root' || !isAbsolute(args[1]))) throw new Error('Use --root with one absolute isolated build directory.');
const root = args.length ? resolve(args[1]) : fileURLToPath(new URL('../../../src/leaflab/web/contact/', import.meta.url));
const rootInfo = await lstat(root);
if (rootInfo.isSymbolicLink() || !rootInfo.isDirectory()) throw new Error('Build root must be a real directory.');
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.txt': 'text/plain; charset=utf-8', '.png': 'image/png' };
const entries = [];
let total = 0;
async function visit(directory) {
  for (const name of (await readdir(directory)).sort()) {
    const path = join(directory, name);
    const info = await lstat(path);
    if (info.isSymbolicLink()) throw new Error('Symlinks cannot be packaged.');
    if (info.isDirectory()) { await visit(path); continue; }
    const key = relative(root, path).split(sep).join('/');
    if (key === 'static-manifest.json') continue;
    const extension = name.slice(name.lastIndexOf('.'));
    if (!info.isFile() || !types[extension] || info.size > 5 * 1024 * 1024) throw new Error('Unexpected build asset: ' + key);
    total += info.size;
    if (total > 10 * 1024 * 1024) throw new Error('CONTACT build exceeds its 10 MiB allowance.');
    const bytes = await readFile(path);
    entries.push({ path: key, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex'), mime: types[extension] });
  }
}
await visit(root);
if (!entries.some(entry => entry.path === 'index.html')) throw new Error('CONTACT entry is missing.');
await writeFile(join(root, 'static-manifest.json'), JSON.stringify({ schema: 'leaflab_contact_static_v1', total_bytes: total, assets: entries }, null, 2) + '\n');
console.log(`CONTACT manifest: ${entries.length} assets, ${total} bytes.`);
