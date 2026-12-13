/**
 * What the harness holds and what it leaves to a person (#622): the controls grouped by what they rely on (the host,
 * the CI, a person), the steps the person takes themself, the settings the repository already had with the file and
 * the key each comes from, and the plan that only the person applies at their terminal.
 */
import { Badge, Button, Notice } from '@/shared/ui/core';
import type { PixelIconName } from '@/shared/pixel/icons';
import { hostControl, NORM_FR } from '../labels';
import { CommandLine, En } from '../parts';
import type { CheckFinding, HostControl, Provenance } from './draft';

/** The express screens share the same three positions. These are milestones, not links. */
export function SetupSteps({ step }: { step: 1 | 2 | 3 }) {
  return (
    <ol className="plain onb-steps" aria-label="Installation express">
      {['Configuration', 'Plan', 'Mise en route'].map((label, i) => (
        <li key={label} aria-current={i + 1 === step ? 'step' : undefined} className={i + 1 < step ? 'done' : ''}>
          <span aria-hidden>{i + 1 < step ? '✓' : i + 1}</span> {label}
        </li>
      ))}
    </ol>
  );
}

const RELIES_ON: Record<string, 'host' | 'ci' | 'person'> = { enforced: 'host', missing: 'host', instruction: 'ci', human: 'person' };
const GROUPS: { id: 'host' | 'ci' | 'person'; title: (host: string) => string }[] = [
  { id: 'host', title: (host) => `Réglages · ${host}` },
  { id: 'ci', title: () => 'Consignes et CI à configurer (guard --ci)' },
  { id: 'person', title: () => 'Décision humaine' },
];

/** The controls of `host check`, by what holds each one. */
export function ControlGroups({ controls, host, compact }: { controls: HostControl[]; host: string; compact?: boolean }) {
  return (
    <div className="stack onb-control-groups">
      {GROUPS.map((group) => {
        const own = controls.filter((c) => (c.relies_on ?? RELIES_ON[c.status] ?? 'ci') === group.id);
        if (!own.length) return null;
        const list = (
          <ul className="plain onb-controls">
            {own.map((c) => {
              const label = hostControl(c.status);
              return (
                <li key={c.id} className={`onb-control tone-${label.tone}`} data-control={c.id}>
                  <Badge tone={label.tone} icon={label.icon as PixelIconName}>
                    {compact && c.status === 'enforced'
                      ? 'Contrôle prévu via l’hôte'
                      : compact && c.status === 'partial'
                        ? 'Couverture partielle prévue'
                        : label.label}
                  </Badge>
                  <strong lang="en">{c.title}</strong>
                  <En className="tiny muted block">{c.detail}</En>
                </li>
              );
            })}
          </ul>
        );
        return (
          <section key={group.id} aria-label={group.title(host)}>
            {compact ? (
              <details className="onb-more" open={own.some((c) => c.status === 'missing')}>
                <summary>
                  {group.title(host)} ({own.length})
                </summary>
                {list}
              </details>
            ) : (
              <>
                <h3 className="onb-group">{group.title(host)}</h3>
                {list}
              </>
            )}
          </section>
        );
      })}
    </div>
  );
}

const ACTIONS: Record<string, string> = {
  'codex-trust': 'Dans Codex, vérifie le dépôt et ses hooks avant de lui accorder ta confiance.',
  'new-session': 'Après la connexion, ouvre une nouvelle session pour que ton agent recharge ses consignes.',
  ci: 'Ajoute openguildkit guard --ci aux contrôles de tes pull requests. L’agent ne couvre pas toutes les modifications.',
};

/** The steps the person takes themself: a plan to apply at the terminal, openguildkit on the PATH, trust in Codex. */
export function HumanActions({ actions, manual }: { actions: { id: string; text: string }[]; manual: boolean }) {
  if (!actions.length) return null;
  return (
    <section aria-labelledby="onb-human">
      <h3 id="onb-human" className="onb-group">
        Ce qui demande ton intervention
      </h3>
      <ul className="stack tight onb-human">
        {actions.map((a) => (
          <li key={a.id} data-action={a.id}>
            {manual && a.id === 'new-session'
              ? 'Si tu utilises un autre agent, vérifie comment il charge AGENTS.md et la Skill.'
              : (ACTIONS[a.id] ?? <En>{a.text}</En>)}
          </li>
        ))}
      </ul>
    </section>
  );
}

const KIND: Record<Provenance['kind'], string> = {
  instructions: 'consignes',
  settings: 'réglages',
  skills: 'skills',
  tool: 'outil',
  check: 'vérification',
  host: 'agent détecté',
};

/** Each rule, tool or setting found in the repository, with its file and its keys. */
export function ProvenanceList({ items }: { items: Provenance[] }) {
  if (!items.length) return null;
  return (
    <details className="onb-more">
      <summary>Ce que le dépôt contient déjà ({items.length})</summary>
      <ul className="plain stack tight onb-provenance">
        {items.map((item) => (
          <li key={`${item.kind}:${item.path}:${item.id ?? ''}`} data-kind={item.kind}>
            <strong>{KIND[item.kind]}</strong> {item.id && <code>{item.id}</code>} depuis <code>{item.path}</code>
            {item.keys.length > 0 && (
              <>
                {' '}
                : <span className="mono tiny">{item.keys.join(', ')}</span>
              </>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}

/** A plan that weakens a protection: what it weakens, and the command the person types at their own terminal. */
export function WeakeningNotice({ weakens, command, onApplied }: { weakens: string[]; command: string; onApplied: () => void }) {
  return (
    <Notice tone="warn" title="Ce plan affaiblit une protection : c’est à toi de l’appliquer.">
      <ul className="plain stack tight">
        {weakens.map((w) => {
          const law = /^regulation (\S+) no longer active$/.exec(w)?.[1];
          return <li key={w}>{law ? `Règles écartées : ${NORM_FR[law] ?? law}` : <En>{w}</En>}</li>;
        })}
      </ul>
      <p>Ni l’agent ni cette page ne l’appliquent. Tape cette commande dans ton propre terminal, puis reviens ici.</p>
      <CommandLine command={command} label="Commande à taper dans ton terminal" />
      <Button size="small" icon="replace" onClick={onApplied}>
        J’ai appliqué le plan
      </Button>
    </Notice>
  );
}

/** The findings of `check`, one by one, with the file each concerns and what to do next. */
export function CheckFindings({ findings }: { findings: CheckFinding[] }) {
  return (
    <ul className="plain stack tight onb-findings">
      {findings.map((f) => (
        <li key={`${f.code}:${f.path ?? ''}:${f.message}`} data-level={f.level}>
          <Badge tone={f.level === 'error' ? 'danger' : 'warning'}>{f.level === 'error' ? 'À corriger' : 'À savoir'}</Badge>{' '}
          {f.path && <code>{f.path}</code>} <En>{f.message}</En>
        </li>
      ))}
    </ul>
  );
}
