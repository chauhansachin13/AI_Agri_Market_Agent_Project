// @vitest-environment node
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

import { build } from 'vite';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

import { precompress, serviceWorkerFiles } from '../../vite.config.js';

/**
 * The build plugins, on a real (small) Vite build: a page with a lazy route
 * and a stylesheet, and the app's real service worker in its public folder.
 */
const WORKER = fs.readFileSync(new URL('../../public/sw.js', import.meta.url), 'utf8');
const STAMPED = /const BUILD_ID = '([0-9a-f]{12})';/;

let root;

function write(file, content) {
  fs.mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
  fs.writeFileSync(path.join(root, file), content);
}

async function buildApp(outDir = 'dist') {
  await build({
    root,
    configFile: false,
    logLevel: 'silent',
    plugins: [serviceWorkerFiles(), precompress()],
    build: { outDir, emptyOutDir: true },
  });
  return path.join(root, outDir);
}

const read = (dist, file) => fs.readFileSync(path.join(dist, file));
const assets = (dist) => fs.readdirSync(path.join(dist, 'assets')).sort();
const stampOf = (dist) => read(dist, 'sw.js').toString().match(STAMPED)?.[1];

beforeAll(() => {
  // The real path: on macOS the temp folder is behind a symlink, and Vite
  // resolves the root through it.
  root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'agri-build-')));
  write('index.html', '<!doctype html><html><body><div id="root"></div><script type="module" src="/main.js"></script></body></html>');
  write('main.js', "import './style.css';\nwindow.openPage = () => import('./page.js');\n");
  write('page.js', `export default ${JSON.stringify('a lazy route '.repeat(50))};\n`);
  write('style.css', `body { color: #121a26; }\n${'.card { margin: 1rem; }\n'.repeat(40)}`);
  write('public/sw.js', WORKER);
  write('public/icon.svg', '<svg xmlns="http://www.w3.org/2000/svg"/>');
});

afterAll(() => {
  fs.rmSync(root, { recursive: true, force: true });
});

describe('the production build', () => {
  let dist;
  beforeAll(async () => {
    dist = await buildApp();
  });

  it('writes a brotli and a gzip copy beside every JS and CSS file', () => {
    const plain = assets(dist).filter((name) => /\.(js|css)$/.test(name));
    expect(plain.some((name) => name.endsWith('.css'))).toBe(true);
    expect(plain.filter((name) => name.endsWith('.js')).length).toBeGreaterThanOrEqual(2);
    for (const name of plain) {
      const source = read(dist, `assets/${name}`);
      const brotli = read(dist, `assets/${name}.br`);
      const gzip = read(dist, `assets/${name}.gz`);
      expect(zlib.brotliDecompressSync(brotli).equals(source)).toBe(true);
      expect(zlib.gunzipSync(gzip).equals(source)).toBe(true);
      // At the strongest settings: quality 11 and level 9.
      const strongest = zlib.brotliCompressSync(source, {
        params: {
          [zlib.constants.BROTLI_PARAM_QUALITY]: 11,
          [zlib.constants.BROTLI_PARAM_SIZE_HINT]: source.length,
        },
      });
      expect(brotli.equals(strongest)).toBe(true);
      expect(gzip.equals(zlib.gzipSync(source, { level: 9 }))).toBe(true);
    }
    // Nothing else is compressed: not the page, not the worker.
    expect(fs.existsSync(path.join(dist, 'index.html.br'))).toBe(false);
    expect(fs.existsSync(path.join(dist, 'sw.js.gz'))).toBe(false);
    expect(assets(dist).every((name) => /\.(js|css)(\.br|\.gz)?$/.test(name))).toBe(true);
  });

  it('lists only the plain files for the service worker to keep', () => {
    const listed = JSON.parse(read(dist, 'precache-manifest.json'));
    const plain = assets(dist).filter((name) => !/\.(br|gz)$/.test(name));
    expect([...listed].sort()).toEqual(plain.map((name) => `assets/${name}`));
    expect(listed.some((name) => /\.(br|gz|map)$/.test(name))).toBe(false);
  });

  it("stamps the service worker with the build's id, and changes nothing else", () => {
    const stamped = read(dist, 'sw.js').toString();
    const id = stampOf(dist);
    expect(id).toMatch(/^[0-9a-f]{12}$/);
    expect(stamped).toBe(WORKER.replace("const BUILD_ID = 'dev';", `const BUILD_ID = '${id}';`));
    // The source keeps its dev value: a dev server serves it as it is.
    expect(fs.readFileSync(path.join(root, 'public/sw.js'), 'utf8')).toBe(WORKER);
  });

  it('gives the same code the same id, and any change a new one', async () => {
    const id = stampOf(dist);
    expect(stampOf(await buildApp('dist-again'))).toBe(id);

    write('page.js', "export default 'a changed route';\n");
    const changedCode = stampOf(await buildApp('dist-code'));
    expect(changedCode).not.toBe(id);

    write('public/icon.svg', '<svg xmlns="http://www.w3.org/2000/svg" width="1"/>');
    const changedIcon = stampOf(await buildApp('dist-icon'));
    expect(changedIcon).not.toBe(changedCode);
  });

  it('fails rather than ship a worker it cannot stamp', async () => {
    write('public/sw.js', WORKER.replace("const BUILD_ID = 'dev';", "const VERSION = 'v3';"));
    try {
      await expect(buildApp('dist-unstamped')).rejects.toThrow(/BUILD_ID/);
    } finally {
      write('public/sw.js', WORKER);
    }
  });
});
