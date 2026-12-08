// @vitest-environment happy-dom
import { afterEach, describe, expect, it } from 'vitest';
import { McpInstructions } from '@/project/views/McpInstructions';
import type { McpServer } from '@/project/types';
import { button, cleanup, click, fakeApi, field, mount, type, wait } from './harness';

afterEach(cleanup);

const server = (key: string, extra: Partial<McpServer>): McpServer => ({
  key,
  connection: 'live',
  required: true,
  usable: false,
  hosts: ['claude-code'],
  covers: [],
  files: [],
  path: `.openguildkit/mcp/${key}.md`,
  state: 'missing',
  problems: [],
  purpose: '',
  allowed: [],
  forbidden: [],
  forbidden_tools: [],
  ask_first: [],
  notes: '',
  ...extra,
});
const rovo = server('atlassian-rovo', {
  covers: ['jira', 'confluence'],
  state: 'ready',
  usable: true,
  purpose: 'Citer les tickets SUP.',
  allowed: ['Lire les tickets du projet SUP'],
  forbidden: ['Supprimer un ticket'],
});
const ours = server('ours', { connection: 'by-hand', files: ['.mcp.json'] });
const slack = server('slack', { connection: 'mock', required: false, usable: true, covers: ['slack'] });
const started = server('sentry-remote', {
  state: 'incomplete',
  purpose: '[to fill] Why the team connects this server.',
  allowed: ['[to fill] What the agent may do there.'],
  forbidden: ['[to fill] What the agent never does there.'],
  problems: ['The section Purpose still holds [to fill].'],
});

describe('Consignes MCP', () => {
  /** Issue #572: the vault lists each server with the state of its instructions, and names those the agent leaves alone. */
  it('lists every server and warns about those without complete instructions', async () => {
    await fakeApi({
      'tools instructions --json': { folder: '.openguildkit/mcp', servers: [rovo, ours, slack] },
      'tools instructions atlassian-rovo': rovo,
    });
    const { container } = await mount(<McpInstructions />);
    await wait(10);
    expect(container.querySelectorAll('tbody tr')).toHaveLength(3);
    expect(container.textContent).toContain('L’agent ne les appelle pas : ours.');
    expect(container.textContent).toContain('Absentes (facultatives)');
    await click(container.querySelectorAll<HTMLButtonElement>('tbody button')[0]!);
    await wait(10);
    expect(document.body.textContent).toContain('Lire les tickets du projet SUP');
    expect(document.body.textContent).toContain('Supprimer un ticket');
  });

  /** Issue #589: a file changed since a person accepted it shows as changed, and accepting it goes to the terminal. */
  it('shows changed instructions and sends their acceptance to the terminal', async () => {
    const changed: McpServer = {
      ...rovo,
      state: 'changed',
      usable: false,
      problems: ['The file changed since a person accepted it: they read it and accept it at their terminal.'],
    };
    const api = await fakeApi({
      'tools instructions --json': { folder: '.openguildkit/mcp', servers: [changed] },
      'tools instructions atlassian-rovo --json': changed,
      'tools instructions atlassian-rovo --accept': changed,
    });
    const { container } = await mount(<McpInstructions />);
    await wait(10);
    expect(container.textContent).toContain('Modifiées');
    expect(container.textContent).toContain('L’agent demande à la personne avant de les appeler : atlassian-rovo.');
    expect(container.textContent).not.toContain('serveur(s) sans consignes complètes');
    await click(button(container, 'Ouvrir'));
    await wait(10);
    expect(document.body.textContent).toContain('Consignes modifiées depuis leur acceptation');
    expect(document.body.textContent).toContain('Supprimer un ticket');
    await click(button(document.body, 'Accepter au terminal'));
    await wait(10);
    expect(api.sent('tools instructions atlassian-rovo --accept')).toEqual(['tools instructions atlassian-rovo --accept']);
  });

  /** Issue #572: the page writes the sections through tools instructions --file, never the file itself. */
  it('edits a starting file and sends the sections as JSON', async () => {
    let sentSections: unknown = null;
    const api = await fakeApi({
      'tools instructions --json': { folder: '.openguildkit/mcp', servers: [started] },
      'tools instructions sentry-remote --json': started,
      'tools instructions sentry-remote --file': (_: string[], uploads: Record<string, string>) => {
        sentSections = JSON.parse(uploads['consignes.json']!);
        return { ...started, state: 'ready' };
      },
    });
    const { container } = await mount(<McpInstructions />);
    await wait(10);
    await click(button(container, 'Ouvrir'));
    await wait(10);
    await click(button(document.body, 'Modifier'));
    expect(field(document.body, 'Objet').value).toBe('');
    await type(field(document.body, 'Objet'), 'Lire les erreurs.');
    await type(field(document.body, 'Autorisé'), 'Lire les issues\n\nChercher une erreur');
    await type(field(document.body, 'Interdit'), 'Résoudre une issue');
    await click(button(document.body, 'Enregistrer'));
    await wait(10);
    expect(api.sent('tools instructions sentry-remote --file')).toEqual(['tools instructions sentry-remote --file @upload:consignes.json']);
    expect(sentSections).toEqual({
      purpose: 'Lire les erreurs.',
      allowed: ['Lire les issues', 'Chercher une erreur'],
      forbidden: ['Résoudre une issue'],
      forbidden_tools: [],
      ask_first: [],
      notes: '',
    });
  });

  /** Issue #588: the tools forbidden by name, which host apply makes the host refuse, are shown and edited. */
  it('shows which forbidden tools the host refuses and sends the list it edits', async () => {
    let sentSections: Record<string, unknown> = {};
    const ruled: McpServer = {
      ...rovo,
      forbidden_tools: ['createJiraIssue', 'deleteJiraIssue'],
      host_rules: [
        {
          host: 'claude-code',
          refused: ['createJiraIssue'],
          not_refused: ['deleteJiraIssue'],
          next: 'openguildkit host apply writes their deny rules',
        },
      ],
    };
    await fakeApi({
      'tools instructions --json': { folder: '.openguildkit/mcp', servers: [ruled] },
      'tools instructions atlassian-rovo --json': ruled,
      'tools instructions atlassian-rovo --file': (_: string[], uploads: Record<string, string>) => {
        sentSections = JSON.parse(uploads['consignes.json']!);
        return ruled;
      },
    });
    const { container } = await mount(<McpInstructions />);
    await wait(10);
    await click(button(container, 'Ouvrir'));
    await wait(10);
    expect(document.body.textContent).toContain('claude-code refuse createJiraIssue.');
    expect(document.body.textContent).toContain('ne refuse pas encore deleteJiraIssue');
    await click(button(document.body, 'Modifier'));
    expect(field(document.body, 'Outils interdits').value).toBe('createJiraIssue\ndeleteJiraIssue');
    await type(field(document.body, 'Outils interdits'), 'createJiraIssue');
    await click(button(document.body, 'Enregistrer'));
    await wait(10);
    expect(sentSections.forbidden_tools).toEqual(['createJiraIssue']);
  });

  /** Issue #572: a new server starts from the file tools instructions --init writes. */
  it('starts the file of a new server from a tool name', async () => {
    const api = await fakeApi({
      'tools instructions --json': { folder: '.openguildkit/mcp', servers: [] },
      'tools instructions jira --init --json': { ...started, key: 'atlassian-rovo' },
      'tools instructions atlassian-rovo --json': { ...started, key: 'atlassian-rovo' },
    });
    const { container } = await mount(<McpInstructions />);
    await wait(10);
    expect(container.textContent).toContain('Aucun serveur MCP dans ce projet');
    await type(field(container, 'Outil ou serveur'), 'jira');
    await click(button(container, 'Créer le modèle'));
    await wait(10);
    expect(api.sent('tools instructions jira')).toEqual(['tools instructions jira --init --json']);
    expect(document.body.textContent).toContain('Consignes de atlassian-rovo');
  });
});
