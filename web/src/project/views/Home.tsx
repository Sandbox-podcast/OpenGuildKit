/** Royaume: the project at a glance, what waits on whom, and the map of places with their counters. */
import { useMemo } from 'react';
import { PLACES } from '@/shared/places';
import { buildingSprite, cottageSprite } from '@/shared/pixel/buildings';
import { mapHeight, MAP_W, PLACE_POS, terrainUrl, territoryRect } from '@/shared/pixel/terrain';
import { Badge, Button, Notice } from '@/shared/ui/core';
import { placeCounts, signalsOf, useOverview, useProfile, type ProjectSignals } from '../data';
import { useFirstSteps, usePrefs } from '../prefs';
import { useAction } from '../query';
import { isDone, taskStatus } from '../labels';
import { prioritizeTodos, todos, type Todo } from '../todo';
import { useWords } from '../words';
import { FirstSteps } from './FirstSteps';
import { Recommendations } from './Recommendations';
import type { Profile } from '../types';

const pct = (v: number, of: number) => `${(v / of) * 100}%`;
const HOUSE: Record<string, string> = {
  draft: '#8fa39b',
  consulting: '#7fd6ff',
  'changes-requested': '#ffc46b',
  reviewed: '#b9a7ff',
  approved: '#6EF7C4',
  done: '#6EF7C4',
  'done-with-reservations': '#ffc46b',
};

function ProjectMap({ profile, signals }: { profile: Profile | null; signals: ProjectSignals }) {
  const counts = placeCounts(signals);
  const territories = [
    { id: 'project', name: profile?.name ?? 'Projet' },
    ...(profile?.components ?? []).slice(0, 7).map((c) => ({ id: c.path, name: c.id ?? c.path })),
  ];
  const height = mapHeight(territories.length);
  const terrain = terrainUrl(territories.map(() => ({ color: '#6EF7C4', archived: false })));
  const houses = signals.tasks.slice(0, 12);
  return (
    <div className="map-scroll" role="region" aria-label="Carte du projet" tabIndex={0}>
      <div className="kingdom-map" style={{ aspectRatio: `${MAP_W} / ${height}` }}>
        <img className="pixel map-terrain" src={terrain} alt="" aria-hidden draggable={false} />
        {PLACES.map((p) => {
          const pos = PLACE_POS[p.key];
          const sp = buildingSprite(p.key);
          const c = counts[p.key];
          return (
            <a
              key={p.key}
              className="map-place"
              data-place={p.key}
              href={`#${p.route}`}
              style={{ left: pct(pos.x, MAP_W), top: pct(pos.y, height), width: pct(sp.w, MAP_W), height: pct(sp.h, height) }}
            >
              <img className="pixel" src={sp.url} alt="" draggable={false} />
              <span className="map-label">{p.name}</span>
              {c && (
                <>
                  <span className={`map-count ${c.tone}`} aria-hidden>
                    {c.n}
                  </span>
                  <span className="sr-only">
                    {' '}
                    ({c.n} {c.label})
                  </span>
                </>
              )}
            </a>
          );
        })}
        {territories.map((t, i) => {
          const r = territoryRect(i, territories.length);
          return (
            <div
              key={t.id}
              className="map-territory"
              style={{ left: pct(r.x, MAP_W), top: pct(r.y, height), width: pct(r.w, MAP_W), height: pct(r.h, height) }}
            >
              <span
                className="territory-name pixel-font"
                style={{ borderColor: '#6EF7C4' }}
                title={i === 0 ? 'Le projet ouvert par le serveur' : `Composant ${t.id}`}
              >
                {t.name}
              </span>
              {i === 0 && (
                <div className="territory-houses">
                  {houses.map((task) => {
                    const sp = cottageSprite(HOUSE[task.status] ?? '#8fa39b', isDone(task.status));
                    return (
                      <a
                        key={task.id}
                        href={`#/quetes/${task.id}`}
                        className="map-house project-house"
                        title={`${task.id} : ${taskStatus(task.status).rpg}`}
                        aria-label={`Tâche ${task.id}, ${taskStatus(task.status).label}`}
                        style={{ width: `${(sp.w / r.w) * 100}%` }}
                      >
                        <img className="pixel" src={sp.url} alt="" draggable={false} />
                      </a>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** An unreadable command is not evidence that the project is ready or the task list is empty. */
function missingOverview(part: ProjectSignals['incomplete']) {
  if (part === 'check') return { title: 'Contrôle du projet indisponible', href: '#/intendance' };
  if (part === 'host') return { title: 'Contrôle de l’hôte indisponible', href: '#/intendance/hote' };
  if (part === 'tasks') return { title: 'Liste des tâches indisponible', href: '#/quetes' };
  return null;
}

export function Home() {
  const overview = useOverview();
  const profile = useProfile();
  const { mode } = usePrefs();
  const w = useWords();
  const signals = useMemo(() => signalsOf(overview.data), [overview.data]);
  const list = prioritizeTodos(todos(signals));
  const { act, busy } = useAction();
  const sync = () => void act(['sync'], { success: 'Instructions synchronisées' });
  const p = profile.data;
  const kept = useFirstSteps();
  const missing =
    overview.error || (!overview.loading && !overview.data)
      ? { title: 'État du projet indisponible', href: '#/intendance' }
      : ((overview.data && missingOverview(signals.incomplete)) ??
        (p === null || profile.error ? { title: 'Profil du projet indisponible', href: '#/intendance' } : null));

  const [next, ...rest] = list;
  const urgent = rest.filter((t) => t.who === 'person' && t.tone !== 'info');
  const other = rest.filter((t) => t.who !== 'person' || t.tone === 'info');
  const ready = overview.data !== undefined && Boolean(p) && !missing;

  return (
    <div className="page-grid project-home">
      {missing ? (
        <Notice tone="danger" title={missing.title}>
          La prochaine étape reste à vérifier.
          <div className="row wrap">
            <Button
              size="small"
              variant="primary"
              icon="replace"
              onClick={() => {
                overview.reload();
                if (!p || profile.error) profile.reload();
              }}
            >
              Relire le projet
            </Button>
            <a href={missing.href}>Voir le diagnostic</a>
          </div>
        </Notice>
      ) : (
        <section className="home-next" aria-labelledby="home-next-title">
          <div className="home-next-copy">
            {p?.name && <p className="small muted">{p.name}</p>}
            <h2 id="home-next-title">Prochaine étape</h2>
            {!ready ? (
              <p role="status">Lecture du projet…</p>
            ) : next ? (
              <>
                <p className="home-next-task">{next.title}</p>
                <p className="small muted">
                  {next.who === 'person' ? 'Action humaine' : p?.host === 'other' ? 'Suivi manuel' : 'En attente de l’agent'}
                </p>
                <p className="muted" lang={next.lang}>
                  {next.detail}
                </p>
              </>
            ) : (
              <>
                <p className="home-next-task">Ouvre une tâche pour la prochaine demande</p>
                <p className="muted">Aucune prochaine étape signalée.</p>
              </>
            )}
          </div>
          {ready &&
            (next?.id === 'check' ? (
              <div className="home-next-actions">
                <Button variant="primary" busy={busy !== null} onClick={sync}>
                  Synchroniser
                </Button>
                <a href="#/intendance">Voir le diagnostic</a>
              </div>
            ) : (
              <div className="home-next-actions">
                <a className="btn primary" href={next ? `#${next.to}` : '#/quetes?nouvelle=1'}>
                  {next ? (next.who === 'agent' ? 'Voir le suivi' : 'Ouvrir cette étape') : `Nouvelle ${w.task}`}
                </a>
                {next && <a href="#/quetes?nouvelle=1">Nouvelle {w.task}</a>}
              </div>
            ))}
        </section>
      )}
      {(missing ? list : urgent).length > 0 && (
        <section className="home-attention" aria-labelledby="home-attention-title">
          <h2 id="home-attention-title">{missing ? 'Points déjà relevés' : 'À traiter aussi'}</h2>
          <TodoList list={missing ? list : urgent} />
          {ready && next?.id !== 'check' && signals.instructionsDrift && (
            <Button size="small" busy={busy !== null} onClick={sync}>
              Synchroniser les instructions
            </Button>
          )}
        </section>
      )}
      {!missing && other.length > 0 && (
        <details className="home-section">
          <summary>Autres tâches et suivis</summary>
          <TodoList list={other} />
        </details>
      )}
      <nav className="row wrap" aria-label="Suivi du projet">
        <a href="#/quetes">Toutes les {w.Tasks.toLocaleLowerCase('fr-FR')}</a>
        <a href="#/blueprint">Profil et règles du projet</a>
      </nav>
      <details className="home-section">
        <summary>Aide au démarrage et suggestions</summary>
        <div className="home-section-content stack">
          {ready && p && <FirstSteps signals={signals} profile={p} />}
          {overview.data !== undefined && <Recommendations tasks={signals.tasks} />}
          {(kept || missing) && (
            <p className="small">
              <a href="#/accueil">Aide au démarrage</a> · <a href="#/blueprint/reglages/checks">Vérifications du projet</a>
            </p>
          )}
          <p className="small">
            Les avis éclairent ta décision. Tu donnes ton accord dans le terminal, avant que l’agent puisse réaliser la tâche avec
            OpenGuildKit.
          </p>
        </div>
      </details>
      {mode === 'explorer' && (
        <details className="home-section">
          <summary>Carte du projet</summary>
          <ProjectMap profile={p ?? null} signals={signals} />
        </details>
      )}
    </div>
  );
}

function TodoList({ list }: { list: Todo[] }) {
  return (
    <ul className="plain home-todos">
      {list.map((t) => (
        <li key={t.id}>
          <div className="stack tight">
            <a href={`#${t.to}`}>{t.title}</a>
            <p className="small muted" lang={t.lang}>
              {t.detail}
            </p>
          </div>
          <Badge tone={t.tone === 'danger' ? 'danger' : t.who === 'person' ? 'neutral' : 'ai'}>
            {t.tone === 'danger' ? 'À vérifier' : t.who === 'person' ? 'À traiter' : 'En attente'}
          </Badge>
        </li>
      ))}
    </ul>
  );
}
