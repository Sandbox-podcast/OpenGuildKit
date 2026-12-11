/**
 * Réglages: the settings of one repository in one list. Each row says what is applied, where it comes from and what a
 * person can do: change it here, restore its default, read its effects, or go to the screen or the command that does.
 * A setting that lowers a protection never goes through this page: the row gives the command for the terminal (#665).
 * Each row is a stable destination: `#/blueprint/reglages/<id>` (docs/settings-access.md).
 */
import { useEffect, useRef, useState } from 'react';
import { Badge, Button, Notice, Panel } from '@/shared/ui/core';
import type { Tone } from '@/shared/tone';
import type { PixelIconName } from '@/shared/pixel/icons';
import { useProfile } from '../data';
import { useCli } from '../query';
import { CommandLine, Q } from '../parts';
import { save, useSaver } from './profileSave';
import {
  applyChoice,
  choiceCommand,
  CATEGORY_ORDER,
  currentChoice,
  settingRows,
  weakens,
  type Choice,
  type OrgPolicy,
  type SettingRow,
  type SettingState,
} from '../settings';
import type { Profile } from '../types';

const STATE: Record<SettingState, { label: string; tone: Tone; icon: PixelIconName }> = {
  active: { label: 'Actif', tone: 'success', icon: 'check' },
  default: { label: 'Par défaut', tone: 'neutral', icon: 'dot' },
  custom: { label: 'Personnalisé', tone: 'info', icon: 'edit' },
  disabled: { label: 'Désactivé', tone: 'warning', icon: 'ban' },
  todo: { label: 'À configurer', tone: 'warning', icon: 'warn' },
  irrelevant: { label: 'Non pertinent', tone: 'muted', icon: 'dot' },
  action: { label: 'Action requise', tone: 'danger', icon: 'warn' },
  imposed: { label: 'Imposé par l’organisation', tone: 'ai', icon: 'lock' },
};

/** What the organization requires: `org-catalog policy --json`, null without a policy or when the command cannot read it. */
function useOrgPolicy(): OrgPolicy | null {
  const answer = useCli<{ policy: OrgPolicy | null }>(['org-catalog', 'policy', '--json']);
  return answer.data?.policy ?? null;
}

export function Settings({ focus }: { focus?: string }) {
  const profile = useProfile();
  const policy = useOrgPolicy();
  return (
    <Q q={profile}>
      {(data) =>
        data ? (
          <SettingsList profile={data} policy={policy} focus={focus} />
        ) : (
          <Notice tone="warn">Ce projet n’a pas encore de profil : lance d’abord l’installation guidée.</Notice>
        )
      }
    </Q>
  );
}

function SettingsList({ profile, policy, focus }: { profile: Profile; policy: OrgPolicy | null; focus?: string }) {
  const rows = settingRows(profile, policy);
  const todo = rows.filter((r) => r.state === 'todo' || r.state === 'action');
  return (
    <div className="page-grid">
      {policy?.frozen && (
        <Notice tone="danger" title="Gel décidé par ton organisation :">
          {policy.frozen.reason} ({policy.frozen.by}, depuis le {policy.frozen.since}). Seule une nouvelle version de la politique le lève.
        </Notice>
      )}
      {todo.length > 0 && (
        <Notice tone="warn" title={`${todo.length} réglage(s) attendent une décision :`}>
          {todo.map((r, i) => (
            <span key={r.id}>
              {i > 0 && ', '}
              <a href={`#/blueprint/reglages/${r.id}`}>{r.label}</a>
            </span>
          ))}
          .
        </Notice>
      )}
      {CATEGORY_ORDER.map((category) => {
        const own = rows.filter((r) => r.category === category.id);
        return own.length ? (
          <Panel key={category.id} title={category.label}>
            <ul className="settings-list">
              {own.map((row) => (
                <SettingItem key={row.id} row={row} profile={profile} focused={focus === row.id} />
              ))}
            </ul>
          </Panel>
        ) : null;
      })}
    </div>
  );
}

function SettingItem({ row, profile, focused }: { row: SettingRow; profile: Profile; focused: boolean }) {
  const [effects, setEffects] = useState(focused);
  const [choice, setChoice] = useState<string | null>(null);
  const element = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (focused) element.current?.scrollIntoView?.({ block: 'center' });
  }, [focused]);
  const state = STATE[row.state];
  const restorable = row.restore !== undefined && currentChoice(profile, row.id) !== row.restore;
  return (
    <li ref={element} id={`reglage-${row.id}`} className={`setting-row${focused ? ' focused' : ''}`}>
      <div className="row wrap">
        <strong>{row.label}</strong>
        <Badge tone={state.tone} icon={state.icon}>
          {state.label}
        </Badge>
      </div>
      <p>{row.value}</p>
      <p className="small muted">{row.origin}</p>
      {row.constraint && <p className="small">{row.constraint}</p>}
      {row.note && <p className="small muted">{row.note}</p>}
      {row.history && <p className="small muted">Raison : {row.history.reason}</p>}
      <div className="row wrap">
        <Button size="small" onClick={() => setEffects(!effects)} aria-expanded={effects}>
          Voir les effets
        </Button>
        {row.choices && row.state !== 'imposed' && (
          <Button size="small" onClick={() => setChoice(currentChoice(profile, row.id))}>
            Modifier
          </Button>
        )}
        {restorable && (
          <Button size="small" onClick={() => setChoice(row.restore!)}>
            Rétablir le défaut
          </Button>
        )}
        {row.link && (
          <a className="btn small" href={row.link.href}>
            {row.link.label}
          </a>
        )}
      </div>
      {effects && <Effects row={row} />}
      {choice !== null && (
        <Review row={row} profile={profile} start={choice} restoring={choice === row.restore} onClose={() => setChoice(null)} />
      )}
    </li>
  );
}

function Effects({ row }: { row: SettingRow }) {
  return (
    <div className="setting-effects">
      <p>{row.effects}</p>
      {row.voids && (
        <p className="small">Un changement consulte à nouveau les tâches approuvées sous l’ancien réglage, ou les suit d’une tâche liée.</p>
      )}
      {row.command && (
        <>
          <p className="small muted">Dans ton terminal, remplace NOM par tes initiales et RAISON par la raison :</p>
          <CommandLine command={row.command} />
        </>
      )}
    </div>
  );
}

/** The change before it is written: from what to what, what it weakens, then who decides and why. */
function Review({
  row,
  profile,
  start,
  restoring,
  onClose,
}: {
  row: SettingRow;
  profile: Profile;
  start: string;
  restoring: boolean;
  onClose: () => void;
}) {
  const [value, setValue] = useState(start);
  const [busy, setBusy] = useState(false);
  const saver = useSaver();
  const before = currentChoice(profile, row.id);
  const options = row.choices ?? [{ value: start, label: start }];
  const label = (v: string) => options.find((c: Choice) => c.value === v)?.label ?? v;
  const lowers = weakens(row.id, before, value);
  return (
    <div className="setting-review" role="group" aria-label={`Revue du changement : ${row.label}`}>
      {!restoring && (
        <div className="field">
          <label htmlFor={`new-${row.id}`}>Nouveau réglage</label>
          <select id={`new-${row.id}`} className="input" value={value} onChange={(e) => setValue(e.target.value)}>
            {options.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
      )}
      <p>
        {label(before)} → <strong>{label(value)}</strong>
        {restoring && ' (valeur par défaut)'}
      </p>
      {value === before && <p className="small muted">Aucune différence avec le réglage actuel.</p>}
      <p className="small">{row.effects}</p>
      {row.voids && <p className="small">Les tâches approuvées sous l’ancien réglage seront consultées à nouveau.</p>}
      {lowers ? (
        <>
          <Notice tone="warn">
            Ce changement affaiblit une protection : il se décide dans ton terminal, pas ici. La commande demande de confirmer.
          </Notice>
          <CommandLine command={choiceCommand(row.id, value)} />
        </>
      ) : (
        <>
          {saver.fields}
          <div className="row">
            <Button
              variant="primary"
              busy={busy}
              disabled={value === before || !saver.ready}
              onClick={async () => {
                setBusy(true);
                if (await save(applyChoice(profile, row.id, value), saver.by, saver.reason)) onClose();
                setBusy(false);
              }}
            >
              Enregistrer et synchroniser
            </Button>
          </div>
        </>
      )}
      <Button size="small" onClick={onClose}>
        Fermer sans enregistrer
      </Button>
    </div>
  );
}
