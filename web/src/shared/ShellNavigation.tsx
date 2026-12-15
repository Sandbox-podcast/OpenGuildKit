/** Shared markup only. Each shell owns its state, shortcuts and drawer focus target. */
import type { ReactNode } from 'react';
import { Brand } from './Brand';
import { NavigationIcon } from './NavigationIcon';
import { Icon } from './pixel/icons';
import { PLACES, PLACE_GROUPS, type Place } from './places';
import type { useMobileNavigation } from './router';
import { Segmented } from './ui/core';

type Navigation = ReturnType<typeof useMobileNavigation>;
type Count = { n: number; tone: 'danger' | 'warning' | 'info'; label: string };
type Mode = 'explorer' | 'focus';

const GROUPS = PLACE_GROUPS.map(({ name, keys }) => ({
  name,
  places: keys.map((key) => PLACES.find((p) => p.key === key)!),
}));

export function StylePicker({ mode, onChange }: { mode: Mode; onChange: (mode: Mode) => void }) {
  const pro = mode === 'focus';
  return (
    <div className="appearance-picker">
      <Segmented
        label="Style de l'interface"
        value={mode}
        onChange={onChange}
        options={[
          { value: 'explorer', label: 'RPG' },
          { value: 'focus', label: 'Pro' },
        ]}
      />
      <button
        className="appearance-compact"
        role="switch"
        aria-checked={pro}
        aria-label="Mode Pro"
        onClick={() => onChange(pro ? 'explorer' : 'focus')}
      >
        <span aria-hidden="true">{pro ? 'Pro' : 'RPG'}</span>
        <span aria-hidden="true" className="appearance-dot" />
      </button>
    </div>
  );
}

interface HeaderProps {
  navigation: Navigation;
  homeLabel: string;
  context: ReactNode;
  onSearch: () => void;
  children: ReactNode;
}

export function ShellHeader({ navigation, homeLabel, context, onSearch, children }: HeaderProps) {
  const { navToggle, navOpen, toggleNavigation, onEscape } = navigation;
  return (
    <>
      <a
        className="skip-link"
        href="#main"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById('main')?.focus();
        }}
      >
        Aller au contenu
      </a>
      <header className="topbar">
        <button
          ref={navToggle}
          className="btn ghost icon nav-toggle"
          aria-label={navOpen ? 'Fermer la navigation' : 'Ouvrir la navigation'}
          aria-controls="main-navigation"
          aria-expanded={navOpen}
          onClick={toggleNavigation}
          onKeyDown={onEscape}
        >
          <Icon name={navOpen ? 'cross' : 'menu'} />
        </button>
        <a href="#/royaume" className="brand-link" aria-label={homeLabel}>
          <Brand />
        </a>
        {context}
        <button className="searchbox" onClick={onSearch} aria-keyshortcuts="Control+K">
          <Icon name="search" size={16} />
          <span>Rechercher</span>
          <kbd>Ctrl K</kbd>
        </button>
        <div className="topbar-actions">{children}</div>
      </header>
    </>
  );
}

interface SidebarProps {
  navigation: Navigation;
  pro: boolean;
  current?: Place;
  counts: Partial<Record<Place['key'], Count | null>>;
  roles?: Record<Place['key'], string>;
  mobileContext?: ReactNode;
  compact?: boolean;
  children: ReactNode;
}

export function ShellSidebar({ navigation, pro, current, counts, roles, mobileContext, compact, children }: SidebarProps) {
  const { navOpen, onEscape, closeNavigation } = navigation;
  const extra = GROUPS.slice(1);
  const currentExtra = extra.some((g) => g.places.some((p) => p.key === current?.key));
  const signals = extra.flatMap((g) => g.places).filter((p) => counts[p.key]).length;
  return (
    <>
      {navOpen && <div className="nav-scrim" aria-hidden="true" onClick={closeNavigation} />}
      <nav
        id="main-navigation"
        className={`sidebar ${navOpen ? 'open' : ''}`}
        aria-label={pro ? 'Navigation principale' : 'Lieux du royaume'}
        onKeyDown={onEscape}
      >
        {mobileContext}
        {(compact && pro ? GROUPS.slice(0, 1) : GROUPS).map(renderGroup)}
        {compact && pro && (
          <details className="sidebar-extra" key={currentExtra ? current?.key : 'pilotage'} open={currentExtra}>
            <summary>
              Plus de pages
              {signals > 0 && (
                <span className="badge count warning">
                  {signals}
                  <span className="sr-only"> rubriques à consulter</span>
                </span>
              )}
            </summary>
            {extra.map(renderGroup)}
          </details>
        )}
        {children}
      </nav>
    </>
  );

  function renderGroup(group: (typeof GROUPS)[number]) {
    return (
      <div className="nav-group" key={group.name}>
        <p className="nav-group-label">{group.name}</p>
        <ul className="plain">
          {group.places.map((p) => {
            const c = counts[p.key];
            const name = pro ? p.proName : p.name;
            const role = roles?.[p.key] ?? p.role;
            return (
              <li key={p.key}>
                <a
                  href={`#${p.route}`}
                  aria-current={current?.key === p.key ? 'page' : undefined}
                  className="nav-item"
                  title={role}
                  onClick={navOpen ? closeNavigation : undefined}
                >
                  {pro ? <NavigationIcon place={p.key} /> : <Icon name={p.icon} size={20} />}
                  <span className="nav-text">
                    <span className="nav-name">{name}</span>
                    {!pro && (
                      <>
                        {' '}
                        <span className="nav-role">{role}</span>
                      </>
                    )}
                  </span>
                  {c && (
                    <>
                      <span className={`badge count ${c.tone}`} title={`${c.n} ${c.label}`} aria-hidden="true">
                        {c.n}
                      </span>
                      <span className="sr-only">
                        , {c.n} {c.label}
                      </span>
                    </>
                  )}
                </a>
              </li>
            );
          })}
        </ul>
      </div>
    );
  }
}
