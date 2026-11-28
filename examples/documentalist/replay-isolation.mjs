#!/usr/bin/env node
// Replays the space-isolation recipe of 23 November 2026 (OpenGuildKit #266) on a local Documentalist build, then a
// reader end date (Documentalist PR #25). The instance listens on 127.0.0.1 and mails an in-process SMTP sink.
// Usage: node examples/documentalist/replay-isolation.mjs DOCUMENTALIST_CHECKOUT OUT_DIR
// The checkout needs `npm ci`, `npm run build` and Playwright's Chromium (`npx playwright install chromium`).
// Administrator steps use the HTTP API with the administrator's cookie; reader steps run in a Playwright Chromium context.
// It writes OUT_DIR/replay.json and exits 1 when a check fails.
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, mkdirSync, readFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const [doc, out] = process.argv.slice(2).map(p => path.resolve(p));
mkdirSync(out, { recursive: true });
const require = createRequire(path.join(doc, 'package.json'));
const { chromium } = require('@playwright/test');

const log = [];
const note = (step, data = {}) => {
  const entry = { at: new Date().toISOString(), step, ...data };
  log.push(entry);
  console.log(JSON.stringify(entry));
};
const checks = [];
const check = (name, ok, detail = {}) => {
  checks.push({ name, ok, ...detail });
  console.log(JSON.stringify({ check: name, ok, ...detail }));
};

// SMTP sink on loopback, as in Documentalist's scripts/http.test.ts.
const mails = [];
const smtp = createServer(connection => {
  let buffer = '';
  let data = false;
  let to = '';
  const reply = line => connection.write(line + '\r\n');
  reply('220 sink.example.test');
  connection.on('data', chunk => {
    buffer += chunk.toString('utf8');
    let index;
    while ((index = buffer.indexOf('\r\n')) >= 0) {
      const line = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      if (data) {
        if (line === '.') {
          data = false;
          mails.at(-1).text = mails.at(-1).text.replace(/=\r?\n/g, '')
            .replace(/=([0-9A-F]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
          reply('250 queued');
        } else mails.at(-1).text += line + '\n';
        continue;
      }
      const verb = line.split(' ')[0].toUpperCase();
      if (verb === 'EHLO') reply('250 sink.example.test');
      else if (verb === 'RCPT') { to = line.slice(8).replace(/[<>]/g, '').trim(); reply('250 OK'); }
      else if (verb === 'DATA') { data = true; mails.push({ to, text: '', at: new Date().toISOString() }); reply('354 go ahead'); }
      else if (verb === 'QUIT') { reply('221 bye'); connection.end(); }
      else reply('250 OK');
    }
  });
});
await new Promise(r => smtp.listen(0, '127.0.0.1', r));
const smtpPort = smtp.address().port;
const probe = createServer();
await new Promise(r => probe.listen(0, '127.0.0.1', r));
const port = probe.address().port;
await new Promise(r => probe.close(r));
const origin = `http://127.0.0.1:${port}`;
const data = mkdtempSync(path.join(os.tmpdir(), 'documentalist-266-'));
const server = spawn(process.execPath, ['--require', './scripts/windows-readlink.cjs', 'node_modules/next/dist/bin/next',
  'start', '--hostname', '127.0.0.1', '--port', String(port)], {
  cwd: doc,
  env: { ...process.env, NEXT_TELEMETRY_DISABLED: '1', DOCUMENTALIST_DATA_DIR: data, DOCUMENTALIST_URL: origin,
    DOCUMENTALIST_COOKIE_SECURE: 'false', DOCUMENTALIST_SMTP_URL: `smtp://127.0.0.1:${smtpPort}`,
    DOCUMENTALIST_EMAIL_FROM: 'Documentalist <docs@example.test>' },
  stdio: ['ignore', 'pipe', 'pipe'],
});
let serverLog = '';
server.stdout.on('data', v => (serverLog += v));
server.stderr.on('data', v => (serverLog += v));

let admin = '';
async function request(url, method = 'GET', body, cookie = admin) {
  return fetch(origin + url, {
    method,
    headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(cookie ? { Cookie: cookie } : {}),
      ...(method !== 'GET' ? { Origin: origin } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body), redirect: 'manual',
  });
}
async function api(url, method = 'GET', body) {
  const res = await request(url, method, body);
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${url}: ${res.status} ${text}`);
  return text ? JSON.parse(text) : {};
}
async function lastLink(to, count) {
  for (let i = 0; i < 100 && mails.filter(m => m.to === to).length < count; i++) await delay(50);
  const mail = mails.filter(m => m.to === to).at(-1);
  if (!mail) throw new Error(`no mail for ${to}`);
  return `${origin}/portal/access?token=${/\/portal\/access\?token=([A-Za-z0-9_-]+)/.exec(mail.text)[1]}`;
}
const day = offset => new Date(Date.now() + offset * 86_400_000).toISOString().slice(0, 10);

let browser;
try {
  for (let i = 0; i < 160; i++) {
    try { if ((await fetch(origin + '/setup')).ok) break; } catch {}
    if (server.exitCode !== null) throw new Error(serverLog);
    await delay(250);
  }
  const versions = { documentalist: execFileSync('git', ['-C', doc, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(),
    next: require('next/package.json').version, node: process.version, playwright: require('@playwright/test/package.json').version };
  note('server started', { origin, smtp: `127.0.0.1:${smtpPort}`, ...versions });

  const token = readFileSync(path.join(data, 'setup-token'), 'utf8').trim();
  const password = `replay-${Math.random().toString(36).slice(2)}-pass`;
  await api('/api/auth/setup', 'POST', { token, email: 'admin@example.test', name: 'Admin', password });
  const login = await request('/api/auth/login', 'POST', { email: 'admin@example.test', password }, '');
  admin = login.headers.getSetCookie().map(c => c.split(';')[0]).join('; ');
  note('administrator signed in', { status: login.status });

  // Step 1: two spaces, one distinct page each, magic-link access, one invitee each, published.
  const spaces = {};
  const pages = {};
  const make = async (key, name, title, phrase) => {
    const { space } = await api('/api/spaces', 'POST', { name });
    const { document } = await api('/api/documents/import', 'POST', { spaceId: space.id, title,
      markdown: `# ${title}\n\n${phrase}\n` });
    await api(`/api/spaces/${space.id}`, 'PATCH', { accessMode: 'magic_link' });
    spaces[key] = space;
    pages[key] = document;
    return space;
  };
  await make('alpha', 'Livrable Alpha', 'Plan Alpha', 'Phrase unique alpha tournesol-7341.');
  await make('bravo', 'Livrable Bravo', 'Budget Bravo', 'Phrase unique bravo mandoline-5820.');
  await api(`/api/spaces/${spaces.alpha.id}/access/invites`, 'POST', { email: 'lecteur-a@example.test' });
  await api(`/api/spaces/${spaces.bravo.id}/access/invites`, 'POST', { email: 'lecteur-b@example.test' });
  for (const key of ['alpha', 'bravo']) await api(`/api/spaces/${spaces[key].id}/publish`, 'POST', { accessMode: 'magic_link' });
  const portal = key => `/p/${spaces[key].slug}`;
  const direct = key => `/p/${spaces[key].slug}/reference/${pages[key].slug}`;
  note('step 1: two spaces published', { alpha: { slug: spaces.alpha.slug, page: direct('alpha') },
    bravo: { slug: spaces.bravo.slug, page: direct('bravo') } });

  // Step 2: a separate reader session redeems the first invitation.
  browser = await chromium.launch();
  const reader = await browser.newContext();
  const tab = await reader.newPage();
  const redeem = async (link) => {
    await tab.goto(link);
    await tab.getByRole('button', { name: 'Ouvrir la documentation' }).click();
    await tab.waitForURL(/\/p\//, { timeout: 15_000 });
    return tab.url();
  };
  const html = async url => {
    const res = await reader.request.get(origin + url, { maxRedirects: 0, failOnStatusCode: false });
    return { status: res.status(), body: await res.text() };
  };
  const landed = await redeem(await lastLink('lecteur-a@example.test', 1));
  note('step 2: first invitation redeemed', { landed: landed.replace(origin, '') });
  const a1 = await html(portal('alpha'));
  check('first portal shows its page', a1.body.includes('tournesol-7341'), { status: a1.status });
  check('first portal response has no trace of the second space',
    !['Budget Bravo', 'mandoline-5820', spaces.bravo.slug, 'Livrable Bravo'].some(s => a1.body.includes(s)), { status: a1.status });
  const b1 = await html(portal('bravo'));
  check('second portal withholds its page', !b1.body.includes('mandoline-5820') && !b1.body.includes('Budget Bravo'),
    { status: b1.status, protectedForm: b1.body.includes('name="email"') });
  const bd = await html(direct('bravo'));
  check('direct URL of the second page withholds it', !bd.body.includes('mandoline-5820') && !bd.body.includes('Budget Bravo'),
    { status: bd.status, protectedForm: bd.body.includes('name="email"') });
  // Search in the browser, in the first portal.
  const search = async phrase => {
    await tab.goto(origin + portal('alpha'), { waitUntil: 'networkidle' });
    const box = tab.getByRole('searchbox');
    for (let tries = 0; tries < 5 && !(await box.isVisible()); tries++) {
      await tab.keyboard.press('/');
      await delay(400);
    }
    await box.waitFor({ timeout: 10_000 });
    await box.fill(phrase);
    const status = tab.locator('.search-status[role="status"]');
    await status.waitFor({ timeout: 10_000 });
    const text = (await status.textContent()).trim();
    const hits = await tab.locator('dialog[open] section li').allTextContents();
    await tab.keyboard.press('Escape');
    return { text, hits: hits.map(h => h.replace(/\s+/g, ' ').trim().slice(0, 80)) };
  };
  const sa = await search('tournesol');
  check('search finds the shared page', sa.hits.some(h => h.includes('Plan Alpha')), sa);
  const sb = await search('mandoline');
  check('search finds nothing from the second space', sb.hits.length === 0, sb);
  const sbt = await search('Budget');
  check('search on the second title finds nothing', sbt.hits.length === 0, sbt);

  // Step 3: the same reader is invited to the second space, then removed from the first.
  await api(`/api/spaces/${spaces.bravo.id}/access/invites`, 'POST', { email: 'lecteur-a@example.test' });
  await redeem(await lastLink('lecteur-a@example.test', 2));
  const bd2 = await html(direct('bravo'));
  check('second page opens after the second invitation', bd2.body.includes('mandoline-5820'), { status: bd2.status });
  await api(`/api/spaces/${spaces.alpha.id}/access/invites`, 'DELETE', { email: 'lecteur-a@example.test' });
  const a3 = await html(portal('alpha'));
  check('removal from the first space ends its access in the same session', !a3.body.includes('tournesol-7341'),
    { status: a3.status, protectedForm: a3.body.includes('name="email"') });
  const bd3 = await html(direct('bravo'));
  check('the second page stays readable', bd3.body.includes('mandoline-5820'), { status: bd3.status });
  note('step 3 done');

  // Step 4: new revision, new publication, copy to a third space, removal of the source page.
  const revision = 'Révision 2 du budget bravo, clavecin-9904.';
  const current = (await api(`/api/documents/${pages.bravo.id}`)).document;
  await api(`/api/documents/${pages.bravo.id}`, 'PATCH', { content: { type: 'doc', content: [
    ...(current.content.content ?? []), { type: 'paragraph', content: [{ type: 'text', text: revision }] }] } });
  const before = await html(direct('bravo'));
  check('before publication the reader still sees the previous revision', !before.body.includes('clavecin-9904') &&
    before.body.includes('mandoline-5820'), { status: before.status });
  await api(`/api/spaces/${spaces.bravo.id}/publish`, 'POST', { accessMode: 'magic_link' });
  const after = await html(direct('bravo'));
  check('after publication the same session reads the new revision at the same URL', after.body.includes('clavecin-9904'),
    { status: after.status });
  const { space: charlie } = await api('/api/spaces', 'POST', { name: 'Livrable Charlie' });
  const { document: copy } = await api('/api/documents/import', 'POST', { spaceId: charlie.id, title: 'Budget Bravo',
    markdown: `# Budget Bravo\n\nPhrase unique bravo mandoline-5820.\n\n${revision}\n` });
  await api(`/api/spaces/${charlie.id}`, 'PATCH', { accessMode: 'magic_link' });
  await api(`/api/spaces/${charlie.id}/access/invites`, 'POST', { email: 'lecteur-c@example.test' });
  await api(`/api/spaces/${charlie.id}/publish`, 'POST', { accessMode: 'magic_link' });
  spaces.charlie = charlie;
  pages.charlie = copy;
  const cd = await html(direct('charlie'));
  check('the old invitation does not open the copy in the third space', !cd.body.includes('clavecin-9904'),
    { status: cd.status, protectedForm: cd.body.includes('name="email"') });
  await api(`/api/documents/${pages.bravo.id}`, 'DELETE');
  const kept = await html(direct('bravo'));
  check('the old URL serves the previous publication until the source is republished', kept.body.includes('clavecin-9904'),
    { status: kept.status });
  await api(`/api/spaces/${spaces.bravo.id}/publish`, 'POST', { accessMode: 'magic_link' });
  const gone = await html(direct('bravo'));
  check('after republication the old page is gone', !gone.body.includes('clavecin-9904') && !gone.body.includes('mandoline-5820'),
    { status: gone.status });
  const cd2 = await html(direct('charlie'));
  check('the third space still refuses the old session', !cd2.body.includes('clavecin-9904'), { status: cd2.status });
  note('step 4 done', { charlie: { slug: charlie.slug, page: direct('charlie') } });

  // Step 5: reader end date (PR #25) on the second space, with the same session.
  const invites = `/api/spaces/${spaces.bravo.id}/access/invites`;
  const welcome = async () => {
    const page = await html(portal('bravo'));
    return { status: page.status, open: !page.body.includes('name="email"') && /Welcome|Bienvenue/.test(page.body) };
  };
  check('before any end date the session opens the portal', (await welcome()).open);
  await api(invites, 'POST', { email: 'lecteur-d@example.test', expiresOn: day(30) });
  const listed = await api(invites);
  check('an invitation sent with a last day is listed with it', listed.expirations['lecteur-d@example.test'] === day(30), listed);
  await request('/api/portal/magic-link/request', 'POST', { slug: spaces.bravo.slug, email: 'lecteur-a@example.test' }, '');
  const unused = await lastLink('lecteur-a@example.test', 3);
  await api(invites, 'PATCH', { email: 'lecteur-a@example.test', expiresOn: day(0) });
  check('last day today: the session still opens the portal', (await welcome()).open, { expiresOn: day(0) });
  await api(invites, 'PATCH', { email: 'lecteur-a@example.test', expiresOn: day(-1) });
  const refused = await welcome();
  check('last day yesterday: the session is refused', !refused.open, { expiresOn: day(-1), ...refused });
  const consume = await request('/api/portal/magic-link/consume', 'POST',
    { token: new URL(unused).searchParams.get('token') }, '');
  check('last day yesterday: the unused link is refused', consume.status === 409, { status: consume.status,
    error: (await consume.json()).error });
  const mailCount = mails.length;
  const ask = await request('/api/portal/magic-link/request', 'POST', { slug: spaces.bravo.slug, email: 'lecteur-a@example.test' }, '');
  await delay(500);
  check('last day yesterday: a new request gets the neutral answer and no mail', ask.status === 200 && mails.length === mailCount,
    { status: ask.status });
  const again = await request(invites, 'POST', { email: 'lecteur-a@example.test' });
  check('re-inviting without a date is refused', again.status === 400, { status: again.status, error: (await again.json()).error });
  // The other invitee of the space, in its own browser context, redeems its invitation of step 1.
  const other = await browser.newContext();
  const otherTab = await other.newPage();
  await otherTab.goto(await lastLink('lecteur-b@example.test', 1));
  await otherTab.getByRole('button', { name: 'Ouvrir la documentation' }).click();
  await otherTab.waitForURL(/\/p\//, { timeout: 15_000 });
  const otherPage = await other.request.get(origin + portal('bravo'), { maxRedirects: 0, failOnStatusCode: false });
  const otherBody = await otherPage.text();
  check('the other reader of the space keeps the portal', !otherBody.includes('name="email"') && /Welcome|Bienvenue/.test(otherBody),
    { status: otherPage.status(), expirations: (await api(invites)).expirations });
  await api(invites, 'PATCH', { email: 'lecteur-a@example.test', expiresOn: day(30) });
  check('date moved forward: the same session opens the portal again', (await welcome()).open, { expiresOn: day(30) });
  await api(invites, 'DELETE', { email: 'lecteur-a@example.test' });
  check('manual revocation closes the session at once', !(await welcome()).open);
  note('step 5 done');
} catch (error) {
  note('FAILED', { message: error.message, serverLog: serverLog.slice(-2000) });
  process.exitCode = 1;
} finally {
  await browser?.close();
  server.kill();
  smtp.close();
  writeFileSync(path.join(out, 'replay.json'), JSON.stringify({ log, checks, mails: mails.map(m => ({ to: m.to, at: m.at })) },
    null, 2) + '\n');
  const failed = checks.filter(c => !c.ok);
  console.log(JSON.stringify({ summary: `${checks.length - failed.length}/${checks.length} checks passed`,
    completed: process.exitCode !== 1,
    failed: failed.map(c => c.name) }));
  if (failed.length) process.exitCode = 1;
}
