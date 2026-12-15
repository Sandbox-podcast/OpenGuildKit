import { useEffect, useRef, useState } from 'react';
import { Badge, Button, Notice, Panel, TextArea } from '@/shared/ui/core';
import { Dialog } from '@/shared/ui/overlay';
import { norm } from '@/shared/text';
import { toast } from '@/shared/ui/toast';
import { cliMessage, run, terminalCommand } from '../api';
import { useProfile } from '../data';
import { invalidate, showTerminal, useAction, useCli } from '../query';
import { ExternalLink, JsonDetails, Pre, Q, TableBox } from '../parts';
import { errorText } from '../refusals';
import type { Connection } from './Arsenal';
import type { MockListing, Tool } from '../types';

/* ------------------------------------------------------------------ tools */

const HOSTS = ['claude-code', 'codex'];

export function Tools() {
  const tools = useCli<Tool[]>(['tools', 'list', '--json']);
  const recommended = useCli<{
    tools: { id: string; title: string; named: boolean; signals: string[]; servers: string[]; mock: boolean }[];
    unknown: string[];
  }>(['tools', 'recommend', '--json']);
  const status = useCli<Connection[]>(['tools', 'status', '--json']);
  const search = useRef<HTMLInputElement>(null);
  const target = useRef<HTMLSelectElement>(null);
  const profile = useProfile();
  const [q, setQ] = useState('');
  const [category, setCategory] = useState('');
  const [onlyMocks, setOnlyMocks] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  const [host, setHost] = useState('');
  const [mock, setMock] = useState(true);
  const [plan, setPlan] = useState<{ text: string; lang: 'en' | 'fr'; preview?: string } | null>(null);
  const [planning, setPlanning] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [call, setCall] = useState<string | null>(null);
  const { act, busy } = useAction();
  const categories = [...new Set((tools.data ?? []).map((t) => t.category))].sort();
  const shown = (tools.data ?? []).filter(
    (t) =>
      (!category || t.category === category) &&
      (!onlyMocks || t.mock) &&
      (!q || norm(`${t.id} ${t.title} ${t.vendor} ${t.summary} ${t.brains.join(' ')}`).includes(norm(q))),
  );
  const hostArgs = host ? ['--host', host] : [];
  const toggle = (id: string) => {
    setPlan(null);
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  };
  const [applying, setApplying] = useState(false);
  const locked = applying || planning || busy !== null || profile.loading;
  const destination = host || profile.data?.host || 'hôte du profil';
  const reset = () => {
    setQ('');
    setCategory('');
    setOnlyMocks(false);
    search.current?.focus();
  };
  // tools apply exits 0 when every tool is connected, 2 when some are and others are not, 1 when none could be.
  const apply = async () => {
    const argv = ['tools', 'apply', ...picked, ...hostArgs, ...(mock ? ['--mock'] : [])];
    if (!mock) {
      showTerminal({
        title: 'Serveurs réels : à faire dans ton terminal',
        why: 'Un serveur MCP réel accède aux données de l’entreprise : la personne relit le plan et répond oui dans son terminal. L’interface n’écrit que des simulations.',
        command: terminalCommand(argv),
      });
      return;
    }
    setApplying(true);
    setPlan(null);
    try {
      const result = await run(argv, undefined, { allowFailure: true, raw: true });
      const last = (result.stdout.trim().split('\n').at(-1) ?? '').slice(0, 200);
      if (result.code === 0) toast({ tone: 'success', title: 'Configuration de l’hôte écrite', text: last || undefined, lang: 'en' });
      else if (result.code === 2)
        toast({ tone: 'warning', title: 'Configuration écrite en partie', text: last || cliMessage(result).slice(0, 200), lang: 'en' });
      else toast({ tone: 'danger', title: 'Rien n’a été connecté', text: (last || cliMessage(result)).slice(0, 240), lang: 'en' });
      setPlan({ text: result.stdout || cliMessage(result), lang: 'en' });
    } catch (e) {
      const shown = errorText(e as Error);
      toast({ tone: 'danger', title: 'Commande refusée', text: shown.text.slice(0, 240), lang: shown.lang });
    } finally {
      setApplying(false);
      invalidate('project');
    }
  };
  const doPlan = async () => {
    setPlanning(true);
    setPlan(null);
    try {
      setPlan({
        text: (
          await run(['tools', 'plan', ...picked, ...hostArgs, ...(mock ? ['--mock'] : [])], undefined, {
            raw: true,
            readOnly: true,
          })
        ).stdout,
        preview: destination,
        lang: 'en',
      });
    } catch (e) {
      const shown = errorText(e as Error);
      setPlan({ text: shown.text, lang: shown.lang ?? 'fr' });
    } finally {
      setPlanning(false);
    }
  };

  return (
    <div className="page-grid">
      <div className="grid-2">
        <Panel title="Recommandés pour ce projet">
          <Q q={recommended} label="Recherche des outils du projet">
            {(r) =>
              r.tools.length === 0 ? (
                <p className="muted">Aucun outil reconnu dans le profil ou le dépôt.</p>
              ) : (
                <ul className="plain stack tight">
                  {r.tools.map((t) => (
                    <li key={t.id} className="row between">
                      <span>
                        <strong>{t.title}</strong>{' '}
                        <span className="tiny muted">{t.named ? 'nommé dans le profil' : t.signals.join(', ')}</span>
                      </span>
                      <span className="row">
                        {t.mock && <Badge tone="ai">simulable</Badge>}
                        <Button size="small" disabled={locked} onClick={() => toggle(t.id)}>
                          {picked.includes(t.id) ? 'Désélectionner' : 'Choisir'} <span className="sr-only">{t.title}</span>
                        </Button>
                      </span>
                    </li>
                  ))}
                </ul>
              )
            }
          </Q>
          {recommended.data?.unknown.length ? (
            <p className="tiny muted">Inconnus du registre : {recommended.data.unknown.join(', ')}</p>
          ) : null}
        </Panel>
        <Panel title="Connexions enregistrées">
          <Q q={status} label="Vérification des connexions">
            {(s) =>
              s.length === 0 ? (
                <p className="muted">Aucune connexion. Choisis des outils, vérifie le plan, puis écris la configuration de l’hôte.</p>
              ) : (
                <>
                  <ul className="plain stack tight">
                    {s.map((c) => (
                      <li key={`${c.host}:${c.key}`} className="row between small">
                        <span>
                          <strong>{c.key}</strong> · {c.host}
                        </span>
                        {c.reason || !c.configured || c.changed ? (
                          <Badge tone="warning">{c.changed ? 'Modifiée' : 'Non configurée'}</Badge>
                        ) : c.missing_env.length ? (
                          <Badge tone="warning">Variables manquantes : {c.missing_env.join(', ')}</Badge>
                        ) : (
                          <Badge tone="success">{c.mode === 'mock' ? 'Simulation' : 'Serveur réel'}</Badge>
                        )}
                      </li>
                    ))}
                  </ul>
                  <JsonDetails data={s} label={`${s.length} connexion(s)`} />
                </>
              )
            }
          </Q>
        </Panel>
      </div>
      <Panel title={`Registre : ${tools.data?.length ?? '…'} outils`}>
        <div className="toolbar">
          <input
            className="input"
            ref={search}
            type="search"
            placeholder="Outil, éditeur, expertise…"
            aria-label="Rechercher un outil"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select className="input" aria-label="Catégorie" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">Toutes les catégories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <label className="row small">
            <input type="checkbox" checked={onlyMocks} onChange={(e) => setOnlyMocks(e.target.checked)} /> Avec une simulation
          </label>
        </div>
        <Q q={tools} label="Chargement du registre">
          {(list) => (
            <>
              <div className="row between">
                <span className="small muted" role="status">
                  {shown.length ? `${shown.length} sur ${list.length}` : 'Aucun outil trouvé'} · Sélection : {picked.length}
                </span>
                {(q || category || onlyMocks) && (
                  <Button size="small" onClick={reset}>
                    Effacer les filtres
                  </Button>
                )}
                {picked.length > 0 && (
                  <Button size="small" disabled={locked} onClick={() => target.current?.focus()}>
                    Configurer la sélection
                  </Button>
                )}
              </div>
              {shown.length > 0 && (
                <TableBox label="Registre des outils" tall>
                  <table className="data compact">
                    <thead>
                      <tr>
                        <th>Outil</th>
                        <th className="num">MCP</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {shown.map((t) => (
                        <tr key={t.id} className={picked.includes(t.id) ? 'selected' : undefined}>
                          <td>
                            <label className="row">
                              <input
                                type="checkbox"
                                aria-label={`Choisir ${t.title}`}
                                disabled={locked}
                                checked={picked.includes(t.id)}
                                onChange={() => toggle(t.id)}
                              />
                              <strong lang="en">{t.title}</strong>
                            </label>
                            <span className="tiny muted" lang="en">
                              {t.vendor} · {t.category}
                            </span>
                            <details className="small">
                              <summary>
                                Détails<span className="sr-only"> de {t.title}</span>
                              </summary>
                              <p lang="en">{t.summary}</p>
                              <span className="tiny muted">Expertises : {t.brains.join(', ') || '—'}</span>
                            </details>
                          </td>
                          <td className="num small">
                            {t.servers.length}
                            <span className="sr-only"> serveurs MCP</span>
                          </td>
                          <td>
                            {t.mock && (
                              <Button size="small" onClick={() => setCall(t.id)}>
                                Essayer<span className="sr-only"> la simulation {t.title}</span>
                              </Button>
                            )}
                            {t.homepage && (
                              <ExternalLink href={t.homepage} className="target-link">
                                Site<span className="sr-only"> de {t.title}</span>
                              </ExternalLink>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </TableBox>
              )}
            </>
          )}
        </Q>
      </Panel>
      {picked.length > 0 && (
        <Panel title="Configurer la sélection" tone="ai">
          <p className="small">{picked.join(', ')}</p>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="host">Hôte de l’agent</label>
              <select
                ref={target}
                id="host"
                className="input"
                value={host}
                disabled={locked}
                onChange={(e) => {
                  setHost(e.target.value);
                  setPlan(null);
                }}
              >
                <option value="">Profil : {profile.data?.host || 'hôte par défaut'}</option>
                {HOSTS.map((h) => (
                  <option key={h} value={h}>
                    {h}
                  </option>
                ))}
              </select>
            </div>
            <label className="row small">
              <input
                type="checkbox"
                checked={mock}
                disabled={locked}
                onChange={(e) => {
                  setMock(e.target.checked);
                  setPlan(null);
                }}
              />{' '}
              Simulations locales (données synthétiques, sans réseau ni compte)
            </label>
          </div>
          {!mock && (
            <Notice tone="warn">
              Serveurs réels : vérifie les <a href="#/forge/consignes">consignes MCP</a>. La connexion se confirme dans ton terminal.
            </Notice>
          )}
          <div role="status">
            {plan && (!plan.preview || plan.preview === destination) && <Pre text={plan.text} lang={plan.lang} />}
            {planning && 'Préparation du plan…'}
            {applying && 'Écriture de la configuration…'}
          </div>
          <div className="row">
            <Button
              variant={plan?.preview === destination ? undefined : 'primary'}
              disabled={locked}
              busy={planning}
              onClick={() => void doPlan()}
            >
              Voir le plan
            </Button>
            {plan?.preview === destination && (
              <Button variant="primary" disabled={locked} onClick={() => void apply()}>
                {mock ? 'Écrire la configuration' : 'Voir la commande'}
              </Button>
            )}
            <Button variant="ghost" disabled={locked} busy={busy !== null} onClick={() => setRemoving(true)}>
              Retirer les connexions
            </Button>
          </div>
        </Panel>
      )}
      <Dialog
        open={removing}
        title="Retirer les connexions ?"
        onClose={() => setRemoving(false)}
        footer={
          <>
            <Button onClick={() => setRemoving(false)}>Annuler</Button>
            <Button
              variant="danger"
              disabled={locked}
              onClick={() => {
                setRemoving(false);
                setPlan(null);
                void act(['tools', 'remove', ...picked, ...hostArgs], { success: 'Connexions retirées' });
              }}
            >
              Confirmer le retrait
            </Button>
          </>
        }
      >
        <p>
          Cette action modifie la configuration de {destination} pour : {picked.join(', ')}.
        </p>
        <p>
          Un serveur partagé peut aussi donner accès à d’autres outils. Pour changer la sélection sans retirer de connexion, décoche les
          outils dans le registre.
        </p>
      </Dialog>
      <MockConsole id={call} onClose={() => setCall(null)} />
    </div>
  );
}

/** The console of a mock: its tools come from `tools call ID --json`, each with its arguments and a working example. */
function MockConsole({ id, onClose }: { id: string | null; onClose: () => void }) {
  const listing = useCli<MockListing>(id ? ['tools', 'call', id, '--json'] : null);
  const [name, setName] = useState('');
  const [args, setArgs] = useState('{}');
  const [answer, setAnswer] = useState<{ text: string; failed: boolean } | null>(null);
  useEffect(() => {
    setName('');
    setArgs('{}');
    setAnswer(null);
  }, [id]);
  const pick = (tool: string) => {
    setName(tool);
    const example = listing.data?.tools.find((t) => t.name === tool)?.example;
    if (example) setArgs(JSON.stringify(example));
  };
  return (
    <Dialog open={!!id} onClose={onClose} wide title={`Simulation ${id ?? ''}`} footer={<Button onClick={onClose}>Fermer</Button>}>
      <p className="small muted">
        La simulation répond avec des données synthétiques : un portail de support fictif, ses tickets, ses alertes. Aucun réseau, aucun
        compte.
      </p>
      <Q q={listing}>
        {(l) => (
          <>
            <p className="small" lang="en">
              {l.instructions}
            </p>
            {l.generic && (
              <p className="tiny muted">
                Données d’exemple génériques, pas celles de ton projet : <code>openguildkit tools scenario</code> écrit les tiennes.
              </p>
            )}
            <ul className="small">
              {l.tools.map((t) => (
                <li key={t.name}>
                  <code>{t.name}</code> ({t.read_only ? 'lecture' : 'écriture simulée'}) : <span lang="en">{t.description}</span>{' '}
                  <span className="tiny muted block mono">{t.arguments}</span>
                </li>
              ))}
            </ul>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="mock-name">Outil de la simulation</label>
                <select id="mock-name" className="input" value={name} onChange={(e) => pick(e.target.value)}>
                  <option value="">Choisir…</option>
                  {l.tools.map((t) => (
                    <option key={t.name} value={t.name}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>
              <TextArea label="Arguments (JSON)" value={args} onChange={(e) => setArgs(e.target.value)} rows={2} />
            </div>
          </>
        )}
      </Q>
      <Button
        variant="primary"
        disabled={!name}
        onClick={() =>
          void run(['tools', 'call', id!, name, '--args', args], undefined, { raw: true, allowFailure: true })
            .then((r) => setAnswer({ text: r.code === 0 ? r.stdout : cliMessage(r), failed: r.code !== 0 }))
            .catch((e: Error) => setAnswer({ text: e.message, failed: true }))
        }
      >
        Appeler
      </Button>
      {answer && <Pre text={answer.text} />}
    </Dialog>
  );
}
