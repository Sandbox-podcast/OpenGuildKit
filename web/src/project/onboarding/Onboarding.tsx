/**
 * Guided setup for a project without a profile: choose the intended usage or a
 * personalised one, then the questions of `init --questions` (on one screen for express, one per screen for the themes a
 * personalised setup chose), each with why it is asked and what each answer changes, and a preview. The CLI keeps the
 * draft for the web and agents.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Brand } from '@/shared/Brand';
import { Button } from '@/shared/ui/core';
import { Icon } from '@/shared/pixel/icons';
import { toast } from '@/shared/ui/toast';
import { currentSession, run, ApiError } from '../api';
import { NORM_FR } from '../labels';
import { CommandLine, En, ErrorNotice, Q, useDebounced, useKept, useRemembered } from '../parts';
import { useCli, useQuery } from '../query';
import type { NormDraft } from '../setup';
import { stepCopy, stepTitle } from './copy';
import { DraftSaveError, FieldProblem, SectorField, type DraftFailure, type Recommendation } from './fields';
import { ExpressPage } from './express';
import {
  CHAPTERS,
  NO_EDITS,
  TOPIC_IDS,
  answersFile,
  blocker,
  buildSteps,
  chapter,
  defaults,
  detectedComponents,
  detectedTechnologies,
  firstBlocked,
  keptPatterns,
  loadDraft,
  patternIds,
  saveDraft,
  savedTopics,
  topicQuestions,
  type Answers,
  type ChapterId,
  type Draft,
  type PatternEdits,
  type SetupQuestion,
  type Step,
  type Topics,
  type Usage,
  type UsagePaths,
} from './journey';
import { useDraftWriter, type SetupState } from './draft';
import { LivePanel, NormStep, roomImage } from './panels';
import { Field } from './question';
import { Review } from './Review';
import { TopicPicker, Welcome } from './welcome';
import './onboarding.css';

/** The norms with a yes or a complete no: a no still missing who or why counts as not answered. */
const settledNorms = (norms: Record<string, NormDraft>) =>
  Object.fromEntries(Object.entries(norms).filter(([, d]) => d.answer === 'yes' || (!!d.by?.trim() && !!d.reason?.trim())));

/** The answers `recommend` reads to propose norms and patterns: a change to one of these moves the next steps. */
const SHAPING = new Set(['sector', 'stack', 'components', 'roles', 'personal_data', 'people_decisions']);

export function Onboarding() {
  const questions = useCli<SetupState & { usages: UsagePaths }>(['onboarding', '--questions', '--json']);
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

function draftFailure(error: unknown): DraftFailure {
  const conflict = error instanceof ApiError && error.result?.stderr.includes('[OGK-ONBOARDING-004]') === true;
  return {
    conflict,
    message: conflict
      ? 'Tes modifications n’ont pas été enregistrées et le brouillon de l’autre session est intact.'
      : `${error instanceof Error ? error.message : String(error)} Tes réponses restent ici. Vérifie le projet avant de réessayer.`,
  };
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

const normTitle = (id: string, norms: { id: string; title: string }[]) => NORM_FR[id] ?? norms.find((n) => n.id === id)?.title ?? id;

function Journey({ state, questions }: { state: SetupState & { usages: UsagePaths }; questions: SetupQuestion[] }) {
  const root = currentSession()?.project.root ?? '';
  const [saved, setSaved] = useState<Draft | null>(() => (state.draft.revision ? state.draft : loadDraft(root)));
  const [own, setOwn] = useState<Answers>(saved?.answers ?? {});
  const [norms, setNorms] = useState<Record<string, NormDraft>>(saved?.norms ?? {});
  const [edits, setEdits] = useState<PatternEdits>(saved?.edits ?? NO_EDITS);
  const [express, setExpress] = useState(saved?.express ?? false);
  const [topics, setTopics] = useState<Topics>(savedTopics(saved?.topics));
  const [picking, setPicking] = useState(false);
  const [stepKey, setStepKey] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [draftError, setDraftError] = useState<DraftFailure | null>(null);
  const [persisting, setPersisting] = useState(false);
  const [savedFile, setSavedFile] = useState('');
  const saveAttempt = useRef(0);
  const resetting = useRef(false);
  const { persist, revision, source } = useDraftWriter(state.draft);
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

  const steps = useMemo(() => buildSteps(questions, proposed, answers, express, topics), [questions, proposed, answers, express, topics]);
  const found = stepKey === null ? -1 : steps.findIndex((s) => s.key === stepKey);
  const index = stepKey === null ? -1 : found >= 0 ? found : Math.min(lastIndex.current, steps.length - 1);
  if (index >= 0) lastIndex.current = index;
  const step = index >= 0 ? steps[index] : undefined;
  const draft = useMemo(
    () => ({ answers: own, norms, edits, express, topics, step: stepKey ?? saved?.step ?? null }),
    [own, norms, edits, express, topics, stepKey, saved],
  );
  const file = JSON.stringify(draft);
  // The live count is the plan's own: preview with the norms still without an answer counted as accepted, the
  // protective answer, so that each decision, each pattern removed and each answer moves it at once.
  const decided = useMemo(() => settledNorms(norms), [norms]);
  const counted = useMemo(
    () => ({ ...Object.fromEntries(proposed.map((id) => [id, { answer: 'yes' as const }])), ...decided }),
    [proposed, decided],
  );
  const candidate = JSON.stringify(answersFile(own, counted, edits, preselected));
  const liveFile = useDebounced(candidate, 300);
  const live = useQuery<number | null>(
    step && step.kind !== 'review' && recommendation && !pending && !recommend.error && liveFile === candidate
      ? `onboarding-count:${liveFile}`
      : null,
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
  const ruleCount = live.error ? undefined : (live.data ?? undefined);
  const draftStatus = draftError
    ? 'Brouillon à synchroniser.'
    : persisting || savedFile !== file
      ? 'Enregistrement du brouillon…'
      : 'Brouillon enregistré dans le projet.';

  const save = useCallback(
    async (value: Draft) => {
      const attempt = ++saveAttempt.current;
      setPersisting(true);
      try {
        await persist(value);
        if (attempt === saveAttempt.current) {
          setSavedFile(JSON.stringify(value));
          setDraftError(null);
        }
      } catch (error) {
        if (attempt === saveAttempt.current) setDraftError(draftFailure(error));
        throw error;
      } finally {
        if (attempt === saveAttempt.current) setPersisting(false);
      }
    },
    [persist],
  );
  const prepare = useCallback(() => save(draft), [draft, save]);
  useEffect(() => {
    // Returning to the welcome screen already saves through go(). Never queue a second save during a reset.
    if (stepKey === null) return;
    const timer = window.setTimeout(() => void save(draft).catch(() => undefined), 150);
    return () => window.clearTimeout(timer);
  }, [draft, save, stepKey]);

  // A new step takes the focus to its title, so a screen reader announces it and Tab starts from it.
  useEffect(() => {
    window.scrollTo({ top: 0 });
    if (picking || stepKey === null) {
      document.querySelector<HTMLElement>('.onb-welcome-title')?.focus();
      return;
    }
    const input = document.querySelector<HTMLInputElement>('.onb-stage [data-autofocus]');
    (input ?? heading.current)?.focus();
  }, [stepKey, picking, express]);

  const focusProblem = () => {
    const bad = document.querySelector<HTMLElement>('.onb-stage :is(input, select)[aria-invalid="true"]');
    bad?.focus({ preventScroll: true });
    bad?.closest('.onb-option, .field, .onb-sector')?.scrollIntoView?.({ block: 'center' });
  };
  // A step that cannot be left takes the focus to the field to correct, which names the error (aria-describedby).
  useEffect(() => {
    if (problem) focusProblem();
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
    setPicking(false);
    setStepKey(key);
    // Back to the path picker keeps the current draft. Only an explicit reset forgets it.
    const leaving = { ...draft, step: key ?? draft.step, ...update };
    if (key === null) setSaved(leaving);
    void save(leaving).catch(() => undefined);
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
    if ((pending || recommend.error) && step.question && SHAPING.has(step.question.id)) return;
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
  // Keep the draft and the same approval gates. A new scope always starts at its first applicable question.
  const startUsage = (id: Usage) => {
    const path = state.usages[id];
    setExpress(path.express);
    setTopics(path.topics);
    go(buildSteps(questions, proposed, answers, path.express, path.topics)[0]!.key, path);
  };
  const path = express
    ? 'individuel'
    : topics === null
      ? 'complet'
      : JSON.stringify(topics) === JSON.stringify(state.usages.team.topics)
        ? 'équipe'
        : 'personnalisé';
  const changeUsage = () => go(null);
  // A new personalised path starts at its first question; a change of themes goes to the first question it adds, or
  // stays where the person was.
  const startTopics = (chosen: ChapterId[], targetChapter?: ChapterId) => {
    const following = buildSteps(questions, proposed, answers, false, chosen);
    const added = following.find(
      (s) =>
        s.kind === 'question' &&
        (!targetChapter || (s.chapter === targetChapter && s.key !== 'q:name')) &&
        !steps.some((x) => x.key === s.key),
    );
    const target = stepKey === null ? following[0]! : (added ?? following.find((s) => s.key === stepKey) ?? following[0]!);
    setExpress(false);
    setTopics(chosen);
    go(target.key, { express: false, topics: chosen });
  };
  const acceptNorms = () => {
    setNorms((n) => ({ ...n, ...Object.fromEntries(proposed.filter((id) => !n[id]).map((id) => [id, { answer: 'yes' as const }])) }));
    setProblem(null);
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
      setDraftError(draftFailure(err));
    }
  };

  if (picking)
    return (
      <TopicPicker
        questions={questions}
        initial={topics ?? (!express && draft.step ? TOPIC_IDS : [])}
        count={(chosen) => buildSteps(questions, proposed, answers, false, chosen).length - 1}
        onStart={startTopics}
        onExpress={() => startUsage('individual')}
        onBack={() => setPicking(false)}
      />
    );

  const blocked = firstBlocked(steps, answers, norms);
  if (!step) {
    // Express is one form: on resume name the first decision still missing, rather than its first field.
    const resume = saved?.step ? (steps.find((s) => s.key === saved.step) ?? steps.find((s) => s.key === state.next?.key)) : undefined;
    return (
      <Welcome
        path={path}
        questions={questions}
        resume={express && resume && resume.kind !== 'review' && blocked >= 0 ? steps[blocked] : resume}
        onUsage={startUsage}
        onPersonalise={() => setPicking(true)}
        onResume={(key) => go(key)}
        busy={persisting}
        onRestart={async () => {
          if (resetting.current) return;
          resetting.current = true;
          try {
            await save({ answers: {}, norms: {}, edits: NO_EDITS, express: false, topics: null, step: null });
          } catch {
            // save displays the refusal. Keep the current answers available for review.
            return;
          } finally {
            resetting.current = false;
          }
          setSaved(null);
          setOwn({});
          setNorms({});
          setEdits(NO_EDITS);
          setExpress(false);
          setTopics(null);
          saveDraft(root, null);
        }}
        existing={state.existing ?? []}
        provenance={state.provenance ?? []}
        source={source}
        failure={draftError}
        onImport={(profile) => void importProfile(profile)}
      />
    );
  }

  const warning = recommend.error && (
    <>
      <ErrorNotice error={recommend.error} title="Impossible de déterminer les règles applicables" />
      <Button onClick={recommend.reload}>Réessayer</Button>
    </>
  );
  const review =
    warning ||
    (pending ? (
      <p role="status">Recherche des règles applicables…</p>
    ) : (
      <Review
        retained={TOPIC_IDS.flatMap((id) =>
          topicQuestions(questions, id).filter((q) => q.id in own || (q.id === 'patterns' && (edits.added.length || edits.removed.length))),
        )}
        steps={steps}
        answers={answers}
        norms={norms}
        file={file}
        prepare={prepare}
        draftFailed={!!draftError}
        blocked={blocked >= 0 ? steps[blocked]! : null}
        summaries={{
          patterns: !recommendation
            ? 'la présélection'
            : `${keptPatterns(patternBase, edits).length} modèle(s)${edits.removed.length ? `, ${edits.removed.length} retiré(s)` : ''}${edits.added.length ? `, ${edits.added.length} ajouté(s)` : ''}`,
          components: `${(Array.isArray(answers.components) ? answers.components : detectedComponents(questions)).length} composant(s)${'components' in own ? ', corrigés' : ', détectés'}`,
        }}
        kept={TOPIC_IDS.filter((id) => topicQuestions(questions, id).length > 0 && (express || (topics !== null && !topics.includes(id))))}
        onTopic={(id) =>
          startTopics(
            TOPIC_IDS.filter((t) => t === id || (!express && (topics ?? TOPIC_IDS).includes(t))),
            id,
          )
        }
        onGo={go}
        onAnswer={set}
        onInstall={(confirmation) => void install(confirmation)}
        busy={busy}
        error={error}
        express={express}
      />
    ));
  const field = (item: Step) =>
    express && item.key === 'q:sector' ? (
      <SectorField q={item.question!} value={answers.sector} onChange={(v) => set('sector', v)} norms={catalogNorms} compact />
    ) : (
      <Field
        q={item.question!}
        value={answers[item.question!.id]}
        onChange={(v) => set(item.question!.id, v)}
        recommendation={recommendation}
        catalogNorms={catalogNorms}
        patternBase={patternBase}
        edits={edits}
        onEdits={setEdits}
      />
    );
  const normStep = (item: Step) => {
    const id = item.norm!;
    const rule = recommendation?.matched.find((m) => m.id === id);
    return (
      <NormStep
        id={id}
        norm={catalogNorms.find((n) => n.id === id)}
        reasons={rule?.reasons ?? []}
        rules={rule?.rules}
        draft={norms[id]}
        decider={decider}
        onChange={(d) => {
          setNorms((n) => ({ ...n, [id]: d }));
          setProblem(null);
        }}
      />
    );
  };

  const livePanel = (
    <LivePanel
      answers={answers}
      proposed={proposed}
      ruleCount={ruleCount}
      pending={pending || live.loading || candidate !== liveFile}
      unavailable={!!recommend.error || !!live.error}
      decided={decided}
      patternsKept={recommendation ? keptPatterns(patternBase, edits).length : undefined}
      catalogNorms={catalogNorms}
    />
  );

  if (express) {
    const confirming = step.kind === 'review';
    const checks = questions.find((q) => q.id === 'checks');
    return (
      <ExpressPage
        steps={steps}
        technologies={detectedTechnologies(questions)}
        live={livePanel}
        draftStatus={draftStatus}
        missing={steps.filter((s) => blocker(s, answers, norms) !== null)}
        name={String(answers.name ?? '')}
        nameField={field({ kind: 'question', chapter: 'projet', key: 'q:name', question: questions.find((q) => q.id === 'name')! })}
        checks={
          checks && (checks.proposed?.length || Array.isArray(own.checks))
            ? field({ kind: 'question', chapter: 'habitudes', key: 'q:checks', question: checks })
            : null
        }
        review={review}
        confirming={confirming}
        onUsage={changeUsage}
        question={field}
        norm={(item) => (
          <section aria-labelledby={`express-${item.norm}`}>
            <h3 className="onb-section-title" id={`express-${item.norm}`}>
              {normTitle(item.norm!, catalogNorms)}
            </h3>
            {normStep(item)}
          </section>
        )}
        pendingNorms={proposed.filter((id) => !norms[id]).length}
        onAcceptNorms={acceptNorms}
        waiting={pending}
        recommendError={recommend.error}
        onRetry={recommend.reload}
        problem={problem}
        draftError={draftError}
        onSubmit={() => {
          if (confirming || pending || recommend.error) return;
          if (blocked >= 0) {
            if (problem) focusProblem();
            return setProblem(`${stepTitle(steps[blocked]!)} : ${blocker(steps[blocked]!, answers, norms)}`);
          }
          go('review');
        }}
        onBack={() => go(confirming ? steps[0]!.key : null)}
        onPersonalise={() => setPicking(true)}
        heading={heading}
        form={form}
      />
    );
  }

  const c = chapter(step.chapter);
  const active = CHAPTERS.filter((ch) => steps.some((s) => s.chapter === ch.id));
  const chapterNumber = active.findIndex((x) => x.id === c.id) + 1;
  const q = step.question;
  const copy = q && step.kind === 'question' ? stepCopy(q) : null;
  const title =
    step.kind === 'review' ? 'Relis, puis scelle' : step.kind === 'norm' ? normTitle(step.norm!, catalogNorms) : (copy?.title ?? '');
  const waiting = pending && !!q && SHAPING.has(q.id);
  const last = index === steps.length - 1;

  return (
    <div className="onb">
      <TopBar
        topics={topics}
        path={path}
        onUsage={changeUsage}
        onTopics={() => setPicking(true)}
        onExpress={() => startUsage('individual')}
        index={index}
        total={steps.length}
      />
      <div className={`onb-body ${step.kind === 'review' ? 'onb-reviewing' : ''}`}>
        {step.kind !== 'review' && livePanel}
        <Rail chapters={active} steps={steps} current={step} answers={answers} norms={norms} onGo={go} />
        <main className="onb-stage" id="main">
          <div className="onb-banner" style={{ backgroundImage: `url(${roomImage(c.room)})` }}>
            <span className="onb-banner-tag pixel-font">
              {chapterNumber}. {c.title}
            </span>
          </div>
          <form ref={form} className="onb-card" onSubmit={next} noValidate>
            <FieldProblem.Provider value={problem ? 'onb-problem' : null}>
              <p className="onb-counter tiny muted">
                {step.kind === 'review' ? 'Dernière étape' : `Question ${index + 1} sur ${steps.length - 1}`}
              </p>
              {steps.findIndex((s) => s.chapter === step.chapter) === index && <p className="onb-chapter-lead">{c.lead}</p>}
              <h1 ref={heading} tabIndex={-1} className="onb-title" lang={copy?.lang}>
                {title.replace(/ ([?:!])/g, ' $1')}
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
                  <p>
                    <Icon name="eye" size={14} /> Le bouton <span className="onb-tip-sample">?</span> d’une réponse dit ce qu’elle change.
                  </p>
                </div>
              )}
              {step.kind === 'norm' && (
                <>
                  <p className="onb-detail">
                    Ton profil suggère ces règles. Choisis les consignes utiles, sans présumer des obligations du projet.
                  </p>
                  {normStep(step)}
                </>
              )}
              {step.kind === 'question' && q && field(step)}
              {step.kind === 'review' ? review : warning}
              {problem && (
                <p className="onb-problem" role="alert" id="onb-problem">
                  <Icon name="warn" size={14} /> {problem} Corrige le champ signalé, puis appuie sur Entrée ou sur Continuer.
                </p>
              )}
              <DraftSaveError error={draftError} />
              <p className="onb-keys tiny muted" role="status">
                {draftStatus}
              </p>
              <div className="onb-nav">
                <Button variant="ghost" icon="chevron" className="onb-back" onClick={back}>
                  Retour
                </Button>
                <span className="grow" />
                {step.kind !== 'review' && copy?.unsure && q && q.id !== 'name' && q.id !== 'personal_data' && (
                  <Button variant="ghost" onClick={() => dontKnow(q)}>
                    Je ne sais pas
                  </Button>
                )}
                {step.kind !== 'review' && (
                  <Button type="submit" variant="primary" busy={waiting} disabled={waiting || !!recommend.error || last}>
                    Continuer
                  </Button>
                )}
              </div>
              {step.kind !== 'review' && (
                <p className="onb-keys tiny muted">
                  <kbd>Entrée</kbd> pour continuer. Le nombre de questions évolue selon tes réponses.
                </p>
              )}
            </FieldProblem.Provider>
          </form>
        </main>
      </div>
    </div>
  );
}

function TopBar({
  path,
  onUsage,
  topics,
  onTopics,
  onExpress,
  index,
  total,
}: {
  path: string;
  onUsage: () => void;
  topics: Topics;
  onTopics: () => void;
  onExpress: () => void;
  index: number;
  total: number;
}) {
  const percent = total > 1 ? Math.round((index / (total - 1)) * 100) : 0;
  const name = currentSession()?.project.name;
  return (
    <header className="onb-top">
      <Brand />
      <span className="onb-top-project">
        Installation de <strong>{name}</strong> · parcours {path},{' '}
        {topics === null ? 'tous les thèmes' : `${topics.length} thème${topics.length > 1 ? 's' : ''}`}
      </span>
      <span className="grow" />
      <Button size="small" variant="ghost" onClick={onTopics}>
        Changer les thèmes
      </Button>
      <Button size="small" variant="ghost" onClick={onUsage}>
        Changer d’usage
      </Button>
      {path === 'personnalisé' && (
        <Button size="small" variant="ghost" onClick={onExpress}>
          Passer en express
        </Button>
      )}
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
  chapters,
  steps,
  current,
  answers,
  norms,
  onGo,
}: {
  chapters: typeof CHAPTERS;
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
        {chapters.map((c, i) => {
          const own = steps.filter((s) => s.chapter === c.id);
          if (!own.length) return null;
          const lastOwn = steps.indexOf(own[own.length - 1]!);
          const done = lastOwn < currentIndex && firstBlocked(own, answers, norms) < 0;
          const state = current.chapter === c.id ? 'current' : done ? 'done' : 'todo';
          return (
            <li key={c.id} className={`onb-rail-chapter ${state}`}>
              <button type="button" onClick={() => onGo(own[0]!.key)} aria-current={state === 'current' ? 'step' : undefined}>
                <span className="onb-rail-dot">{state === 'done' ? <Icon name="check" size={12} /> : i + 1}</span>
                <span>{c.title}</span>
              </button>
              {state === 'current' && own.length > 1 && (
                <ol className="plain onb-rail-steps">
                  {own.map((s) => {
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
