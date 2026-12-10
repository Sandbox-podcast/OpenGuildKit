/**
 * Blueprint: read and edit the profile, the rule packs in force with their origin, the components detected in the
 * repository and the patterns recommended for the stack. A project without a profile opens the guided setup
 * (onboarding/Onboarding.tsx) instead.
 */
import { useEffect, useMemo, useState } from 'react';
import { Badge, Button, KV, Notice, Panel, Tabs, TextArea, TextField } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { ApiError, cliMessage, saveProfile } from '../api';
import { useBrainTitles, useProfile } from '../data';
import { invalidate, reportTouched, showTerminal, useAction, useCli } from '../query';
import { toast } from '@/shared/ui/toast';
import { NORM_FR } from '../labels';
import { ActionForm, BY_HINT, En, JsonDetails, ListEditor, Q, TableBox, useRemembered } from '../parts';
import { errorText } from '../refusals';
import type { Profile, Recommendation, RulePlan } from '../types';

function PlanView({ plan }: { plan: RulePlan }) {
  return (
    <>
      {plan.rule_warning && (
        <Notice tone="warn" title="Beaucoup de règles :">
          <En>{plan.rule_warning}</En>
        </Notice>
      )}
      <ul className="plain stack tight rule-plan">
        {plan.packs.map((p) => (
          <li key={p.id} className="row between">
            <span>
              <strong lang="en">{p.title}</strong>{' '}
              <span className="mono tiny">
                {p.id} {p.version}
              </span>
              <span className="tiny muted block" lang="en">
                {p.provenance.join(' · ')}
              </span>
            </span>
            <Badge>{p.rules.length} règle(s)</Badge>
          </li>
        ))}
      </ul>
      {plan.conflicts.length > 0 && (
        <Notice tone="danger" title="Conflits :">
          <pre>{JSON.stringify(plan.conflicts, null, 2)}</pre>
        </Notice>
      )}
      {plan.conventions.length > 0 && (
        <p className="small">
          <strong>Conventions :</strong> <span data-own>{plan.conventions.join(' · ')}</span>
        </p>
      )}
      {plan.checks.length > 0 && (
        <p className="small rule-checks">
          <strong>Vérifications :</strong>{' '}
          {plan.checks.map((c) => (
            <code key={c}>{c} </code>
          ))}
        </p>
      )}
      {!!plan.declined?.length && (
        <p className="small">
          <strong>Refusées :</strong>{' '}
          {plan.declined.map((d) => `${NORM_FR[d.id] ?? d.id}${d.by ? ` (${d.by} : ${d.reason})` : ''}`).join(' · ')}
        </p>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ blueprint */

export function Blueprint({ tab = 'profil' }: { tab?: string }) {
  return (
    <div className="page-grid">
      <Tabs
        label="Blueprint"
        value={tab}
        onChange={(t) => {
          window.location.hash = `#/blueprint/${t}`;
        }}
        tabs={[
          { id: 'profil', label: 'Profil', icon: 'plan' },
          { id: 'regles', label: 'Règles en vigueur', icon: 'scroll' },
          { id: 'detection', label: 'Pile détectée', icon: 'search' },
          { id: 'json', label: 'project.json', icon: 'edit' },
        ]}
      />
      {tab === 'regles' ? <Rules /> : tab === 'detection' ? <Detection /> : tab === 'json' ? <RawProfile /> : <ProfileEditor />}
    </div>
  );
}

/** Who saves the profile and why: the server writes them in its history of changes, like every `profile` command (#614). */
function useSaver() {
  const [by, setBy] = useRemembered('decider');
  const [reason, setReason] = useState('');
  return {
    by: by.trim(),
    reason: reason.trim(),
    ready: !!by.trim() && !!reason.trim(),
    clear: () => setReason(''),
    fields: (
      <div className="row wrap">
        <TextField label="Tes initiales" hint={BY_HINT} value={by} onChange={(e) => setBy(e.target.value)} required />
        <TextField
          label="Raison du changement"
          hint="Gardée dans l’historique du profil."
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
        />
      </div>
    ),
  };
}

async function save(next: Profile | string, by: string, reason: string) {
  const text = typeof next === 'string' ? next : `${JSON.stringify(next, null, 2)}\n`;
  try {
    const result = await saveProfile(text, by, reason);
    if (result.code !== 0) {
      toast({ tone: 'danger', title: 'Profil refusé, version précédente remise', text: cliMessage(result).slice(0, 240), lang: 'en' });
      return false;
    }
    const named = reportTouched(['sync'], result.stdout);
    toast({
      tone: 'success',
      title: 'Profil enregistré et instructions synchronisées',
      text: named.length
        ? `${named.length} tâche(s) consultée(s) sous les règles précédentes : la liste est affichée sur la page.`
        : undefined,
    });
    invalidate();
    return true;
  } catch (e) {
    // A lower guard, public research or a regulation dropped is the person's decision at a terminal.
    const shown = errorText(e as Error);
    if (e instanceof ApiError && e.command)
      showTerminal({
        title: 'Changement du profil : à faire dans ton terminal',
        why: shown.text,
        lang: shown.lang,
        detail: shown.detail,
        command: e.command,
        after:
          'Remplace NAME par tes initiales ou l’identifiant de ton équipe, et WHY par la raison. La commande demande de confirmer ; reviens ici et actualise.',
      });
    else toast({ tone: 'danger', title: 'Enregistrement impossible', text: shown.text, lang: shown.lang });
    return false;
  }
}

function ProfileEditor() {
  const profile = useProfile();
  const brains = useBrainTitles();
  const [draft, setDraft] = useState<Profile | null>(null);
  const [busy, setBusy] = useState(false);
  const saver = useSaver();
  useEffect(() => {
    if (profile.data) setDraft(profile.data);
  }, [profile.data]);
  const dirty = useMemo(() => JSON.stringify(draft) !== JSON.stringify(profile.data), [draft, profile.data]);
  if (!draft) return <Q q={profile}>{() => null}</Q>;
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) =>
    setDraft((d) => {
      const next = { ...d! };
      if (
        value === undefined ||
        (Array.isArray(value) && value.length === 0 && key !== 'boards' && key !== 'conventions' && key !== 'checks')
      )
        delete next[key];
      else next[key] = value;
      return next;
    });
  const boards = Object.values(brains.data ?? {});
  return (
    <div className="page-grid">
      <Notice tone="warn">
        Changer le profil change l’empreinte des règles : une tâche approuvée sous l’ancien profil doit être consultée à nouveau, ou suivie
        d’une tâche liée, avant sa réalisation. Baisser le garde-fou, ouvrir la recherche publique ou retirer une réglementation se décide
        dans un terminal : l’interface donne la commande.
      </Notice>
      <div className="grid-2">
        <Panel title="Identité et politique">
          <TextField label="Nom du projet" value={draft.name} onChange={(e) => set('name', e.target.value)} />
          <div className="field">
            <label htmlFor="research">Recherche publique</label>
            <select
              id="research"
              className="input"
              value={draft.research ?? 'local-only'}
              onChange={(e) => set('research', e.target.value as Profile['research'])}
            >
              <option value="local-only">Locale uniquement</option>
              <option value="public-sources">Sources publiques autorisées, tâche par tâche</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="host">Hôte de l’agent</label>
            <select id="host" className="input" value={draft.host ?? ''} onChange={(e) => set('host', e.target.value || undefined)}>
              <option value="">Non défini</option>
              <option value="claude-code">Claude Code</option>
              <option value="codex">Codex</option>
              <option value="gemini-cli">Gemini CLI</option>
              <option value="opencode">OpenCode</option>
              <option value="other">Un autre agent</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="guard">Garde-fou des modifications</label>
            <select
              id="guard"
              className="input"
              value={draft.guard ?? 'off'}
              onChange={(e) => set('guard', e.target.value as Profile['guard'])}
            >
              <option value="off">Désactivée</option>
              <option value="observe">Observation</option>
              <option value="enforce">Appliquée</option>
            </select>
          </div>
          <KV
            items={[
              ['Secteur', draft.sector ?? 'general'],
              ['Pile', (draft.stack ?? []).join(', ')],
              ['Approbation', draft.approval?.mode === 'signed' ? 'signée (voir project.json)' : 'au terminal'],
            ]}
          />
        </Panel>
        <Panel title="Conventions et vérifications">
          <ListEditor
            label="Conventions de l’équipe"
            items={draft.conventions ?? []}
            onChange={(v) => set('conventions', v)}
            placeholder="Use Conventional Commits for commit messages."
          />
          <ListEditor
            label="Commandes de vérification"
            hint="task verify lance ces commandes, à la racine du projet. Chacune est obligatoire."
            items={draft.checks ?? []}
            onChange={(v) => set('checks', v)}
            placeholder="npm test"
          />
          <ListEditor
            label="Outils approuvés"
            hint="Les livrables métier ne démarrent qu’avec l’un d’eux."
            items={draft.tools ?? []}
            onChange={(v) => set('tools', v)}
            placeholder="Brevo"
          />
          <ListEditor
            label="Règles obligatoires"
            hint="PACK ou PACK/RÈGLE, comme dans openguildkit catalog."
            items={draft.required_rules ?? []}
            onChange={(v) => set('required_rules', v)}
            placeholder="secure-sdlc"
          />
        </Panel>
      </div>
      <Panel title="Cerveaux">
        <p className="small muted">
          Sans cerveau coché, tous conseillent. Un cerveau obligatoire rejoint chaque consultation et ne peut pas en être retiré.
        </p>
        <TableBox label="Cerveaux du profil">
          <table className="data compact">
            <thead>
              <tr>
                <th>Cerveau</th>
                <th>Activé</th>
                <th>Obligatoire</th>
              </tr>
            </thead>
            <tbody>
              {boards.map((b) => {
                const on = (draft.boards ?? []).includes(b.id);
                const req = (draft.required_boards ?? []).includes(b.id);
                return (
                  <tr key={b.id}>
                    <td>
                      <strong lang="en">{b.title}</strong> <span className="mono tiny">{b.id}</span>
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Activer ${b.title}`}
                        checked={on}
                        onChange={() =>
                          set('boards', on ? (draft.boards ?? []).filter((x) => x !== b.id) : [...(draft.boards ?? []), b.id])
                        }
                      />
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Rendre ${b.title} obligatoire`}
                        checked={req}
                        onChange={() =>
                          set(
                            'required_boards',
                            req ? (draft.required_boards ?? []).filter((x) => x !== b.id) : [...(draft.required_boards ?? []), b.id],
                          )
                        }
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </TableBox>
      </Panel>
      <Panel title="Dérogations">
        <ListEditor
          label="Personnes autorisées à déroger à un point bloquant"
          items={draft.waivers?.allowed_by ?? []}
          onChange={(v) => set('waivers', v.length ? { allowed_by: v, max_days: draft.waivers?.max_days ?? 30 } : undefined)}
          placeholder="CM"
        />
        {draft.waivers && (
          <TextField
            label="Durée maximale (jours)"
            type="number"
            value={String(draft.waivers.max_days)}
            onChange={(e) => set('waivers', { ...draft.waivers!, max_days: Number(e.target.value) || 1 })}
          />
        )}
      </Panel>
      <ProfileDecisions profile={draft} />
      {dirty && saver.fields}
      <div className="sticky-actions row">
        <Button
          variant="primary"
          busy={busy}
          disabled={!dirty || !saver.ready}
          onClick={async () => {
            setBusy(true);
            if (await save(draft, saver.by, saver.reason)) saver.clear();
            setBusy(false);
          }}
        >
          Enregistrer et synchroniser
        </Button>
        <Button disabled={!dirty} onClick={() => setDraft(profile.data ?? null)}>
          Annuler les modifications
        </Button>
        {dirty && <span className="small muted">Modifications non enregistrées</span>}
      </div>
    </div>
  );
}

/** Adopt or decline a pattern or regulation with `profile`: who and why are recorded with the change. Declining a
 * regulation weakens a protection: the CLI refuses it here and the page gives the command for the terminal. */
function ProfileDecisions({ profile }: { profile: Profile }) {
  const recommend = useCli<Recommendation>(['recommend', '--json']);
  const [by, setBy] = useRemembered('decider');
  const { act, busy } = useAction();
  const active = new Set((profile.patterns ?? []).map((p) => (typeof p === 'string' ? p : p.id)));
  const declined = (profile.declined ?? []).map((d) => (typeof d === 'string' ? { id: d, by: '', on: '', reason: '' } : d));
  const candidates = [...(recommend.data?.matched ?? []), ...(recommend.data?.suggested ?? [])];
  return (
    <Panel title="Normes et modèles de projet : décisions">
      <p className="small muted">
        Adopter ou refuser une norme ou un modèle de projet passe par <code>openguildkit profile</code>, qui note qui a décidé, quand et
        pourquoi, et réécrit les instructions.
      </p>
      <ActionForm
        busy={busy !== null}
        submit="Enregistrer la décision"
        initial={{ by, action: 'adopt' }}
        fields={[
          {
            name: 'action',
            label: 'Décision',
            required: true,
            options: [
              { value: 'adopt', label: 'Adopter' },
              { value: 'decline', label: 'Refuser (une réglementation : au terminal)' },
            ],
          },
          {
            name: 'pattern',
            label: 'Norme ou modèle de projet',
            required: true,
            options: candidates.map((p) => ({ value: p.id, label: `${p.title}${active.has(p.id) ? ' (actif)' : ''}` })),
          },
          { name: 'by', label: 'Personne qui décide', required: true },
          { name: 'reason', label: 'Pourquoi', required: true },
        ]}
        onSubmit={async (v) => {
          setBy(v.by!);
          await act(['profile', v.action!, v.pattern!, '--by', v.by!, '--reason', v.reason!], { success: 'Profil changé' });
        }}
      />
      {declined.length > 0 && (
        <>
          <h3 className="h-card">Refusés</h3>
          <ul className="small">
            {declined.map((d) => (
              <li key={d.id}>
                <span className="mono">{d.id}</span>
                {d.by && ` : ${d.by}, ${d.on} (${d.reason})`}
              </li>
            ))}
          </ul>
        </>
      )}
      {(profile.changes ?? []).length > 0 && (
        <details className="small">
          <summary>Historique des changements ({profile.changes!.length})</summary>
          <ul>
            {profile.changes!.map((c, i) => (
              <li key={i}>
                {c.on} · {c.change} · {c.by} : {c.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </Panel>
  );
}

function RawProfile() {
  const profile = useProfile();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const saver = useSaver();
  useEffect(() => {
    if (profile.data) setText(`${JSON.stringify(profile.data, null, 2)}\n`);
  }, [profile.data]);
  let error: string | null = null;
  try {
    JSON.parse(text || '{}');
  } catch (e) {
    error = (e as Error).message;
  }
  return (
    <Panel title=".openguildkit/project.json">
      <p className="small muted">
        Pour les champs sans formulaire (composants, modèles de projet, approbation signée). L’enregistrement lance <code>sync</code> ; si
        la CLI refuse le profil, la version précédente est remise.
      </p>
      <TextArea
        label="Profil (JSON)"
        className="mono-area"
        data-own
        value={text}
        error={error}
        onChange={(e) => setText(e.target.value)}
        rows={24}
      />
      {saver.fields}
      <Button
        variant="primary"
        busy={busy}
        disabled={!!error || !saver.ready}
        onClick={async () => {
          setBusy(true);
          if (await save(text, saver.by, saver.reason)) saver.clear();
          setBusy(false);
        }}
      >
        Enregistrer et synchroniser
      </Button>
    </Panel>
  );
}

function Rules() {
  const plan = useCli<RulePlan>(['preview', '--json']);
  return (
    <Panel title="Packs de règles en vigueur et leur origine">
      <Q q={plan}>{(p) => <PlanView plan={p} />}</Q>
      <p className="small">
        <a href="#/bibliotheque/packs">Lire chaque règle et sa vérification dans la Bibliothèque</a>
      </p>
    </Panel>
  );
}

function Detection() {
  const detect = useCli<{
    components: { path: string; technologies?: { name: string; version?: string; evidence?: string }[]; [k: string]: unknown }[];
  }>(['detect', '--json']);
  const recommend = useCli<Recommendation>(['recommend', '--json']);
  return (
    <div className="grid-2">
      <Panel title="Composants détectés">
        <p className="small muted">D’après les manifestes du dépôt, sans lancer de gestionnaire de paquets.</p>
        <Q q={detect}>
          {(d) =>
            d.components.length === 0 ? (
              <p className="muted">Aucun manifeste reconnu.</p>
            ) : (
              <ul className="plain stack tight">
                {d.components.map((c) => (
                  <li key={c.path} className="card">
                    <strong className="mono">{c.path}</strong>
                    <JsonDetails data={c} label="Technologies et preuves" />
                  </li>
                ))}
              </ul>
            )
          }
        </Q>
      </Panel>
      <Panel title="Modèles de projet pour cette pile">
        <Q q={recommend}>
          {(r) => (
            <>
              <h3 className="h-card">
                <Icon name="check" size={12} /> Retenus ({r.matched.length})
              </h3>
              <ul className="small" lang="en">
                {r.matched.map((p) => (
                  <li key={p.id}>
                    <strong>{p.title}</strong> <span className="tiny muted">{p.matched_stack?.join(', ')}</span>
                  </li>
                ))}
              </ul>
              {r.suggested.length > 0 && (
                <>
                  <h3 className="h-card">Suggérés ({r.suggested.length})</h3>
                  <ul className="small" lang="en">
                    {r.suggested.map((p) => (
                      <li key={p.id}>{p.title}</li>
                    ))}
                  </ul>
                </>
              )}
              {r.review.length > 0 && (
                <Notice tone="warn" title="À revoir :">
                  <ul>
                    {r.review.map((x) => (
                      <li key={x.id}>
                        {x.id} : <span lang="en">{x.reasons.join('; ')}</span>
                      </li>
                    ))}
                  </ul>
                </Notice>
              )}
              <p className="tiny muted">Packs recommandés : {r.recommended_packs.join(', ')}</p>
            </>
          )}
        </Q>
      </Panel>
    </div>
  );
}
