/**
 * A small frontend build in a temporary folder, for the tests of how the
 * gateway serves the app. frontend/dist may be missing, old or in the middle
 * of a rebuild while these run, so they never read it. Set FRONTEND_DIST to
 * the folder before the app is imported: it looks for the build once, at load.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

export const SCRIPT = '/assets/index-T3st01.js';
export const STYLE = '/assets/index-T3st02.css';
// Has a gzip copy only, as an older build would.
export const GZIP_ONLY = '/assets/older-T3st03.js';
// Has no copies, as an image would not.
export const IMAGE = '/assets/logo-T3st04.svg';

// Repetitive text, so every copy is much smaller than its file.
const rows = Array.from({ length: 400 }, (_, i) => `{id:${i}}`);
const script = `export const rows = [${rows.join(',')}];\n`;
const style = `${Array.from({ length: 200 }, (_, i) => `.row-${i}{padding:${i}px}`).join('\n')}\n`;

// Over the 1 KB the gateway compresses from.
export const SHELL = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>Test shell</title>
    <script type="module" crossorigin src="${SCRIPT}"></script>
    <link rel="stylesheet" crossorigin href="${STYLE}">
  </head>
  <body>
    <div id="root"></div>
    <!-- ${'padding to take the shell past the compression threshold '.repeat(24)} -->
  </body>
</html>
`;

/** A build in <temporary folder>/dist, with a file beside it that is not public. */
export function makeDist() {
  const dist = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'agri-dist-')), 'dist');
  const write = (name, content) => {
    const file = path.join(dist, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, content);
  };
  const withCopies = (name, content, copies) => {
    write(name, content);
    if (copies.includes('br')) write(`${name}.br`, zlib.brotliCompressSync(content));
    if (copies.includes('gz')) write(`${name}.gz`, zlib.gzipSync(content));
  };

  write('index.html', SHELL);
  withCopies(SCRIPT, script, ['br', 'gz']);
  withCopies(STYLE, style, ['br', 'gz']);
  withCopies(GZIP_ONLY, script, ['gz']);
  write(IMAGE, '<svg xmlns="http://www.w3.org/2000/svg"/>');
  write('sw.js', `// service worker\n${'self.addEventListener("fetch", () => {});\n'.repeat(60)}`);
  write('manifest.webmanifest', JSON.stringify({ name: 'Agri', start_url: '/' }));
  write('precache-manifest.json', JSON.stringify([SCRIPT.slice(1), STYLE.slice(1)]));
  write('icon.svg', '<svg xmlns="http://www.w3.org/2000/svg"/>');
  // Public, but not an asset: its copy must never be served as one.
  withCopies('notes.txt', 'build notes', ['br']);
  // Outside the build altogether.
  withCopies('../secret.txt', 'not public', ['br', 'gz']);
  return dist;
}

/** Where a file of the build is on disk, by its URL path. */
export function distFile(dist, urlPath) {
  return path.join(dist, urlPath);
}

/** The bytes of a file in the build, by its URL path. */
export function readDist(dist, urlPath) {
  return fs.readFileSync(distFile(dist, urlPath));
}

export function removeDist(dist) {
  fs.rmSync(path.dirname(dist), { recursive: true, force: true });
}
