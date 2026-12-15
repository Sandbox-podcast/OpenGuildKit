/** Tâches: every task of the project by state, a new task, and the sheet of one task with its next step. */
import { useMemo, useRef, useState } from 'react';
import { navigate, setQuery, useRoute } from '@/shared/router';
import { Badge, Button, Empty, KV, Notice, Panel, TextArea, TextField } from '@/shared/ui/core';
import { Dialog } from '@/shared/ui/overlay';
import { Icon } from '@/shared/pixel/icons';
import { norm } from '@/shared/text';
import type { Tone } from '@/shared/tone';
import { projectPath } from '../api';
import { useBrainTitles, useProfile, useTasks, boardTitle } from '../data';
import { useAction, useCli } from '../query';
import {
  forgeTaskPath,
  CLOSING_GROUP,
  CONCERNS,
  DATA,
  KIND,
  RESEARCH,
  SURFACE,
  decidedBy,
  fmtDay,
  fmtWhen,
  isBlocked,
  isDecided,
  needsReconsult,
  nextLabel,
  nextLang,
  statusesOf,
  taskStatus,
  verdict,
} from '../labels';
import { En, ErrorNotice, ExternalLink, JsonDetails, Q, StepRail, TaskLink, TaskStatusBadge, UnreadableTask } from '../parts';
import { usePrefs } from '../prefs';
import { useWords } from '../words';
import type { TaskListItem, TaskRecord } from '../types';
import { Abandon } from './CouncilPasses';

const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;

export function NewQuestDialog({ open, onClose, follows }: { open: boolean; onClose: () => void; follows?: string }) {
  const tasks = useTasks();
  const [brief, setBrief] = useState('');
  const [criteria, setCriteria] = useState('');
  const [id, setId] = useState('');
  const [after, setAfter] = useState(follows ?? '');
  const [requester, setRequester] = useState('');
  // separate-requester on: task new refuses a task without the person who asked for it (OGK-TASK-016, #612).
  const needsRequester = useProfile().data?.separate_requester === true;
  const w = useWords();
  const { act, busy } = useAction();
  const idError = id && (!SLUG.test(id) || id.length > 64) ? 'Minuscules, chiffres et tirets simples, 64 caractères au plus.' : null;
  const submit = async () => {
    const argv = [
      'task',
      'new',
      '--file',
      '@upload:brief.md',
      ...(id ? ['--id', id] : []),
      ...(after ? ['--follows', after] : []),
      ...(needsRequester ? ['--requested-by', requester.trim()] : []),
      ...criteria
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
        .flatMap((line) => ['--criterion', line]),
    ];
    const result = await act(argv, { uploads: { 'brief.md': brief.trim() + '\n' }, success: 'Tâche ouverte' });
    if (result) {
      const created = result.stdout.trim().split(/\s+/).pop() ?? id;
      setBrief('');
      setCriteria('');
      setId('');
      setRequester('');
      onClose();
      navigate(`/conseil/${created}`);
    }
  };
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Ouvrir une ${w.task}`}
      footer={
        <>
          <Button onClick={onClose}>Annuler</Button>
          <Button
            variant="primary"
            busy={busy !== null}
            disabled={!brief.trim() || !!idError || (needsRequester && !requester.trim())}
            onClick={() => void submit()}
          >
            Ouvrir la {w.task}
          </Button>
        </>
      }
    >
      <p className="small muted">
        La CLI enregistre le brief tel quel, puis le Conseil le cadre avec le questionnaire. <code>openguildkit sync</code> doit être à
        jour.
      </p>
      <TextArea
        label="Ce que l’équipe doit faire"
        hint="Le besoin, sans la solution. Plusieurs lignes possibles."
        value={brief}
        onChange={(e) => setBrief(e.target.value)}
        rows={5}
        required
      />
      <details>
        <summary>Préciser le résultat attendu</summary>
        <TextArea
          label="Critères d’acceptation (facultatif)"
          hint="Un résultat vérifiable par ligne."
          value={criteria}
          onChange={(event) => setCriteria(event.target.value)}
          rows={3}
        />
      </details>
      <TextField
        label="Identifiant (facultatif)"
        hint="Par exemple request-status. Sans identifiant, la CLI en génère un."
        value={id}
        error={idError}
        onChange={(e) => setId(e.target.value.trim())}
      />
      {needsRequester && (
        <TextField
          label="Demandé par"
          hint="Initiales ou nom d’équipe de la personne qui a demandé ce travail, enregistrés dans Git. Le projet sépare demandeur et approbateur : cette personne ne pourra pas approuver la tâche."
          value={requester}
          onChange={(e) => setRequester(e.target.value)}
          required
        />
      )}
      <div className="field">
        <label htmlFor="follows">Fait suite à (facultatif)</label>
        <select id="follows" className="input" value={after} onChange={(e) => setAfter(e.target.value)}>
          <option value="">Aucune {w.task}</option>
          {(tasks.data ?? [])
            .filter((t) => isDecided(t.status))
            .map((t) => (
              <option key={t.id} value={t.id}>
                {t.id} : {(t.brief ?? '').slice(0, 60)}
              </option>
            ))}
        </select>
        <p className="hint">La consultation reprendra la décision de cette tâche.</p>
      </div>
    </Dialog>
  );
}

export function Quests() {
  const tasks = useTasks();
  const route = useRoute();
  const { mode } = usePrefs();
  const w = useWords();
  const search = useRef<HTMLInputElement>(null);
  const q = route.query.get('q') ?? '';
  const status = route.query.get('statut') ?? '';
  const owner = route.query.get('responsable') ?? '';
  const [open, setOpen] = useState(route.query.has('nouvelle'));
  const filter = norm(q.trim());
  const filtered = !!(q || owner || status);
  const items = useMemo(
    () =>
      (tasks.data ?? []).filter(
        (t) =>
          (!status || t.status === status) &&
          (!owner || t.owner === owner) &&
          (!filter || norm(`${t.id} ${t.brief} ${t.owner ?? ''} ${t.next} ${nextLabel(t.next)}`).includes(filter)),
      ),
    [tasks.data, filter, status, owner],
  );
  const owners = [...new Set((tasks.data ?? []).map((t) => t.owner).filter(Boolean))] as string[];
  const columns = statusesOf(items)
    .map((s) => ({ status: s, tasks: items.filter((t) => t.status === s) }))
    .filter((c) => c.tasks.length);
  const reset = () => {
    setQuery({ q: null, statut: null, responsable: null });
    search.current?.focus();
  };

  return (
    <div className="page-grid">
      <div className="toolbar">
        <input
          className="input"
          type="search"
          ref={search}
          placeholder={`Rechercher une ${w.task}…`}
          aria-label={`Rechercher une ${w.task}`}
          value={q}
          onChange={(e) => setQuery({ q: e.target.value })}
        />
        <select className="input" aria-label="État" value={status} onChange={(e) => setQuery({ statut: e.target.value })}>
          <option value="">Tous les états</option>
          {statusesOf(tasks.data ?? []).map((s) => (
            <option key={s} value={s}>
              {mode === 'explorer' ? taskStatus(s).rpg : taskStatus(s).label}
            </option>
          ))}
        </select>
        <select
          className="input"
          aria-label="Responsable de la décision"
          value={owner}
          onChange={(e) => setQuery({ responsable: e.target.value })}
        >
          <option value="">Toutes les personnes</option>
          {owners.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
        <span className="grow" />
        <Button variant="primary" icon="plus" onClick={() => setOpen(true)}>
          Nouvelle {w.task}
        </Button>
      </div>
      <Q
        q={tasks}
        label={`Chargement des ${w.tasks}`}
        empty={
          <Empty
            title={`Aucune ${w.task}`}
            action={
              <Button variant="primary" onClick={() => setOpen(true)}>
                Ouvrir la première {w.task}
              </Button>
            }
          >
            Une {w.task} décrit une demande : une fonctionnalité, une anomalie, une décision.
          </Empty>
        }
      >
        {(list) => (
          <>
            {filtered && (
              <div className="row between">
                <span className="small muted" role="status">
                  {items.length ? `${items.length} sur ${list.length}` : `Aucune ${w.task} ne correspond aux filtres.`}
                </span>
                <Button size="small" onClick={reset}>
                  Effacer les filtres
                </Button>
              </div>
            )}
            {items.length > 0 && (
              <div className="kanban" role="list" aria-label={`${w.Tasks} par état`}>
                {columns.map(({ status: s, tasks: col }) => {
                  const stale = col.every(needsReconsult);
                  return (
                    <div
                      key={s}
                      className="kanban-col"
                      role="listitem"
                      aria-label={`${stale ? 'Approbation à reprendre' : mode === 'explorer' ? taskStatus(s).rpg : taskStatus(s).label} (${col.length})`}
                    >
                      <header>
                        <TaskStatusBadge status={s} reconsult={stale} />
                        <span className="badge count">{col.length}</span>
                      </header>
                      <ul className="plain stack tight">
                        {col.map((t) => (
                          <QuestCard key={t.id} t={t} rpg={mode === 'explorer'} />
                        ))}
                      </ul>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}
      </Q>
      <NewQuestDialog
        open={open}
        onClose={() => {
          setOpen(false);
          if (route.query.has('nouvelle')) setQuery({ nouvelle: null });
        }}
      />
    </div>
  );
}

function QuestCard({ t, rpg }: { t: TaskListItem; rpg: boolean }) {
  const reconsult = needsReconsult(t);
  const stuck = isBlocked(t.next) || reconsult || t.status === 'unreadable';
  return (
    <li>
      <a className={`card task-card ${stuck ? 'blocked' : ''}`} href={`#/quetes/${t.id}`}>
        <span className="mono small">{t.id}</span>
        {t.brief && (
          <strong className="clamp-2" data-own>
            {t.brief}
          </strong>
        )}
        {reconsult && (
          <Badge tone="danger" icon="replace">
            À consulter à nouveau, par une personne
          </Badge>
        )}
        {t.status === 'unreadable' && (
          <Badge tone="danger" icon="warn">
            À réparer, par une personne
          </Badge>
        )}
        <span className="small muted clamp-2" lang={nextLang(t.next)}>
          {isBlocked(t.next) && <Icon name="ban" size={12} />} {nextLabel(t.next)}
        </span>
        {!!t.waiting_for?.length && (
          <Badge tone="warning" icon="clock">
            {t.waiting_for.length === 1 ? 'Attend 1 tâche' : `Attend ${t.waiting_for.length} tâches`}
          </Badge>
        )}
        <span className="row tiny muted">
          {fmtDay(t.created)}
          {t.owner && (
            <>
              {' '}
              · {decidedBy(t.status, rpg)} {t.owner}
            </>
          )}
          {t.follows && <> · suite de {t.follows}</>}
        </span>
      </a>
    </li>
  );
}

/** Where the next action of a task happens. */
export function nextPlace(t: { id: string; status: string; severity?: string }) {
  if (needsReconsult(t)) return { to: `/conseil/${t.id}`, label: 'Consulter à nouveau', icon: 'council' as const };
  switch (t.status) {
    case 'draft':
    case 'consulting':
    case 'changes-requested':
    case 'reviewed':
      return { to: `/conseil/${t.id}`, label: 'Ouvrir la salle du Conseil', icon: 'council' as const };
    case 'approved':
      return { to: forgeTaskPath(t.id), label: 'Aller à la Forge', icon: 'anvil' as const };
    case 'abandoned':
      return { to: '/chroniques', label: 'Voir les Chroniques', icon: 'history' as const };
    default:
      return { to: `/documentation`, label: 'Documenter', icon: 'scroll' as const };
  }
}

export function QuestSheet({ id }: { id: string }) {
  const list = useTasks();
  const item = list.data?.find((t) => t.id === id);
  // A record the CLI cannot read is explained here: task show would only fail without context.
  if (item?.status === 'unreadable')
    return (
      <div className="page-grid">
        <p className="mono small muted">{id}</p>
        <UnreadableTask id={id} message={item.next} />
      </div>
    );
  return <QuestRecord id={id} item={item} />;
}

function QuestRecord({ id, item }: { id: string; item?: TaskListItem }) {
  const record = useCli<TaskRecord>(['task', 'show', id, '--json'], { omit: ['markdown', 'review_template', 'scope'] });
  const list = useTasks();
  const brains = useBrainTitles();
  const [followUp, setFollowUp] = useState(false);
  const { act, busy } = useAction();
  const children = (list.data ?? []).filter((t) => t.follows === id);

  return (
    <Q q={record} label="Lecture de la tâche">
      {(t) => {
        const reconsult = !!item && needsReconsult(item);
        const place = nextPlace({ ...t, severity: item?.severity });
        return (
          <div className="page-grid">
            <div className="quest-head">
              <div className="grow">
                <p className="mono small muted">
                  {t.id} · ouverte le {fmtWhen(t.created_at)}
                </p>
                <h2 className="h-title" data-own>
                  {t.brief.split('\n')[0]}
                </h2>
                <div className="row">
                  <TaskStatusBadge status={t.status} reconsult={reconsult} />
                  {t.follows && (
                    <Badge tone="info" icon="link">
                      suite de {t.follows.task}
                    </Badge>
                  )}
                  {t.answers?.kind && <Badge>{KIND[t.answers.kind] ?? t.answers.kind}</Badge>}
                </div>
              </div>
              <div className="row">
                <a className="btn primary" href={`#${place.to}`}>
                  <Icon name={place.icon} size={14} /> {place.label}
                </a>
                {isDecided(t.status) && (
                  <Button
                    icon="download"
                    busy={busy !== null}
                    onClick={() => void act(['task', 'export', t.id], { success: 'Décision exportée dans .openguildkit/decisions' })}
                  >
                    Exporter la décision
                  </Button>
                )}
                {isDecided(t.status) && (
                  <Button icon="plus" onClick={() => setFollowUp(true)}>
                    Tâche de suite
                  </Button>
                )}
              </div>
            </div>
            {!reconsult && <StepRail status={t.status} hasResult={!!t.result} />}
            {item && (
              <Notice
                tone={isBlocked(item.next) || needsReconsult(item) ? 'danger' : 'info'}
                title={needsReconsult(item) ? 'L’approbation ne tient plus :' : 'Prochaine étape :'}
              >
                <span lang={nextLang(item.next)}>{nextLabel(item.next)}</span>
              </Notice>
            )}
            {t.abandoned && (
              <Notice tone="warn" title={`Abandonnée par ${t.abandoned.by}, le ${fmtWhen(t.abandoned.at)} :`}>
                <span data-own>{t.abandoned.reason}</span>. Elle ne change plus ; son enregistrement reste comme preuve.
              </Notice>
            )}
            <Abandon task={t} />
            <div className="grid-2">
              <Panel title="Brief">
                <p className="pre-line" data-own>
                  {t.brief}
                </p>
                {t.answers && (
                  <KV
                    items={[
                      ['Nature', KIND[t.answers.kind ?? ''] ?? t.answers.kind ?? '—'],
                      [
                        'Zones',
                        [t.answers.surface]
                          .flat()
                          .filter(Boolean)
                          .map((s) => SURFACE[s as string] ?? s)
                          .join(', ') || '—',
                      ],
                      ['Données', DATA[t.answers.data ?? ''] ?? '—'],
                      ...(t.answers.concerns
                        ? [
                            [
                              'Sujets',
                              [t.answers.concerns]
                                .flat()
                                .map((c) => CONCERNS[c as string] ?? c)
                                .join(', '),
                            ] as [string, string],
                          ]
                        : []),
                      ['Preuves consultables', RESEARCH[t.answers.research ?? ''] ?? '—'],
                      ...(t.answers.context ? [['Contexte', t.answers.context] as [string, string]] : []),
                      ...(t.answers.outcome ? [['Résultat attendu', t.answers.outcome] as [string, string]] : []),
                    ]}
                  />
                )}
                {!!t.after?.length && (
                  <div className="small" aria-label="Dépendances">
                    <p>Attend la fin de :</p>
                    <ul className="plain stack tight">
                      {t.after.map((d) => {
                        const dep = list.data?.find((x) => x.id === d);
                        return (
                          <li key={d} className="row">
                            <TaskLink id={d} />{' '}
                            {dep ? (
                              <TaskStatusBadge status={dep.status} reconsult={needsReconsult(dep)} />
                            ) : (
                              <Badge tone="danger" icon="warn">
                                inconnue
                              </Badge>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
                {t.follows && (
                  <p className="small">
                    Fait suite à <TaskLink id={t.follows.task} /> :{' '}
                    {t.follows.decision
                      ? `${t.follows.decision.outcome === 'approved' ? 'approuvée' : 'renvoyée'} par ${t.follows.decision.by}`
                      : t.follows.status}
                    .
                  </p>
                )}
              </Panel>
              <Panel title="Conseil">
                {t.consultation ? (
                  <>
                    <p className="small muted">
                      Consultation {t.consultation.id.slice(0, 8)} · {t.consultation.boards.length} expertise
                      {t.consultation.boards.length === 1 ? '' : 's'}
                    </p>
                    <ul className="plain stack tight">
                      {t.consultation.boards.map((b) => {
                        const entry = t.review?.boards.find((x) => x.id === b);
                        const v = verdict(entry?.challenge?.verdict);
                        return (
                          <li key={b} className="row between">
                            <span>
                              <a href={`#/guilde/${b}`}>{boardTitle(brains.data, b)}</a>{' '}
                              <span className="tiny muted">{t.consultation!.routing[b]?.join(' · ')}</span>
                            </span>
                            {entry ? (
                              <Badge tone={v.tone} icon={v.icon}>
                                {v.label}
                              </Badge>
                            ) : (
                              <Badge tone="muted" icon="clock">
                                en attente
                              </Badge>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </>
                ) : (
                  <p className="muted">Pas encore de consultation.</p>
                )}
                {t.decision && (
                  <p className="small">
                    <Icon name={t.decision.outcome === 'approved' ? 'lock' : 'replace'} size={12} />{' '}
                    {t.decision.outcome === 'approved' ? 'Approuvée' : 'Renvoyée'} par <strong>{t.decision.by}</strong> le{' '}
                    {fmtWhen(t.decision.at)} : {t.decision.reason}
                  </p>
                )}
              </Panel>
            </div>
            {(t.result || t.deliverables?.length) && (
              <div className="grid-2">
                {t.result && (
                  <Panel title="Résultats">
                    <KV
                      items={[
                        ['Livré', t.result.pull_request ? <ExternalLink href={t.result.pull_request} /> : (t.result.revision ?? '—')],
                        ['Critères', `${t.result.criteria.filter((c) => c.status === 'met').length}/${t.result.criteria.length} atteints`],
                        [
                          'Vérifications',
                          `${t.result.checks.filter((c) => c.status === 'passed').length} réussie(s), ${t.result.checks.filter((c) => c.status === 'failed').length} en échec, ${t.result.checks.filter((c) => c.cannot_run).length} ne pouvant pas tourner ici`,
                        ],
                        ['Terminée', t.completed_at ? fmtWhen(t.completed_at) : 'pas encore'],
                      ]}
                    />
                    {!!t.result.waiting_for?.length && (
                      <p className="small">
                        <Badge tone="warning" icon="clock">
                          en attente
                        </Badge>{' '}
                        {t.result.waiting_for.map((w) => `${w.title} (${w.owner})`).join(', ')}
                      </p>
                    )}
                    {t.result.closing && t.result.closing.open_points.length > 0 && (
                      <details className="small" open={t.status === 'done-with-reservations'}>
                        <summary>Réserves de la clôture{t.result.closing.by ? `, confirmée par ${t.result.closing.by}` : ''}</summary>
                        {t.result.closing.open_points.map((g) => (
                          <div key={g.group}>
                            <strong lang={CLOSING_GROUP[g.group] ? undefined : 'en'}>{CLOSING_GROUP[g.group] ?? g.group}</strong>
                            <ul lang="en">
                              {g.points.map((p) => (
                                <li key={p}>{p}</li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </details>
                    )}
                  </Panel>
                )}
                {!!t.deliverables?.length && (
                  <Panel title="Livrables">
                    <ul className="plain stack tight">
                      {t.deliverables.map((d) => (
                        <li key={d.path}>
                          <a href={`#/forge/livrables?brouillon=${encodeURIComponent(projectPath(d.path))}`}>{d.deliverable}</a>{' '}
                          <span className="tiny muted">
                            {d.tool ? `${d.tool} · ` : ''}
                            {fmtDay(d.created_at)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}
              </div>
            )}
            {(t.rounds.length > 0 || children.length > 0) && (
              <Panel title="Historique">
                {t.rounds.map((r, i) => (
                  <div key={i} className="small">
                    <p>
                      Tour {i + 1} :{' '}
                      {r.decision
                        ? `${r.decision.outcome === 'approved' ? 'approuvé' : 'renvoyé'} par ${r.decision.by} (${r.decision.reason})`
                        : 'consultation archivée'}
                      .
                    </p>
                    {r.brief && r.brief.trim() !== t.brief.trim() && (
                      <details>
                        <summary>Brief de ce tour</summary>
                        <p className="pre-line" data-own>
                          {r.brief}
                        </p>
                      </details>
                    )}
                  </div>
                ))}
                {children.map((c) => (
                  <p key={c.id} className="small">
                    Suite : <TaskLink id={c.id} /> <TaskStatusBadge status={c.status} reconsult={needsReconsult(c)} />
                  </p>
                ))}
              </Panel>
            )}
            <TaskContract id={id} />
            <JsonDetails data={t} label="Voir l’enregistrement (task show --json, sans le texte de la consultation)" />
            <NewQuestDialog open={followUp} onClose={() => setFollowUp(false)} follows={t.id} />
          </div>
        );
      }}
    </Q>
  );
}

interface AuditView {
  summary: string;
  evidence: ({ ref: string; supports: string } | string)[];
  open_objections: { id: string; from: string; point: string }[];
  blockers: { id: string; point: string }[];
  angles: {
    id: string;
    skills: string[];
    reasons: string[];
    findings: { id: string; finding: string; evidence_refs: number[] }[];
    open_questions: string[];
  }[];
}

function FeatureAudit({ audit }: { audit: AuditView }) {
  return (
    <details>
      <summary>Audit de la fonctionnalité</summary>
      <p>{audit.summary}</p>
      {audit.angles.map((angle) => (
        <p key={angle.id} className="pre-line">
          {[
            angle.id + ' · ' + angle.skills.join(', '),
            ...angle.reasons,
            ...angle.findings.map((item) => item.finding + ' [' + item.evidence_refs.join(', ') + ']'),
            ...angle.open_questions,
          ].join('\n')}
        </p>
      ))}
      <ol aria-label="Preuves">
        {audit.evidence.map((item, index) => (
          <li key={index}>{typeof item === 'string' ? item : item.ref + ' · ' + item.supports}</li>
        ))}
      </ol>
      <p className="pre-line">{[...audit.open_objections, ...audit.blockers].map((item) => item.point).join('\n')}</p>
    </details>
  );
}

interface CriterionProof {
  criterion: string;
  check: string;
  status: string;
  revision: string | null;
  message?: string;
}

interface ContractView {
  audit?: AuditView;
  criterion_proofs?: CriterionProof[];
  intent: { goal: string; rationale?: string; scope: string[]; criteria: { id: string; text: string; status: string }[] };
  obligations: { id: string; reason: string; status: string; detail: string }[];
  renew: { obligation: string; because?: string }[];
  next: string | null;
}

const PROOF = new Map<string, { text: string; tone: Tone }>([
  ['passed', { text: 'Preuve valide', tone: 'success' }],
  ['failed', { text: 'Contrôle en échec', tone: 'danger' }],
  ['stale', { text: 'Preuve à renouveler', tone: 'warning' }],
  ['missing', { text: 'Preuve manquante', tone: 'warning' }],
  ['inaccessible', { text: 'Contrôle impossible ici', tone: 'warning' }],
  ['unavailable', { text: 'Contrôle indisponible', tone: 'warning' }],
]);

function CheckProof({ proof, unmet }: { proof: CriterionProof; unmet: boolean }) {
  const state = PROOF.get(proof.status);
  return (
    <div className="stack tight">
      <div className="row wrap">
        {unmet && <Badge tone="danger">Critère non atteint</Badge>}
        {unmet && proof.status === 'passed' ? (
          <span>Contrôle réussi</span>
        ) : (
          <Badge tone={state?.tone}>{state?.text ?? <En>{proof.status}</En>}</Badge>
        )}
        <span>
          Contrôle <code>{proof.check}</code>
          {proof.revision && (
            <>
              {' '}
              · Révision <code title={proof.revision}>{proof.revision.slice(0, 12)}</code>
            </>
          )}
        </span>
      </div>
      {proof.message && (
        <pre className="code-block pre-wrap" data-own>
          {proof.message}
        </pre>
      )}
    </div>
  );
}

function Criteria({ intent, proofs }: { intent: ContractView['intent']; proofs?: CriterionProof[] }) {
  if (!intent.criteria.length) return null;
  const byCriterion = new Map(proofs?.map((proof) => [proof.criterion, proof]));
  return (
    <ul className="plain stack tight" aria-label="Critères et preuves">
      {intent.criteria.map(({ id, text, status }) => {
        const proof = byCriterion.get(id);
        return (
          <li className="card stack tight" key={id}>
            <strong data-own>
              <code>{id}</code> {text}
            </strong>
            {proof ? (
              <CheckProof proof={proof} unmet={status === 'not met'} />
            ) : status === 'met, declared only' ? (
              <span className="small muted">Atteint sur déclaration, sans contrôle lié.</span>
            ) : (
              <En block className="small muted">
                {status}
              </En>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function TaskContract({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  const view = useCli<ContractView>(open ? ['task', 'obligations', id, '--json'] : null);
  return (
    <Panel title="Objectif, critères et obligations">
      <details onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>Consulter le contrat de la tâche</summary>
        {open && (
          <div className="stack">
            <div className="row wrap">
              <Button size="small" onClick={view.reload} disabled={view.loading}>
                Actualiser le contrat
              </Button>
              <span className="small muted">Après une vérification ou une décision au terminal.</span>
            </div>
            {view.data && <ErrorNotice error={view.error} title="Dernière lecture conservée : actualisation en échec" />}
            <Q q={view} label="Lecture du contrat">
              {({ intent, obligations, renew, next, audit, criterion_proofs }) => (
                <>
                  <p className="pre-line" data-own>
                    {intent.goal}
                  </p>
                  {intent.rationale && <p data-own>{intent.rationale}</p>}
                  {!!intent.scope.length && <p>Périmètre proposé : {intent.scope.join(', ')}</p>}
                  <Criteria intent={intent} proofs={criterion_proofs} />
                  {next && (
                    <p>
                      Étape suivante · <En>{next}</En>
                    </p>
                  )}
                  {audit && <FeatureAudit audit={audit} />}
                  {!!renew.length && (
                    <ul aria-label="Décisions à renouveler">
                      {renew.map((item) => (
                        <li key={item.obligation}>
                          À renouveler : <code>{item.obligation}</code>
                          {item.because && (
                            <>
                              {' '}
                              · <En>{item.because}</En>
                            </>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                  <ul>
                    {obligations.map(({ id, reason, status, detail }) => (
                      <li key={id}>
                        <code>{id}</code> ·{' '}
                        <En>
                          {status} — {reason} {detail}
                        </En>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </Q>
          </div>
        )}
      </details>
    </Panel>
  );
}
