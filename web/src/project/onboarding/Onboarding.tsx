/**
 * The guided setup of a project without a profile (#559): a welcome, then the questions of `init --questions` one per
 * screen, chapter by chapter, with why each is asked, and a preview. The CLI keeps the draft for the web and agents.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { toast } from '@/shared/ui/toast';
import { currentSession, run, terminalCommand, type ApiError } from '../api';
import { NORM_FR } from '../labels';
import { CommandLine, En, ErrorNotice, Q, useDebounced, useKept, useRemembered } from '../parts';
import { useCli, useQuery } from '../query';
import type { NormDraft } from '../setup';
import { stepCopy, stepTitle } from './copy';
import {
  BoardsField,
  ChecksField,
  ComponentsField,
  FieldProblem,
  ListField,
  PacksField,
  PatternsField,
  RolesField,
  SectorField,
  SelectField,
  ToggleCards,
  ToolsField,
  YesNoField,
  useProblem,
  type Recommendation,
} from './fields';
import { ProvenanceList } from './harness';
import {
  CHAPTERS,
  NO_EDITS,
  answersFile,
  blocker,
  buildSteps,
  chapter,
  defaults,
  detectedComponents,
  firstBlocked,
  keptPatterns,
  loadDraft,
  patternIds,
  saveDraft,
  type Answers,
  type CatalogNorm,
  type Draft,
  type PatternEdits,
  type SetupQuestion,
  type Step,
} from './journey';
import { useDraftWriter, type Provenance, type SetupState } from './draft';
import { ChapterIntro, LivePanel, NormStep, roomImage } from './panels';
import { Review } from './Review';
import './onboarding.css';

/** The norms with a yes or a complete no: a no still missing who or why counts as not answered. */
const settledNorms = (norms: Record<string, NormDraft>) =>
  Object.fromEntries(Object.entries(norms).filter(([, d]) => d.answer === 'yes' || (!!d.by?.trim() && !!d.reason?.trim())));

/** The answers `recommend` reads to propose norms and patterns: a change to one of these moves the next steps. */
const SHAPING = new Set(['sector', 'stack', 'components', 'roles', 'personal_data', 'people_decisions']);

export function Onboarding() {
  const questions = useCli<SetupState>(['onboarding', '--questions', '--json']);
  return (
    <Q q={questions} label="Lecture du questionnaire d’installation">
      {(state) =>
        state.draft.deployment?.phase === 'applying' ? (
          <ResumeInstall approval={state.draft.deployment.approval} />
        ) : (
          state.questions && <Journey key={state.draft.revision} state={state} questions={state.questions} />
        )
      }
    </Q>
  );
}

async function applySetup(approval: string) {
  await run(['onboarding', '--apply', approval, '--json']);
  saveDraft(currentSession()?.project.root ?? '', null);
  toast({ tone: 'success', title: 'La guilde est installée', text: 'Branchons maintenant ton agent.' });
  window.location.hash = '#/accueil';
  window.location.reload();
}

/** An approved install that stopped before its end: resume it, or leave it while it has written nothing yet. */
function ResumeInstall({ approval }: { approval: string }) {
  const [busy, setBusy] = useState<'resume' | 'abandon' | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const act = async (which: 'resume' | 'abandon') => {
    setBusy(which);
    setError(null);
    try {
      if (which === 'resume') await applySetup(approval);
      else {
        await run(['onboarding', '--abandon', '--json']);
        window.location.reload();
      }
    } catch (problem) {
      setError(problem as ApiError);
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="onb onb-welcome">
      <main className="onb-welcome-card stack" id="main">
        <h1 className="onb-welcome-title">Reprendre l’installation</h1>
        <p>Ton plan a déjà été approuvé. Reprends son installation avant de brancher ton agent.</p>
        <p className="small">
          Tant que rien n’est encore écrit dans le dépôt, tu peux aussi l’abandonner : tes réponses restent, et tu reviens à la relecture.
        </p>
        <ErrorNotice error={error} title="L’installation reste interrompue" />
        {error?.command && <CommandLine command={error.command} label="Commande à taper dans ton terminal" />}
        <div className="row">
          <Button variant="primary" busy={busy === 'resume'} disabled={!!busy} onClick={() => void act('resume')}>
            Reprendre l’installation
          </Button>
          <Button variant="ghost" busy={busy === 'abandon'} disabled={!!busy} onClick={() => void act('abandon')}>
            Abandonner l’installation
          </Button>
        </div>
      </main>
    </div>
  );
}

function Journey({ state, questions }: { state: SetupState; questions: SetupQuestion[] }) {
  const root = currentSession()?.project.root ?? '';
  const [saved, setSaved] = useState<Draft | null>(() => (state.draft.revision ? state.draft : loadDraft(root)));
  const [own, setOwn] = useState<Answers>(saved?.answers ?? {});
  const [norms, setNorms] = useState<Record<string, NormDraft>>(saved?.norms ?? {});
  const [edits, setEdits] = useState<PatternEdits>(saved?.edits ?? NO_EDITS);
  const [express, setExpress] = useState(saved?.express ?? false);
  const [stepKey, setStepKey] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [draftError, setDraftError] = useState<string | null>(null);
  const [persisting, setPersisting] = useState(false);
  const saveAttempt = useRef(0);
  const { persist, revision } = useDraftWriter(state.draft);
  const [decider] = useRemembered('decider');
  const heading = useRef<HTMLHeadingElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const lastIndex = useRef(0);

  const answers = useMemo(() => ({ ...defaults(questions), ...own }), [questions, own]);
  const catalogNorms = useMemo(() => questions.find((q) => q.type === 'norms')?.norms ?? [], [questions]);

  // recommend proposes the norms and preselects the patterns for the answers that shape them, once typing pauses. Only
  // what the person answered goes to the CLI: a question left out keeps its default there, and an empty stack sent
  // as an answer would hide the components the repository shows.
  const shaping = JSON.stringify(Object.fromEntries(Object.entries(own).filter(([k]) => SHAPING.has(k))));
  const settled = useDebounced(shaping, 300);
  const recommend = useQuery<Recommendation | null>(
    `onboarding-recommend:${settled}`,
    useCallback(
      async () =>
        (await run<Recommendation>(['recommend', '--answers', '@upload:answers.json', '--json'], { 'answers.json': settled })).json,
      [settled],
    ),
  );
  const recommendation = useKept(recommend.data ?? undefined);
  const pending = settled !== shaping || recommend.data === undefined;
  const isNorm = useCallback((id: string) => catalogNorms.some((n) => n.id === id), [catalogNorms]);
  const proposed = useMemo(() => (recommendation?.matched ?? []).filter((m) => isNorm(m.id)).map((m) => m.id), [recommendation, isNorm]);
  const preselected = useMemo(
    () => (recommendation?.matched ?? []).filter((m) => !isNorm(m.id)).map((m) => m.id),
    [recommendation, isNorm],
  );
  const patternBase = patternIds(own.patterns, preselected);

  const steps = useMemo(() => buildSteps(questions, proposed, answers, express), [questions, proposed, answers, express]);
  const found = stepKey === null ? -1 : steps.findIndex((s) => s.key === stepKey);
  const index = stepKey === null ? -1 : found >= 0 ? found : Math.min(lastIndex.current, steps.length - 1);
  if (index >= 0) lastIndex.current = index;
  const step = index >= 0 ? steps[index] : undefined;
  const draft = useMemo(
    () => ({ answers: own, norms, edits, express, step: stepKey ?? saved?.step ?? null }),
    [own, norms, edits, express, stepKey, saved],
  );
  const file = JSON.stringify(draft);
  // The live count is the plan's own: preview with the norms still without an answer counted as accepted, the
  // protective answer, so that each decision, each pattern removed and each answer moves it at once.
  const counted = useMemo(
    () => ({ ...Object.fromEntries(proposed.map((id) => [id, { answer: 'yes' as const }])), ...settledNorms(norms) }),
    [proposed, norms],
  );
  const liveFile = useDebounced(JSON.stringify(answersFile(own, counted, edits, preselected)), 300);
  const live = useQuery<number | null>(
    recommendation ? `onboarding-count:${liveFile}` : null,
    useCallback(
      async () =>
        (
          await run<{ rule_count?: number }>(
            ['preview', '--answers', '@upload:profile.json', '--json'],
            { 'profile.json': liveFile },
            { allowFailure: true },
          )
        ).json?.rule_count ?? null,
      [liveFile],
    ),
  );
  const ruleCount = useKept(live.data ?? recommendation?.rule_count ?? undefined);
  const unanswered = proposed.filter((id) => !settledNorms(norms)[id]).length;

  const save = useCallback(
    async (value: Draft) => {
      const attempt = ++saveAttempt.current;
      setPersisting(true);
      try {
        await persist(value);
        if (attempt === saveAttempt.current) setDraftError(null);
      } catch (error) {
        if (attempt === saveAttempt.current) setDraftError(error instanceof Error ? error.message : String(error));
        throw error;
      } finally {
        if (attempt === saveAttempt.current) setPersisting(false);
      }
    },
    [persist],
  );
  const prepare = useCallback(() => save(draft), [draft, save]);
  useEffect(() => {
    const timer = window.setTimeout(() => void save(draft).catch(() => undefined), 150);
    return () => window.clearTimeout(timer);
  }, [draft, save]);

  // A new step takes the focus to its title, so a screen reader announces it and Tab starts from it.
  useEffect(() => {
    if (stepKey === null) return;
    window.scrollTo({ top: 0 });
    const input = document.querySelector<HTMLInputElement>('.onb-stage [data-autofocus]');
    (input ?? heading.current)?.focus();
  }, [stepKey]);

  // A step that cannot be left takes the focus to the field to correct, which names the error (aria-describedby).
  useEffect(() => {
    if (problem) document.querySelector<HTMLElement>('.onb-stage input[aria-invalid="true"]')?.focus();
  }, [problem]);

  // Enter continues from anywhere on the step, a card or the title included; a text field submits the form itself, and a
  // button, a link, a list's own field or a text area keep their Enter.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Enter' || e.defaultPrevented || e.isComposing || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      const target = e.target as HTMLElement;
      if (target.closest('button, a, summary, textarea, select, .list-editor')) return;
      if (target instanceof HTMLInputElement && !['radio', 'checkbox'].includes(target.type)) return;
      if (!form.current || (!form.current.contains(target) && target !== document.body)) return;
      e.preventDefault();
      form.current.requestSubmit();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const go = (key: string | null, update: Partial<Draft> = {}) => {
    setProblem(null);
    setStepKey(key);
    void save({ ...draft, step: key, ...update }).catch(() => undefined);
  };
  const set = (id: string, value: unknown) => {
    setOwn((a) => {
      const next = { ...a };
      if (value === undefined) delete next[id];
      else next[id] = value;
      return next;
    });
    setProblem(null);
  };
  const next = (e?: FormEvent) => {
    e?.preventDefault();
    if (!step) return;
    // Enter submits the form even while the button waits: the laws an answer brings must be known before moving on.
    if (pending && step.question && SHAPING.has(step.question.id)) return;
    const why = blocker(step, answers, norms);
    if (why) return setProblem(why);
    const following = steps[index + 1];
    if (following) go(following.key);
  };
  const back = () => go(index > 0 ? steps[index - 1]!.key : null);
  const dontKnow = (q: SetupQuestion) => {
    const value = q.id === 'personal_data' ? 'unsure' : q.default === null ? undefined : q.default;
    set(q.id, value);
    const following = steps[index + 1];
    if (following) go(following.key, { answers: { ...own, [q.id]: value } });
  };
  const install = async (confirmation: string) => {
    setBusy(true);
    setError(null);
    try {
      await applySetup(confirmation);
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  };

  const importProfile = async (profile: File) => {
    try {
      await save(draft);
      const name = /^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$/.test(profile.name) ? profile.name : 'team-profile.json';
      const args = ['onboarding', '--import', `@upload:${name}`, '--revision', String(revision.current), '--json'];
      const { json } = await run<SetupState>(args, { [name]: await profile.text() });
      if (json) window.location.reload();
    } catch (err) {
      setDraftError(err instanceof Error ? err.message : String(err));
    }
  };

  if (!step)
    return (
      <Welcome
        resume={saved?.step ? (steps.find((s) => s.key === saved.step) ?? steps.find((s) => s.key === state.next?.key)) : undefined}
        onStart={(short) => {
          setExpress(short);
          go(buildSteps(questions, proposed, answers, short)[0]!.key, { express: short });
        }}
        onResume={(key) => go(key)}
        onRestart={() => {
          setSaved(null);
          setOwn({});
          setNorms({});
          setEdits(NO_EDITS);
          setExpress(false);
          saveDraft(root, null);
          void save({ answers: {}, norms: {}, edits: NO_EDITS, express: false, step: null }).catch(() => undefined);
        }}
        existing={state.existing ?? []}
        provenance={state.provenance ?? []}
        source={state.draft.source?.name}
        failure={draftError}
        onImport={(profile) => void importProfile(profile)}
      />
    );

  const blocked = firstBlocked(steps, answers, norms);
  const review = (
    <Review
      steps={steps}
      answers={answers}
      norms={norms}
      file={file}
      prepare={prepare}
      blocked={blocked >= 0 ? steps[blocked]! : null}
      summaries={{
        patterns: !recommendation
          ? 'la présélection'
          : `${keptPatterns(patternBase, edits).length} modèle(s)${edits.removed.length ? `, ${edits.removed.length} retiré(s)` : ''}${edits.added.length ? `, ${edits.added.length} ajouté(s)` : ''}`,
        components: `${(Array.isArray(answers.components) ? answers.components : detectedComponents(questions)).length} composant(s)${'components' in own ? ', corrigés' : ', détectés'}`,
      }}
      onGo={go}
      onAnswer={set}
      onInstall={(confirmation) => void install(confirmation)}
      busy={busy}
      error={error}
      express={express}
    />
  );

  if (express) {
    const confirming = step.kind === 'review';
    const renderField = (item: Step) => {
      if (item.kind === 'norm') {
        const id = item.norm!;
        const rule = recommendation?.matched.find((m) => m.id === id);
        const norm = catalogNorms.find((n) => n.id === id);
        return (
          <section key={item.key} aria-labelledby={`express-${id}`}>
            <h2 className="onb-section-title" id={`express-${id}`}>
              {NORM_FR[id] ?? norm?.title ?? id}
            </h2>
            <NormStep
              id={id}
              norm={norm}
              reasons={rule?.reasons ?? []}
              rules={rule?.rules}
              draft={norms[id]}
              decider={decider}
              onChange={(d) => {
                setNorms((n) => ({ ...n, [id]: d }));
                setProblem(null);
              }}
            />
          </section>
        );
      }
      const question = item.question!;
      const copy = stepCopy(question);
      return (
        <section key={item.key} aria-labelledby={`express-${question.id}`}>
          <h2 className="onb-section-title" id={`express-${question.id}`}>
            {copy.title}
          </h2>
          <p className="small muted">{copy.detail}</p>
          <Field
            q={question}
            value={answers[question.id]}
            onChange={(v) => set(question.id, v)}
            recommendation={recommendation}
            catalogNorms={catalogNorms}
            patternBase={patternBase}
            edits={edits}
            onEdits={setEdits}
          />
        </section>
      );
    };
    return (
      <div className="onb">
        <header className="onb-top">
          <Brand />
        </header>
        <main className="onb-stage onb-express-stage" id="main">
          <form
            ref={form}
            className="onb-card stack"
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              if (confirming || pending || recommend.error) return;
              if (blocked >= 0) {
                setProblem(`${stepTitle(steps[blocked]!)} ${blocker(steps[blocked]!, answers, norms)}`);
                return;
              }
              go('review');
            }}
          >
            <p className="onb-counter tiny muted">Étape {confirming ? 2 : 1} sur 3</p>
            <h1 className="onb-title" tabIndex={-1} ref={heading}>
              {confirming ? 'Confirmer l’installation' : 'Répondre aux questions'}
            </h1>
            {confirming ? (
              review
            ) : (
              <>
                <p>Vérifie les informations du dépôt et choisis ton agent. Le reste reprend les réglages par défaut.</p>
                {steps.filter((item) => item.kind !== 'review').map(renderField)}
                {pending && !recommend.error && <p role="status">Recherche des règles applicables…</p>}
                <ErrorNotice error={recommend.error} title="Impossible de déterminer les règles applicables" />
                {recommend.error && <Button onClick={recommend.reload}>Réessayer</Button>}
              </>
            )}
            {problem && (
              <p className="onb-problem" role="alert">
                {problem}
              </p>
            )}
            {draftError && (
              <p className="onb-problem" role="alert">
                Impossible d’enregistrer le brouillon. {draftError}{' '}
                <button type="button" className="linklike" onClick={() => window.location.reload()}>
                  Relire le brouillon du projet
                </button>
              </p>
            )}
            <div className="onb-nav">
              <Button variant="ghost" onClick={() => go(confirming ? steps[0]!.key : null)}>
                Retour
              </Button>
              <span className="grow" />
              {!confirming && (
                <Button type="submit" variant="primary" disabled={pending || !!recommend.error}>
                  Voir le plan
                </Button>
              )}
            </div>
          </form>
        </main>
      </div>
    );
  }

  const c = chapter(step.chapter);
  const chapterNumber = CHAPTERS.findIndex((x) => x.id === c.id) + 1;
  const q = step.question;
  const copy = q && step.kind === 'question' ? stepCopy(q) : null;
  const normTitle = step.norm ? (NORM_FR[step.norm] ?? catalogNorms.find((n) => n.id === step.norm)?.title ?? step.norm) : '';
  const title =
    step.kind === 'intro'
      ? c.title
      : step.kind === 'review'
        ? 'Relis, puis scelle'
        : step.kind === 'norm'
          ? normTitle
          : (copy?.title ?? '');
  const waiting = pending && !!q && SHAPING.has(q.id);
  const last = index === steps.length - 1;

  return (
    <div className="onb">
      <TopBar express={express} onExpress={setExpress} index={index} total={steps.length} />
      <div className="onb-body">
        <Rail steps={steps} current={step} answers={answers} norms={norms} onGo={go} />
        <main className="onb-stage" id="main">
          <div className="onb-banner" style={{ backgroundImage: `url(${roomImage(c.room)})` }}>
            <span className="onb-banner-tag pixel-font">
              {chapterNumber}. {c.title}
            </span>
          </div>
          <form ref={form} className="onb-card" onSubmit={next} noValidate>
            <FieldProblem.Provider value={problem ? 'onb-problem' : null}>
              <p className="onb-counter tiny muted">
                Étape {index + 1} sur {steps.length}
              </p>
              <h1 ref={heading} tabIndex={-1} className="onb-title" lang={copy?.lang}>
                {title.replace(/ ([?:!])/g, '\u00a0$1')}
              </h1>
              {copy?.detail && <p className="onb-detail">{copy.detail}</p>}
              {copy && (
                <div className="onb-why">
                  <p>
                    <Icon name="question" size={14} /> <strong>Pourquoi on te le demande.</strong>{' '}
                    {copy.lang ? <En>{copy.why}</En> : copy.why}
                  </p>
                  {copy.unsure && (
                    <p>
                      <Icon name="spark" size={14} /> <strong>Si tu ne sais pas.</strong> {copy.lang ? <En>{copy.unsure}</En> : copy.unsure}
                    </p>
                  )}
                </div>
              )}
              {step.kind === 'intro' && <ChapterIntro id={c.id} steps={steps} />}
              {step.kind === 'norm' && (
                <>
                  <p className="onb-detail">
                    Cette loi est proposée par ton profil. Rien n’est actif sans l’accord d’une personne : réponds pour l’équipe.
                  </p>
                  <NormStep
                    id={step.norm!}
                    norm={catalogNorms.find((n) => n.id === step.norm)}
                    reasons={recommendation?.matched.find((m) => m.id === step.norm)?.reasons ?? []}
                    rules={recommendation?.matched.find((m) => m.id === step.norm)?.rules}
                    draft={norms[step.norm!]}
                    decider={decider}
                    onChange={(d) => {
                      setNorms((n) => ({ ...n, [step.norm!]: d }));
                      setProblem(null);
                    }}
                  />
                </>
              )}
              {step.kind === 'question' && q && (
                <Field
                  q={q}
                  value={answers[q.id]}
                  onChange={(v) => set(q.id, v)}
                  recommendation={recommendation}
                  catalogNorms={catalogNorms}
                  patternBase={patternBase}
                  edits={edits}
                  onEdits={setEdits}
                />
              )}
              {step.kind === 'review' && review}
              {problem && (
                <p className="onb-problem" role="alert" id="onb-problem">
                  <Icon name="warn" size={14} /> {problem} Corrige le champ signalé, puis appuie sur Entrée ou sur Continuer.
                </p>
              )}
              {draftError && (
                <p className="onb-problem" role="alert">
                  Impossible d’enregistrer le brouillon. {draftError}{' '}
                  <button type="button" className="linklike" onClick={() => window.location.reload()}>
                    Relire le brouillon du projet
                  </button>
                </p>
              )}
              <p className="onb-keys tiny muted" role="status">
                {persisting
                  ? 'Enregistrement du brouillon…'
                  : draftError
                    ? 'Brouillon à synchroniser.'
                    : 'Brouillon enregistré dans le projet.'}
              </p>
              {step.kind !== 'review' && (
                <div className="onb-nav">
                  <Button variant="ghost" icon="chevron" className="onb-back" onClick={back}>
                    Retour
                  </Button>
                  <span className="grow" />
                  {copy?.unsure && q && q.id !== 'name' && q.id !== 'personal_data' && (
                    <Button variant="ghost" onClick={() => dontKnow(q)}>
                      Je ne sais pas
                    </Button>
                  )}
                  <Button type="submit" variant="primary" busy={waiting} disabled={waiting || last}>
                    {step.kind === 'intro' ? 'C’est parti' : 'Continuer'}
                  </Button>
                </div>
              )}
              {step.kind !== 'review' && (
                <p className="onb-keys tiny muted">
                  <kbd>Entrée</kbd> pour continuer. Tout se change jusqu’au sceau.
                </p>
              )}
              {step.kind === 'review' && (
                <div className="onb-nav">
                  <Button variant="ghost" icon="chevron" className="onb-back" onClick={back}>
                    Retour
                  </Button>
                </div>
              )}
            </FieldProblem.Provider>
          </form>
        </main>
        <LivePanel
          answers={answers}
          norms={norms}
          proposed={proposed}
          ruleCount={ruleCount}
          unanswered={unanswered}
          patternsKept={recommendation ? keptPatterns(preselected, edits).length : undefined}
          catalogNorms={catalogNorms}
        />
      </div>
    </div>
  );
}

/** The answer widget of a question: by ID for the questions the page knows, by type for the others. */
function Field({
  q,
  value,
  onChange,
  recommendation,
  catalogNorms,
  patternBase,
  edits,
  onEdits,
}: {
  q: SetupQuestion;
  value: unknown;
  onChange: (value: unknown) => void;
  recommendation: Recommendation | undefined;
  catalogNorms: CatalogNorm[];
  patternBase: string[];
  edits: PatternEdits;
  onEdits: (edits: PatternEdits) => void;
}) {
  const props = { q, value, onChange };
  switch (q.id) {
    case 'name':
      return <NameField value={value} onChange={onChange} />;
    case 'sector':
      return <SectorField {...props} norms={catalogNorms} />;
    case 'personal_data':
    case 'people_decisions':
      return <YesNoField {...props} />;
    case 'roles':
      return <RolesField {...props} />;
    case 'components':
      return <ComponentsField {...props} />;
    case 'stack':
      return <ListField {...props} suggestions={['Python', 'TypeScript', 'React', 'PostgreSQL', 'Java', 'Go']} />;
    case 'tools':
      return <ToolsField {...props} />;
    case 'checks':
      return <ChecksField {...props} />;
    case 'patterns':
      return (
        <PatternsField q={q} recommendation={recommendation} norms={catalogNorms} selected={patternBase} edits={edits} onEdits={onEdits} />
      );
    case 'packs':
      return <PacksField {...props} included={recommendation?.recommended_packs ?? []} />;
    case 'boards':
      return <BoardsField {...props} />;
  }
  if (q.type === 'select') return <SelectField {...props} />;
  if (q.type === 'multi-select')
    return (
      <ToggleCards
        legend={q.prompt}
        name={q.id}
        compact
        options={(q.choices ?? []).map((c) => ({ id: c.id, title: c.label, lang: 'en' as const }))}
        value={Array.isArray(value) ? (value as string[]) : []}
        onChange={onChange}
      />
    );
  if (q.type === 'list') return <ListField {...props} />;
  return (
    <div className="field">
      <label htmlFor={`onb-${q.id}`} lang="en">
        {q.prompt}
      </label>
      <input id={`onb-${q.id}`} value={typeof value === 'string' ? value : ''} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

function NameField({ value, onChange }: { value: unknown; onChange: (value: unknown) => void }) {
  const problem = useProblem();
  return (
    <div className="field onb-name" data-question="name">
      <label htmlFor="onb-name">Nom du projet</label>
      <input
        id="onb-name"
        data-autofocus
        value={typeof value === 'string' ? value : ''}
        onChange={(e) => onChange(e.target.value)}
        {...problem}
      />
    </div>
  );
}

function TopBar({ express, onExpress, index, total }: { express: boolean; onExpress: (v: boolean) => void; index: number; total: number }) {
  const percent = total > 1 ? Math.round((index / (total - 1)) * 100) : 0;
  const name = currentSession()?.project.name;
  return (
    <header className="onb-top">
      <Brand />
      <span className="onb-top-project">
        Installation de <strong>{name}</strong>
      </span>
      <span className="grow" />
      <label className="check onb-express">
        <input type="checkbox" checked={express} onChange={(e) => onExpress(e.target.checked)} />
        <span>Parcours express</span>
      </label>
      <div
        className="onb-progress"
        role="progressbar"
        aria-label="Avancement de l’installation"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span style={{ width: `${percent}%` }} />
      </div>
    </header>
  );
}

/** The chapters, the steps of the current one, and a mark on each step done. */
function Rail({
  steps,
  current,
  answers,
  norms,
  onGo,
}: {
  steps: Step[];
  current: Step;
  answers: Answers;
  norms: Record<string, NormDraft>;
  onGo: (key: string) => void;
}) {
  const currentIndex = steps.indexOf(current);
  return (
    <nav className="onb-rail" aria-label="Chapitres de l’installation">
      <ol className="plain">
        {CHAPTERS.map((c, i) => {
          const own = steps.filter((s) => s.chapter === c.id);
          if (!own.length) return null;
          const lastOwn = steps.indexOf(own[own.length - 1]!);
          const state = current.chapter === c.id ? 'current' : lastOwn < currentIndex ? 'done' : 'todo';
          return (
            <li key={c.id} className={`onb-rail-chapter ${state}`}>
              <button type="button" onClick={() => onGo(own[0]!.key)} aria-current={state === 'current' ? 'step' : undefined}>
                <span className="onb-rail-dot">{state === 'done' ? <Icon name="check" size={12} /> : i + 1}</span>
                <span>{c.title}</span>
              </button>
              {state === 'current' && own.length > 1 && (
                <ol className="plain onb-rail-steps">
                  {own
                    .filter((s) => s.kind !== 'intro')
                    .map((s) => {
                      const done = steps.indexOf(s) < currentIndex && blocker(s, answers, norms) === null;
                      return (
                        <li key={s.key} className={s === current ? 'on' : done ? 'done' : ''}>
                          <button type="button" onClick={() => onGo(s.key)} aria-current={s === current ? 'step' : undefined}>
                            {stepTitle(s)}
                          </button>
                        </li>
                      );
                    })}
                </ol>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

/** The welcome: what the setup does, how long it takes, what it writes, and how to start or resume. */
function Welcome({
  resume,
  onStart,
  onResume,
  onRestart,
  existing,
  provenance,
  source,
  failure,
  onImport,
}: {
  resume: Step | undefined;
  onStart: (express: boolean) => void;
  onResume: (key: string) => void;
  onRestart: () => void;
  existing: string[];
  provenance: Provenance[];
  source?: string;
  failure: string | null;
  onImport: (file: File) => void;
}) {
  const name = currentSession()?.project.name;
  return (
    <div className="onb onb-welcome">
      <div className="onb-welcome-art" style={{ backgroundImage: `url(${roomImage('royaume')})` }} aria-hidden />
      <main className="onb-welcome-card" id="main">
        <Brand size="hero" />
        <h1 className="onb-welcome-title">Bienvenue dans la guilde</h1>
        <p className="onb-welcome-lead">
          Tu vas installer le harnais de <strong>{name}</strong>. Choisis les règles, les outils et les vérifications dont ton équipe a
          besoin.
        </p>
        <ol className="onb-welcome-steps">
          <li>
            <Icon name="question" size={18} />
            <span>
              <strong>Tu réponds</strong> en sept chapitres : ton projet, ton équipe, tes données, tes règles, le conseil, ton agent, tes
              habitudes. Chaque question dit pourquoi elle est posée.
            </span>
          </li>
          <li>
            <Icon name="scroll" size={18} />
            <span>
              <strong>Tu relis le plan.</strong> Tu vois d’où viennent les règles et quels fichiers de configuration seront modifiés après
              ton accord.
            </span>
          </li>
          <li>
            <Icon name="crown" size={18} />
            <span>
              <strong>Tu branches ton agent</strong> et tu lances ta première quête, guidé pas à pas.
            </span>
          </li>
        </ol>
        {provenance.length > 0 ? (
          <ProvenanceList items={provenance} />
        ) : (
          existing.length > 0 && (
            <p className="small">
              Réglages et consignes détectés dans ce dépôt : <code>{existing.join(', ')}</code>.
            </p>
          )
        )}
        {source && (
          <p className="small">
            Le brouillon reprend le profil d’équipe <strong>{source}</strong>.
          </p>
        )}
        {failure && (
          <p className="onb-problem" role="alert">
            {failure}
          </p>
        )}
        {resume && (
          <div className="onb-resume">
            <Icon name="history" size={16} />
            <span className="grow">
              Tu avais commencé. Reprendre à :{' '}
              <strong>{resume.kind === 'norm' ? (NORM_FR[resume.norm!] ?? resume.norm) : chapter(resume.chapter).title}</strong>
            </span>
            <Button variant="primary" onClick={() => onResume(resume.key)}>
              Reprendre
            </Button>
            <Button variant="ghost" onClick={onRestart}>
              Effacer mes réponses
            </Button>
          </div>
        )}
        <div className="onb-welcome-paths">
          <button type="button" className="onb-path" onClick={() => onStart(true)}>
            <strong>Parcours express</strong>
            <span>Répondre, confirmer l’installation, puis envoyer une première demande.</span>
          </button>
          <button type="button" className="onb-path" onClick={() => onStart(false)}>
            <strong>Parcours complet</strong>
            <span>Toutes les questions, une par écran, chacune expliquée.</span>
          </button>
        </div>
        <details className="onb-more">
          <summary>Importer un profil d’équipe</summary>
          <label htmlFor="onb-team-profile">
            Fichier de réponses produit par <code>openguildkit profile export</code>
          </label>
          <input
            id="onb-team-profile"
            type="file"
            accept=".json,application/json"
            onChange={(event) => {
              const profile = event.target.files?.[0];
              if (profile) onImport(profile);
            }}
          />
        </details>
        <details className="onb-more onb-terminal">
          <summary>Tu préfères le terminal ou ton agent ?</summary>
          <p className="small">Les mêmes questions, dans ton terminal :</p>
          <CommandLine command={terminalCommand(['init'])} label="Commande d’installation" />
          <p className="small">
            Avec la Skill OpenGuildKit (<code>openguildkit integrations --host claude-code</code>), ton agent pose les mêmes questions dans
            la conversation : demande-lui d’installer OpenGuildKit dans ce projet.
          </p>
        </details>
      </main>
    </div>
  );
}
