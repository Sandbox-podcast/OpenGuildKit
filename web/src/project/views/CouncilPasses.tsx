/**
 * Conseil, the passes of a consultation: each board's pass, read, started or redone (task pass, task brief --board),
 * the brief of the consultation, the reviews submitted; and the commands that withdraw an approval or abandon a task at
 * a terminal.
 * Split from Council.tsx to keep it under its byte budget (tests/byte_budget.json).
 */
import { useEffect, useState } from 'react';
import { Badge, Button, Notice, TextArea } from '@/shared/ui/core';
import { Dialog } from '@/shared/ui/overlay';
import { Markdown } from '@/shared/ui/markdown';
import { Icon } from '@/shared/pixel/icons';
import { run, terminalCommand } from '../api';
import { boardTitle, useBrainTitles } from '../data';
import { invalidate, useAction, useCli, useCliText } from '../query';
import { PASS } from '../labels';
import { CommandLine, FilePick, Q, Section, copyText } from '../parts';
import { usePrefs } from '../prefs';
import { errorText } from '../refusals';
import { useWords } from '../words';
import type { PassProgress, TaskRecord } from '../types';

/** Withdrawing an approval is the person's act at a terminal (withdraw-at-terminal): the page gives the command (#618). */
export function Revoke({ task }: { task: TaskRecord }) {
  return (
    <details className="small">
      <summary>Retirer l’approbation</summary>
      <p className="muted">
        La tâche revient à « changements demandés ». Seule une personne le fait, dans son terminal, avec ses initiales et la raison.
      </p>
      <CommandLine
        label="Commande pour retirer l’approbation"
        command={terminalCommand(['task', 'revoke', task.id, '--by', 'TES_INITIALES', '--reason', 'Motif du retrait'])}
      />
    </details>
  );
}

/** The statuses `task abandon` accepts: before any approval, or after a change request. */
export const ABANDONABLE = ['draft', 'consulting', 'changes-requested'];

/** Abandoning a task is the person's act at a terminal too (abandon-at-terminal): the page gives the command (#618). */
export function Abandon({ task }: { task: { id: string; status: string } }) {
  const w = useWords();
  if (!ABANDONABLE.includes(task.status)) return null;
  return (
    <details className="small">
      <summary>Abandonner la {w.task}</summary>
      <p className="muted">
        Une {w.task} ouverte par erreur, ou devenue inutile, sort des listes ; son enregistrement reste, et les Chroniques la gardent. Seule
        une personne le fait, dans son terminal, avec ses initiales et le motif.
      </p>
      <CommandLine
        label="Commande pour abandonner"
        command={terminalCommand(['task', 'abandon', task.id, '--by', 'TES_INITIALES', '--reason', 'Motif de l’abandon'])}
      />
    </details>
  );
}

/* ------------------------------------------------------------------ board passes */

const relativeTime = new Intl.RelativeTimeFormat('fr', { style: 'long' });

function passAge(started: string | undefined, now: number): string | null {
  if (!started) return null;
  const time = Date.parse(started);
  if (!Number.isFinite(time)) return null;
  const minutes = Math.max(0, Math.floor((now - time) / 60_000));
  if (minutes === 0) return 'Il y a moins d?une minute';
  if (minutes < 60) return relativeTime.format(-minutes, 'minute');
  return relativeTime.format(-Math.floor(minutes / 60), 'hour');
}

export function Passes({ task }: { task: TaskRecord }) {
  const progress = useCli<PassProgress[]>(['task', 'progress', task.id, '--json']);
  const brains = useBrainTitles();
  const { mode } = usePrefs();
  const [pass, setPass] = useState<{ board: string; start: boolean; again?: boolean } | null>(null);
  const [summary, setSummary] = useState('');
  const [showBrief, setShowBrief] = useState(false);
  const [now, setNow] = useState(Date.now);
  const reload = progress.reload;

  useEffect(() => {
    if (task.status !== 'consulting') return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'hidden') return;
      setNow(Date.now());
      reload();
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [task.status, reload]);
  const { act, busy, error } = useAction();
  const done = (progress.data ?? []).filter((p) => p.status === 'done').length;
  const all = progress.data?.length ?? 0;
  const prompt = `Run the OpenGuildKit board passes of task ${task.id}: one independent pass per board with openguildkit task pass, then openguildkit task submit.`;

  return (
    <>
      <Section
        title={mode === 'explorer' ? 'Les sièges du Conseil' : 'Avis par cerveau'}
        icon="council"
        actions={
          <>
            <Button size="small" icon="scroll" onClick={() => setShowBrief(true)}>
              Brief de consultation
            </Button>
            <Button
              size="small"
              icon="copy"
              onClick={() => void run(['task', 'template', task.id], undefined, { raw: true }).then((r) => copyText(r.stdout))}
            >
              Copier le modèle d’avis
            </Button>
          </>
        }
      >
        <Notice tone="ai" title="Les avis viennent de ton agent.">
          Claude Code ou Codex lance une passe indépendante par cerveau et dépose chaque avis. Demande-lui :{' '}
          <CommandLine command={prompt} label="Consigne pour l’agent" />
        </Notice>
        <Q q={progress} label="Lecture des passes">
          {(list) => (
            <ul className={`plain board-seats ${mode === 'explorer' ? 'rpg' : ''}`}>
              {list.map((p) => {
                const s = PASS[p.status]!;
                const age = p.status === 'started' ? passAge(p.started_at, now) : null;
                return (
                  <li key={p.board} className={`board-seat board-seat-${p.status}`}>
                    <span className="board-seat-icon">
                      <Icon
                        name={p.status === 'done' ? 'check' : p.status === 'started' ? 'play' : p.status === 'failed' ? 'cross' : 'guild'}
                        size={18}
                      />
                    </span>
                    <strong>{boardTitle(brains.data, p.board)}</strong>
                    <Badge tone={s.tone} icon={s.icon}>
                      {s.label}
                    </Badge>
                    {age && (
                      <time className="tiny muted" dateTime={p.started_at}>
                        {age}
                      </time>
                    )}
                    {p.error && (
                      <span className="tiny pre-line" lang="en">
                        {p.error}
                      </span>
                    )}
                    {!!p.environment_problems?.length && (
                      <div className="small">
                        <strong>Probl?mes d?environnement signal?s</strong>
                        <ul>
                          {p.environment_problems.map((problem, index) => (
                            <li key={index} data-own>
                              {problem}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {p.status === 'started' && (
                      <span className="tiny muted">Passe interrompue ? Relance-la pour ce cerveau seulement.</span>
                    )}
                    <span className="row">
                      <Button size="small" onClick={() => setPass({ board: p.board, start: p.status === 'missing' })}>
                        {p.status === 'missing' ? 'Préparer la passe' : 'Revoir la passe'}
                      </Button>
                      {(p.status === 'done' || p.status === 'failed') && (
                        <Button size="small" onClick={() => setPass({ board: p.board, start: true, again: p.status === 'done' })}>
                          Refaire la passe
                        </Button>
                      )}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </Q>
        <p className="small">
          {done}/{all} avis déposés.
        </p>
        {error && (
          <Notice tone="danger" title="Avis refusé :">
            <span className="pre-line" lang={errorText(error).lang}>
              {errorText(error).text.replace(/\nFix these points in the file and send it again:.*$/s, '')}
            </span>
            <span className="block small">
              Corrige le fichier et dépose-le à nouveau : la passe reste ouverte, sans nouvelle tentative.
            </span>
          </Notice>
        )}
        <div className="grid-2">
          <FilePick
            label="Déposer l’avis d’un cerveau (JSON)"
            hint="L’entrée remplie renvoyée par la passe."
            onText={(text) =>
              void act(['task', 'submit', task.id, '--file', '@upload:entry.json'], {
                uploads: { 'entry.json': text },
                success: 'Avis déposé',
              })
            }
          />
          <FilePick
            label="Ou déposer la revue complète (JSON)"
            hint="Un fichier avec consultation_id, summary et une entrée par cerveau."
            onText={(text) =>
              void act(['task', 'review', task.id, '--file', '@upload:review.json'], {
                uploads: { 'review.json': text },
                success: 'Revue enregistrée',
              })
            }
          />
        </div>
        <TextArea
          label="Synthèse pour assembler la revue"
          hint="Où les cerveaux s’accordent, où ils divergent, et l’étape suivante. Disponible quand chaque cerveau a rendu son avis."
          value={summary}
          onChange={(e) => setSummary(e.target.value)}
          rows={3}
        />
        <div className="row">
          <Button
            variant="primary"
            busy={busy !== null}
            disabled={!summary.trim() || done < all || all === 0}
            onClick={() => void act(['task', 'review', task.id, '--summary', summary.trim()], { success: 'Revue assemblée' })}
          >
            Assembler la revue
          </Button>
        </div>
      </Section>
      <PassDialog task={task.id} board={pass?.board ?? null} start={!!pass?.start} again={!!pass?.again} onClose={() => setPass(null)} />
      <BriefDialog id={task.id} open={showBrief} onClose={() => setShowBrief(false)} />
    </>
  );
}

/** A pass not started yet is started with task pass (it counts an attempt); an open or finished one is read again
 * with task brief --board, which changes nothing. A failed pass starts again with task pass, a submitted one with
 * task pass --again, whose entry the next submit replaces (#618). */
function PassDialog({
  task,
  board,
  start,
  again,
  onClose,
}: {
  task: string;
  board: string | null;
  start: boolean;
  again?: boolean;
  onClose: () => void;
}) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    setText(null);
    setError(null);
    if (!board) return;
    const argv = start
      ? ['task', 'pass', task, board, '--mode', 'sequential', ...(again ? ['--again'] : [])]
      : ['task', 'brief', task, '--board', board];
    run(argv, undefined, { raw: true })
      .then((r) => {
        setText(r.stdout);
        if (start) invalidate('project');
      })
      .catch((e: Error) => setError(e.message));
  }, [task, board, start, again]);
  return (
    <Dialog
      open={!!board}
      onClose={onClose}
      wide
      title={`Passe du cerveau ${board ?? ''}`}
      footer={
        <>
          <Button onClick={onClose}>Fermer</Button>
          {text && (
            <Button variant="primary" icon="copy" onClick={() => void copyText(text)}>
              Copier pour l’agent
            </Button>
          )}
        </>
      }
    >
      <p className="small muted">
        La passe ne montre à ce cerveau que la tâche, son brief, les règles de ses packs qui la concernent et son modèle d’entrée, rien des
        autres cerveaux. Préparée, elle est marquée « commencée » jusqu’au dépôt de l’avis ; la relire ne la relance pas.
      </p>
      {error && (
        <Notice tone="danger">
          <span lang="en">{error}</span>
        </Notice>
      )}
      {text ? (
        <div className="scroll-box" tabIndex={0}>
          <Markdown text={text} />
        </div>
      ) : (
        !error && <p className="muted">Préparation…</p>
      )}
    </Dialog>
  );
}

export function BriefDialog({ id, open, onClose }: { id: string; open: boolean; onClose: () => void }) {
  const brief = useCliText(open ? ['task', 'brief', id] : null);
  return (
    <Dialog
      open={open}
      onClose={onClose}
      wide
      title="Brief de consultation"
      footer={
        <>
          <Button onClick={onClose}>Fermer</Button>
          {brief.data && (
            <Button variant="primary" icon="copy" onClick={() => void copyText(brief.data!)}>
              Copier
            </Button>
          )}
        </>
      }
    >
      <Q q={brief}>
        {(text) => (
          <div className="scroll-box" tabIndex={0}>
            <Markdown text={text} />
          </div>
        )}
      </Q>
    </Dialog>
  );
}
