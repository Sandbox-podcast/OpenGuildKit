// npm run bundle: what it lets into the Python package, and what it refuses.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { BUDGET_KB, bundleProblems, sizeKb, unnamedClasses } from '../../scripts/bundle.mjs';

const folders = [];
function build(files) {
  const folder = mkdtempSync(join(tmpdir(), 'ogk-bundle-'));
  folders.push(folder);
  for (const [path, bytes] of Object.entries(files)) {
    mkdirSync(join(folder, path, '..'), { recursive: true });
    writeFileSync(join(folder, path), Buffer.alloc(bytes));
  }
  return folder;
}
afterEach(() => {
  for (const folder of folders.splice(0)) rmSync(folder, { recursive: true, force: true });
});

describe('npm run bundle', () => {
  it('counts each file in 4 KB blocks, as du -sk does', () => {
    expect(sizeKb(build({ 'index.html': 700, 'assets/a.js': 4096, 'assets/b.js': 4097 }))).toBe(16);
  });

  it('checks every remainder class of the two-file rounding law', () => {
    const block = 4096;
    let excessCases = 0;
    for (let left = 0; left < block; left += 1) {
      for (let right = 0; right < block; right += 1) {
        const split = Math.ceil(left / block) + Math.ceil(right / block);
        const joined = Math.ceil((left + right) / block);
        const excess = left > 0 && right > 0 && left + right <= block ? 1 : 0;
        if (split - joined !== excess) throw new Error(`Rounding differs for residues ${left} and ${right}`);
        excessCases += excess;
      }
    }
    expect(excessCases).toBe((block * (block - 1)) / 2);
  });

  it('preserves the sum of per-file blocks across directory layouts and rejects raw-size counting', () => {
    const block = 4096;
    const boundaries = [0, 1, block - 1, block, block + 1, 2 * block - 1, 2 * block, 2 * block + 1];
    // Integer division is an independent oracle for this bounded real-file fixture.
    const blocks = (bytes) => Number((BigInt(bytes) + 4095n) / 4096n);
    for (const [index, bytes] of boundaries.entries()) {
      const other = boundaries.at(-1 - index);
      const flat = build({ 'index.html': bytes, 'a.js': other });
      const nested = build({ 'index.html': bytes, 'assets/chunks/a.js': other });
      const expected = 4 * (blocks(bytes) + blocks(other));
      expect(sizeKb(flat)).toBe(expected);
      expect(sizeKb(nested)).toBe(expected);
    }

    // One byte in index.html and the remaining budget in JavaScript occupy one extra block.
    const within = build({ 'index.html': block, 'assets/index.js': BUDGET_KB * 1024 - block });
    const over = build({ 'index.html': 1, 'assets/index.js': BUDGET_KB * 1024 - 1 });
    expect(sizeKb(within)).toBe(BUDGET_KB);
    expect(bundleProblems(within)).toEqual([]);
    expect(sizeKb(over)).toBe(BUDGET_KB + 4);
    expect(bundleProblems(over)).toEqual([
      `The build takes ${BUDGET_KB + 4} KB, over its budget of ${BUDGET_KB} KB (BUDGET_KB in web/scripts/bundle.mjs).`,
    ]);
  });

  it('accepts a product build within the budget, which stays at most 1,500 KB', () => {
    expect(BUDGET_KB).toBeLessThanOrEqual(1500);
    expect(bundleProblems(build({ 'index.html': 700, 'assets/index.js': 400_000 }))).toEqual([]);
  });

  it('refuses a build over the budget', () => {
    const problems = bundleProblems(build({ 'index.html': 700, 'assets/index.js': (BUDGET_KB + 4) * 1024 }));
    expect(problems).toHaveLength(1);
    expect(problems[0]).toMatch(/over its budget of \d+ KB/);
  });

  it('refuses a build that holds the images of the demo', () => {
    const problems = bundleProblems(build({ 'index.html': 700, 'assets/world/guildhall.webp': 1000 }));
    expect(problems).toEqual(['assets/world belongs to the demo: build with npm run build, not npm run build:demo.']);
  });

  it('is described in both guides with the measure and the margin the script gives', () => {
    const script = readFileSync(new URL('../../scripts/bundle.mjs', import.meta.url), 'utf8');
    const measured = Number(/weighed ([\d,]+) KB/.exec(script)?.[1].replace(',', ''));
    const french = (kb) => `${String(kb).replace(/(\d)(\d{3})$/, '$1 $2')} Ko`;
    expect(measured).toBeGreaterThan(0);
    expect(measured).toBeLessThanOrEqual(BUDGET_KB);
    for (const guide of ['../../README.md', '../../docs/interface-projet.md']) {
      const text = readFileSync(new URL(guide, import.meta.url), 'utf8');
      for (const kb of [BUDGET_KB, measured, BUDGET_KB - measured]) expect(text, `${guide} says ${french(kb)}`).toContain(french(kb));
    }
  });

  it('builds with the chunk options of the current bundler, which warns about advancedChunks', () => {
    const config = readFileSync(new URL('../../vite.config.ts', import.meta.url), 'utf8');
    expect(config).not.toContain('advancedChunks');
    expect(config).toContain('codeSplitting');
  });

  it('refuses a folder without the page', () => {
    expect(bundleProblems(build({ 'assets/index.js': 10 }))[0]).toMatch(/index\.html is missing/);
  });

  /** Issue #500: 37 % of the CSS of the wheel styled classes that only the demo names. */
  it('refuses a build whose CSS styles a class no script of the build names', () => {
    const folder = build({ 'index.html': 700, 'assets/index.css': 0 });
    writeFileSync(join(folder, 'assets', 'index.css'), '.panel{}.council-table td{}.tone-ai{}.row:not(.wide){}');
    writeFileSync(join(folder, 'assets', 'index.js'), 'h("div",{className:"panel row"});const t=`tone-${x}`;');
    expect(bundleProblems(folder)).toEqual([
      'The CSS styles .council-table, which no script of the build names: move the rule to src/demo/styles or drop it.',
    ]);
    expect(unnamedClasses('@media (max-width:9px){.a .b{}}', 'className:"a b"')).toEqual([]);
  });
});
