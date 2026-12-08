/**
 * Consignes MCP : le coffre des fichiers de consignes du projet, un par serveur MCP (`tools instructions`). Chacun dit à
 * l'agent ce qu'il peut faire sur le serveur, ce qu'il n'y fait jamais et ce qu'il demande d'abord ; `tools apply`
 * refuse un serveur réel sans consignes complètes. La page lit, crée le modèle et écrit par la commande (#572). Un
 * fichier modifié après son acceptation attend qu'une personne l'accepte à son terminal : la page y renvoie (#589).
 * Les outils interdits par leur nom deviennent des règles de l'hôte, écrites par `host apply` (#588).
 */
import { useState } from 'react';
import { Badge, Button, Empty, Notice, Panel, TextArea, TextField } from '@/shared/ui/core';
import { Dialog } from '@/shared/ui/overlay';
import type { Tone } from '@/shared/tone';
import { useAction, useCli } from '../query';
import { Q, TableBox } from '../parts';
import type { McpServer, McpVault } from '../types';

const CONNECTION: Record<McpServer['connection'], string> = {
  live: 'Serveur réel',
  mock: 'Simulation',
  'by-hand': 'Écrit à la main',
  none: 'Fichier seul',
};
const STATE: Record<McpServer['state'], [string, Tone]> = {
  ready: ['Complètes', 'success'],
  changed: ['Modifiées', 'warning'],
  incomplete: ['À compléter', 'warning'],
  missing: ['Absentes', 'danger'],
};
const FILL = '[to fill]';

function StateBadge({ server }: { server: McpServer }) {
  const [label, tone] = STATE[server.state];
  return (
    <Badge tone={server.required || server.state === 'ready' ? tone : 'muted'}>{server.required ? label : `${label} (facultatives)`}</Badge>
  );
}

export function McpInstructions() {
  const vault = useCli<McpVault>(['tools', 'instructions', '--json']);
  const [open, setOpen] = useState<string | null>(null);
  const [name, setName] = useState('');
  const { act, busy } = useAction();
  const start = async () => {
    const done = await act(['tools', 'instructions', name.trim(), '--init', '--json'], { success: 'Modèle de consignes créé' });
    const key = done ? (JSON.parse(done.stdout) as McpServer).key : null;
    if (key) {
      setName('');
      setOpen(key);
    }
  };
  return (
    <div className="page-grid">
      <Notice tone="info">
        L’agent lit les consignes d’un serveur MCP avant de l’appeler : ce qu’il peut y faire, ce qu’il n’y fait jamais, ce qu’il demande
        d’abord. Un serveur réel sans consignes complètes ne se branche pas, et l’agent ne l’appelle pas. Les simulations n’en exigent pas.
      </Notice>
      <Q q={vault}>
        {(v) => {
          const waiting = v.servers.filter((s) => !s.usable && s.state !== 'changed');
          const changed = v.servers.filter((s) => s.required && s.state === 'changed');
          return (
            <>
              {waiting.length > 0 && (
                <Notice tone="warn" title={`${waiting.length} serveur(s) sans consignes complètes`}>
                  L’agent ne les appelle pas : {waiting.map((s) => s.key).join(', ')}.
                </Notice>
              )}
              {changed.length > 0 && (
                <Notice tone="warn" title={`${changed.length} serveur(s) aux consignes modifiées`}>
                  L’agent demande à la personne avant de les appeler : {changed.map((s) => s.key).join(', ')}. Une personne relit le fichier
                  et l’accepte dans son terminal.
                </Notice>
              )}
              <Panel title={`Coffre des consignes : ${v.servers.length} serveur(s)`}>
                {v.servers.length === 0 ? (
                  <Empty title="Aucun serveur MCP dans ce projet">Écris les consignes d’un serveur avant de le brancher.</Empty>
                ) : (
                  <TableBox label="Serveurs MCP et leurs consignes">
                    <table className="data compact">
                      <thead>
                        <tr>
                          <th>Serveur</th>
                          <th>Branchement</th>
                          <th>Outils</th>
                          <th>Consignes</th>
                          <th>
                            <span className="sr-only">Ouvrir</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {v.servers.map((s) => (
                          <tr key={s.key}>
                            <td lang="en">
                              <strong>{s.key}</strong>
                            </td>
                            <td className="small">{CONNECTION[s.connection]}</td>
                            <td className="small" lang="en">
                              {s.covers.join(', ') || s.files.join(', ') || '—'}
                            </td>
                            <td>
                              <StateBadge server={s} />
                            </td>
                            <td>
                              <Button size="small" onClick={() => setOpen(s.key)}>
                                Ouvrir
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </TableBox>
                )}
              </Panel>
            </>
          );
        }}
      </Q>
      <Panel title="Consignes d’un nouveau serveur">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            if (name.trim()) void start();
          }}
        >
          <TextField
            label="Outil ou serveur"
            hint="Le nom d’un outil du registre (jira) ou d’un serveur MCP (atlassian-rovo)."
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Button type="submit" variant="primary" disabled={!name.trim()} busy={busy !== null}>
            Créer le modèle
          </Button>
        </form>
      </Panel>
      <ServerDialog name={open} onClose={() => setOpen(null)} />
    </div>
  );
}

const lines = (text: string) =>
  text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
const own = (items: string[]) => items.filter((item) => !item.includes(FILL)).join('\n');

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <>
      <h3 className="h-sub">{title}</h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </>
  );
}

function ServerDialog({ name, onClose }: { name: string | null; onClose: () => void }) {
  const server = useCli<McpServer>(name ? ['tools', 'instructions', name, '--json'] : null);
  const [editing, setEditing] = useState(false);
  const close = () => {
    setEditing(false);
    onClose();
  };
  return (
    <Dialog open={!!name} onClose={close} wide title={name ? `Consignes de ${name}` : ''}>
      <Q q={server}>
        {(s) => (editing ? <Editor server={s} onDone={() => setEditing(false)} /> : <Shown server={s} onEdit={() => setEditing(true)} />)}
      </Q>
    </Dialog>
  );
}

function Shown({ server: s, onEdit }: { server: McpServer; onEdit: () => void }) {
  const { act, busy } = useAction();
  return (
    <div className="stack">
      <p className="small">
        {CONNECTION[s.connection]}
        {s.covers.length > 0 && <span lang="en"> pour {s.covers.join(', ')}</span>}. Fichier <code>{s.path}</code> <StateBadge server={s} />
      </p>
      {s.problems.length > 0 && (
        <Notice tone="warn" title="Ce qui manque">
          <ul lang="en">
            {s.problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </Notice>
      )}
      {s.state === 'changed' && (
        <Notice tone="warn" title="Consignes modifiées depuis leur acceptation">
          L’agent demande à la personne avant d’appeler ce serveur. Une personne relit le fichier et l’accepte dans son terminal :
          l’interface n’enregistre pas cette acceptation.
          <div className="row">
            <Button
              busy={busy !== null}
              onClick={() => void act(['tools', 'instructions', s.key, '--accept'], { success: 'Consignes acceptées' })}
            >
              Accepter au terminal
            </Button>
          </div>
        </Notice>
      )}
      {s.state === 'ready' || s.state === 'changed' ? (
        <>
          <h3 className="h-sub">Objet</h3>
          <p>{s.purpose}</p>
          <List title="Autorisé" items={s.allowed} />
          <List title="Interdit" items={s.forbidden} />
          <List title="Outils interdits par leur nom" items={s.forbidden_tools} />
          {(s.host_rules ?? []).map((rule) => (
            <p key={rule.host} className="small">
              {rule.refused.length > 0 && (
                <>
                  <span lang="en">{rule.host}</span> refuse <span lang="en">{rule.refused.join(', ')}</span>.{' '}
                </>
              )}
              {rule.not_refused.length > 0 && (
                <>
                  <span lang="en">{rule.host}</span> ne refuse pas encore <span lang="en">{rule.not_refused.join(', ')}</span> : ce sont des
                  consignes (<span lang="en">{rule.next}</span>).
                </>
              )}
            </p>
          ))}
          <List title="Demander d’abord" items={s.ask_first} />
          {s.notes && (
            <>
              <h3 className="h-sub">Notes</h3>
              <p className="pre-wrap">{s.notes}</p>
            </>
          )}
        </>
      ) : s.required ? (
        <p className="small">Tant que ces consignes ne sont pas complètes, l’agent n’appelle pas ce serveur.</p>
      ) : null}
      <div className="row">
        {s.state === 'missing' && (
          <Button
            busy={busy !== null}
            onClick={() => void act(['tools', 'instructions', s.key, '--init'], { success: 'Modèle de consignes créé' })}
          >
            Créer le modèle
          </Button>
        )}
        <Button variant="primary" onClick={onEdit}>
          {s.state === 'missing' ? 'Écrire les consignes' : 'Modifier'}
        </Button>
      </div>
    </div>
  );
}

function Editor({ server: s, onDone }: { server: McpServer; onDone: () => void }) {
  const [values, setValues] = useState({
    purpose: s.purpose.includes(FILL) ? '' : s.purpose,
    allowed: own(s.allowed),
    forbidden: own(s.forbidden),
    forbidden_tools: s.forbidden_tools.join('\n'),
    ask_first: own(s.ask_first),
    notes: s.notes,
  });
  const { act, busy } = useAction();
  const set = (key: keyof typeof values) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [key]: e.target.value }));
  const missing = !values.purpose.trim() || !lines(values.allowed).length || !lines(values.forbidden).length;
  const save = async () => {
    const sections = {
      purpose: values.purpose.trim(),
      allowed: lines(values.allowed),
      forbidden: lines(values.forbidden),
      forbidden_tools: lines(values.forbidden_tools),
      ask_first: lines(values.ask_first),
      notes: values.notes.trim(),
    };
    const done = await act(['tools', 'instructions', s.key, '--file', '@upload:consignes.json'], {
      uploads: { 'consignes.json': JSON.stringify(sections) },
      success: 'Consignes enregistrées',
    });
    if (done) onDone();
  };
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        if (!missing) void save();
      }}
    >
      <TextArea
        label="Objet"
        hint="Pourquoi l’équipe branche ce serveur."
        rows={2}
        value={values.purpose}
        onChange={set('purpose')}
        required
      />
      <TextArea
        label="Autorisé"
        hint="Ce que l’agent peut y faire, une ligne par point."
        rows={4}
        value={values.allowed}
        onChange={set('allowed')}
        required
      />
      <TextArea
        label="Interdit"
        hint="Ce que l’agent n’y fait jamais, une ligne par point."
        rows={4}
        value={values.forbidden}
        onChange={set('forbidden')}
        required
      />
      <TextArea
        label="Outils interdits"
        hint="Le nom exact de chaque outil du serveur que l’hôte refuse, une ligne par outil (create_issue). Facultatif."
        rows={2}
        value={values.forbidden_tools}
        onChange={set('forbidden_tools')}
      />
      <TextArea
        label="Demander d’abord"
        hint="Ce que l’agent demande à la personne avant de le faire, une ligne par point. Facultatif."
        rows={3}
        value={values.ask_first}
        onChange={set('ask_first')}
      />
      <TextArea label="Notes" hint="Facultatif." rows={2} value={values.notes} onChange={set('notes')} />
      <p className="tiny muted">Jamais de jeton ni de mot de passe : ils restent dans l’environnement de chaque personne.</p>
      <div className="row">
        <Button type="submit" variant="primary" disabled={missing} busy={busy !== null}>
          Enregistrer
        </Button>
        <Button type="button" onClick={onDone}>
          Annuler
        </Button>
      </div>
    </form>
  );
}
