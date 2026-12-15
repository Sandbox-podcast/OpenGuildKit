/**
 * Shell of the project interface: the same header, places and RPG / Pro styles as the demo, fed by the
 * project the local server opened. Counters come from the CLI; nothing here is simulated.
 */
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { navigate, useMobileNavigation, useRoute } from '@/shared/router';
import { ShellHeader, ShellSidebar, StylePicker } from '@/shared/ShellNavigation';
import { PLACES, type Place } from '@/shared/places';
import { Icon } from '@/shared/pixel/icons';
import { SceneArt } from '@/shared/pixel/Sprite';
import { Button, Notice } from '@/shared/ui/core';
import { Toasts } from '@/shared/ui/overlay';
import { currentSession } from './api';
import { invalidate, showActionWarning, useActionWarning } from './query';
import { placeCounts, signalsOf, useOverview, useProfile } from './data';
import { setPrefs, usePrefs } from './prefs';
import { Pre, ServerWords, TerminalDialog, TouchedNotice } from './parts';
import { errorText } from './refusals';
import { PROJECT_ROLES } from './labels';
import { ProjectSearch } from './ProjectSearch';
import { useShortcuts } from '@/shared/shortcuts';

export const placeName = (p: Place, pro: boolean) => (pro ? p.proName : p.name);
const placeOf = (path: string) => PLACES.find((p) => path.startsWith(p.route));

function useMotion() {
  const { motion } = usePrefs();
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const apply = () => {
      document.documentElement.dataset.motion = motion === 'reduced' || (motion === 'system' && mq.matches) ? 'reduced' : 'full';
    };
    apply();
    mq.addEventListener('change', apply);
    return () => mq.removeEventListener('change', apply);
  }, [motion]);
}

function ModePicker() {
  const { mode } = usePrefs();
  return <StylePicker mode={mode} onChange={(mode) => setPrefs({ mode })} />;
}

/** Shell of the setup screen: the project has no profile yet, so it reads nothing. */
export function BareShell({ children }: { children: ReactNode }) {
  const { mode } = usePrefs();
  useMotion();
  return (
    <div className={`app bare mode-${mode}`}>
      <div className="bare-preferences">
        <ModePicker />
      </div>
      {children}
      <TerminalDialog />
      <Toasts />
    </div>
  );
}

export function ProjectShell({ children }: { children: ReactNode }) {
  const actionWarning = useActionWarning();
  const { mode } = usePrefs();
  const pro = mode === 'focus';
  const route = useRoute();
  const session = currentSession();
  const overview = useOverview();
  const profile = useProfile();
  const signals = useMemo(() => signalsOf(overview.data), [overview.data]);
  const counts = placeCounts(signals);
  const [searchOpen, setSearchOpen] = useState(false);
  const navigation = useMobileNavigation(route, '#main-navigation .nav-item');
  const place = placeOf(route.path);
  useMotion();

  useShortcuts({
    openSearch: () => setSearchOpen(true),
    go: (to) => navigate(to),
    toggleMode: () => setPrefs({ mode: pro ? 'explorer' : 'focus' }),
  });

  // Work done in a terminal (an approval, a waiver) shows up when the person comes back to the page.
  // A quick switch of tabs does not reload everything, and the catalog (brains, references) stays: only Actualiser reloads it.
  useEffect(() => {
    let hiddenAt = 0;
    const onFocus = () => {
      if (document.visibilityState === 'hidden') {
        hiddenAt = Date.now();
        return;
      }
      if (Date.now() - hiddenAt > 1500) invalidate('project');
    };
    document.addEventListener('visibilitychange', onFocus);
    return () => document.removeEventListener('visibilitychange', onFocus);
  }, []);

  return (
    <div className={`app project-app mode-${mode}`}>
      <ShellHeader
        navigation={navigation}
        homeLabel="Accueil du projet"
        context={
          <div className="project-chip" title={session?.project.root}>
            <Icon name="crown" size={14} />
            <span className="project-chip-name">{profile.data?.name ?? session?.project.name}</span>
            <span className="badge tone-success project-chip-live">Projet réel</span>
          </div>
        }
        onSearch={() => setSearchOpen(true)}
      >
        <Button size="small" variant="ghost" icon="replace" onClick={() => invalidate()} aria-label="Actualiser les données du projet">
          Actualiser
        </Button>
        <ModePicker />
      </ShellHeader>

      <ShellSidebar navigation={navigation} pro={pro} current={place} counts={counts} roles={PROJECT_ROLES} compact>
        <span className="nav-room-note" role="note">
          <Icon name="shield" size={13} /> OpenGuildKit {session?.version} · 127.0.0.1
        </span>
      </ShellSidebar>

      <main id="main" tabIndex={-1} className="main" inert={navigation.navOpen}>
        {overview.error && (
          <div className="notice danger" role="alert">
            <Icon name="warn" size={16} />
            <div>
              <span lang={errorText(overview.error).lang}>{errorText(overview.error).text}</span>
              <ServerWords detail={errorText(overview.error).detail} />
            </div>
          </div>
        )}
        {place && <PlaceHeader place={place} pro={pro} compact={route.parts.length > 1} />}
        <TouchedNotice />
        {actionWarning && (
          <Notice tone="warn" title="Avertissements de la commande">
            <Pre text={actionWarning} />
            <Button size="small" onClick={() => showActionWarning('')}>
              Masquer les avertissements
            </Button>
          </Notice>
        )}
        {children}
      </main>
      <ProjectSearch open={searchOpen} onClose={() => setSearchOpen(false)} />
      <TerminalDialog />
      <Toasts />
    </div>
  );
}

function PlaceHeader({ place, pro, compact }: { place: Place; pro: boolean; compact: boolean }) {
  const illustrated = !pro && !compact;
  return (
    <header className={`place-heading ${illustrated ? 'illustrated' : ''}`}>
      <div className="place-heading-copy">
        {!pro && (
          <p className="place-heading-label">
            <Icon name={place.icon} size={16} />
            {PROJECT_ROLES[place.key]}
          </p>
        )}
        <h1>{placeName(place, pro)}</h1>
      </div>
      {illustrated && (
        <div className="place-heading-art" aria-hidden="true">
          <SceneArt place={place.key} />
        </div>
      )}
    </header>
  );
}
