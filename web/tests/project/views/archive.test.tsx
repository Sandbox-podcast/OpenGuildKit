// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { Observatory } from '@/project/views/Observatory';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const archived = { by: 'CM', reason: 'Saisi par erreur', date: '2026-12-09' };
const source = { ref: 'Notes d’appel', date: '2026-11-02' };
const dossier = (id: string, extra: Record<string, unknown> = {}) => ({
  id,
  title: `Dossier ${id}`,
  market: 'Éditeurs B2B',
  audience: 'Support',
  feature: 'Statut',
  competitors: [
    { id: 'vendor-a', name: 'Vendor A', kind: 'direct' },
    { id: 'vendr-a', name: 'Vendr A', kind: 'direct', archived },
  ],
  observations: [
    { id: 'status-page', competitor: 'vendor-a', claim: 'Un statut par demande.', source },
    { id: 'tracteurs', competitor: 'vendor-a', claim: 'Vend des tracteurs.', source, archived },
    { id: 'typo-page', competitor: 'vendr-a', claim: 'Une page de statut.', source },
  ],
  unknowns: [],
  ...extra,
});
const files = {
  '.openguildkit/project.json': JSON.stringify({ name: 'Portail support', research: 'public-sources' }),
  '.openguildkit/market/portals.json': JSON.stringify(dossier('portals')),
  '.openguildkit/market/doublon.json': JSON.stringify(dossier('doublon', { archived })),
};
const commands = {
  'market due': { dossiers: [{ dossier: 'portals', due: [], paused: false }], archived: ['doublon'], due: [] },
  'market check': { dossier: 'portals', gaps: [] },
  'market archive': {},
  'task list': [],
  check: {},
  'alerts list': {},
  'docs share list': [],
  update: {},
  'host check': [],
};

describe('archiving in the Observatoire', () => {
  /** Issue #618: a dossier, a competitor or an observation entered by mistake stayed for ever; archived, it leaves the lists. */
  it('leaves out an archived dossier, competitor and observation, and archives a competitor under the person’s name', async () => {
    const api = await fakeApi(commands, files);
    const { container } = await mount(<Observatory />);
    await wait();
    await wait();
    const nav = container.querySelector('nav[aria-label="Dossiers"]')!.textContent;
    expect(nav).toContain('portals');
    expect(nav).not.toContain('doublon');
    // The cards of the lists; the archived entries stay readable under « Archivés », folded.
    const cards = [...container.querySelectorAll('li.card')].map((li) => li.textContent).join(' | ');
    expect(cards).toContain('Vendor A');
    expect(cards).not.toContain('Vendr A');
    expect(cards).toContain('Un statut par demande.');
    expect(cards).not.toContain('Vend des tracteurs.');
    expect(cards).not.toContain('Une page de statut.');
    expect(container.querySelector('details')!.textContent).toContain('Vendr A — Saisi par erreur');
    await click(container.querySelector<HTMLButtonElement>('button[aria-label="Archiver Vendor A"]')!);
    await type(field(container, 'Qui archive'), 'CM');
    await type(field(container, 'Motif'), 'Doublon de Vendor B');
    await click(button(container, 'Archiver'));
    expect(api.sent('market archive')).toEqual(['market archive portals --competitor vendor-a --by CM --reason Doublon de Vendor B']);
  });
});
