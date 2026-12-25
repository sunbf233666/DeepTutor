'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import {
  ArrowRight,
  BookMarked,
  BookOpen,
  ChartNoAxesCombined,
  LibraryBig,
  ChevronDown,
  FileUp,
  ListTree,
  LoaderCircle,
  MessageSquare,
  PenLine,
  Settings2,
  Cpu,
  X,
} from 'lucide-react'
import { ensureLanguage } from '@/i18n/init'
import { FeaturePage } from '@/components/layout/FeaturePage'
import { PracticePanel } from './PracticePanel'
import { GoalForm, StartCourse } from './StartCourse'
import { Lesson, Review, TopicRail } from './StudyPanels'
import { Collection } from './Collection'
import { Conversation } from './Conversation'
import { ModelPicker } from './ModelPicker'
import { PaperLibrary, StudyModal, VaultTools } from './StudyTools'
import {
  findGuide,
  localModel,
  modelButton,
  percent,
  syncWarning,
  type Course,
  type Snapshot,
  type Tool,
  type View,
} from './course'
import type { Assessment, CheckInput, Recommendation, Submission, TutorModel } from './types'
import * as api from './requests'
import s from './Tutor.module.css'

const labels = { dismiss: '收起提示', method: '学习方式', outside: '这道题超出了当前年级' }

const panels = [
  { id: 'learn', label: '学一学', icon: BookOpen },
  { id: 'practice', label: '练一练', icon: PenLine },
  { id: 'chat', label: '问家教', icon: MessageSquare },
  { id: 'review', label: '学习记录', icon: ChartNoAxesCombined },
] as const
const toolTitle: Record<Tool, string> = {
  profile: '调整学习目标',
  vault: 'Obsidian 学习库',
  papers: '我的试卷',
  collection: '精选题库',
  map: '选择知识点',
}

export function TutorPage() {
  const params = useSearchParams()
  return (
    <TutorWorkspace
      key={params.get('dt_workspace') ?? params.get('workspace') ?? ''}
      start={params.get('topic') ?? ''}
      question={params.get('question')}
      practice={params.get('practice') === '1'}
    />
  )
}

function firstExercise({ questions, checks }: Course) {
  const active = checks?.find(
    c => c.correction && ['repair', 'transfer', 'reteach'].includes(c.correction.stage)
  )
  if (active && questions.some(q => q.id === active.question_id)) return active.question_id
  return (
    questions.find(q => !q.tried && q.verified)?.id ??
    questions.find(q => !q.tried)?.id ??
    questions[0]?.id ??
    null
  )
}

function messageOf(error: unknown) {
  return error instanceof Error ? error.message : '连接失败，请重试。'
}

function writeLink(next: View, topic: string | undefined, id: number | null) {
  const url = new URL(window.location.href)
  if (topic) url.searchParams.set('topic', topic)
  if (next === 'practice') url.searchParams.set('practice', '1')
  else url.searchParams.delete('practice')
  if (next === 'practice' && id !== null) url.searchParams.set('question', String(id))
  else url.searchParams.delete('question')
  window.history.replaceState(null, '', url.toString())
}

function TutorWorkspace({
  start,
  practice,
  question,
}: {
  start: string
  practice: boolean
  question: string | null
}) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [view, setView] = useState<View>(practice ? 'practice' : 'learn')
  const [tool, setTool] = useState<Tool | null>(null)
  const [modelDialog, setModelDialog] = useState<string | null>(null)
  const [qid, setQid] = useState<number | null>(null)
  const [outside, setOutside] = useState<{ topic: string; id: number } | null>(null)
  const [methodQuery, setMethodQuery] = useState('')
  const [assessment, setAssessment] = useState<Assessment | null>(null)
  const [restarted, setRestarted] = useState('')
  const scroller = useRef<HTMLElement>(null)
  const discuss = useRef<() => void>(null)
  const lock = useRef(false)
  const initial = useRef(start)
  const requested = useRef(practice ? question : null)
  // An uncertain response may already have been committed. Navigating or
  // sending a chat message must not turn a retry into a second assessment.
  const attempts = useRef(new Map<string, { key: string; id: string }>())
  const chats = useRef(new Map<string, { key: string; id: string }>())
  const photos = useRef(new WeakMap<File, string>())
  const course = snapshot?.profile ? (snapshot as Course) : null
  const savedCheck = course?.checks?.find(
    row => row.question_id === qid && row.correction?.id !== restarted
  )
  const review = assessment ?? savedCheck ?? null
  const savedSolution = review?.correction
    ? course?.attempts.find(row => row.review.correction?.id === review.correction?.id)?.solution
    : undefined
  const updateModel = useCallback((model: TutorModel) => {
    setSnapshot(previous => (previous ? { ...previous, model } : previous))
  }, [])

  function chooseModel() {
    setError('')
    setNotice('')
    setModelDialog('')
  }

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function read() {
      try {
        const [result] = await Promise.all([
          api.getCourse(initial.current, signal),
          ensureLanguage('zh'),
        ])
        if (!signal.aborted) {
          setSnapshot(result)
          if (result.profile) {
            const fresh = result as Course
            const target = fresh.questions.find(q => String(q.id) === requested.current)
            setQid(target?.id ?? firstExercise(fresh))
            if (requested.current !== null && !target) {
              setView('learn')
              setError('这个链接里的题目已不在当前题库或知识点中，请重新选题。')
              writeLink('learn', fresh.current.name, null)
            }
          }
        }
      } catch (reason) {
        if (signal.aborted) return
        if (initial.current) {
          const result = await api.getCourse('', signal)
          if (!signal.aborted) {
            setSnapshot(result)
            if (result.profile) {
              const fresh = result as Course
              setQid(firstExercise(fresh))
              setView('learn')
              writeLink('learn', fresh.current.name, null)
            }
          }
        }
        if (!signal.aborted) setError(messageOf(reason))
      }
    }
    void read()
      .catch(reason => {
        if (!signal.aborted) setError(messageOf(reason))
      })
      .finally(() => {
        if (!signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [])

  function requestId(
    pending: Map<string, { key: string; id: string }>,
    scope: string,
    key: string
  ) {
    const previous = pending.get(scope)
    if (previous?.key === key) return previous.id
    const id = crypto.randomUUID()
    pending.set(scope, { key, id })
    return id
  }

  async function run(action: () => Promise<void>, propagate = false, usesAI = false) {
    if (lock.current) return false
    lock.current = true
    setBusy(true)
    setNotice('')
    setError('')
    try {
      await action()
      return true
    } catch (reason) {
      if (usesAI && reason instanceof Error && reason.name === 'TutorModelChanged') {
        // Never retry against a changed model. A fresh read may discover the
        // same display name with different credentials or permissions.
        updateModel(localModel)
        setModelDialog(reason.message)
        return false
      }
      setError(messageOf(reason))
      if (propagate) throw reason
      return false
    } finally {
      lock.current = false
      setBusy(false)
    }
  }

  function openTool(next: Tool | null) {
    setOutside(null)
    setNotice('')
    setError('')
    setTool(next)
  }

  function switchView(next: View, topic = course?.current.name, questionId = qid) {
    setTool(null)
    setView(next)
    if (scroller.current) scroller.current.scrollTop = 0
    writeLink(next, topic, questionId)
  }

  function selectQuestion(id: number | null) {
    setQid(id)
    setAssessment(null)
  }

  function pick(name: string, next: View = 'learn', id?: number, query = '') {
    void run(async () => {
      const state = await api.getCourse(name)
      if (!state.profile) throw new Error('请先创建课程。')
      const fresh = state as Course
      if (id !== undefined && !fresh.questions.some(question => question.id === id)) {
        throw new Error('题库已更新，当前知识点下没有这道题。')
      }
      setSnapshot(fresh)
      setMethodQuery(query)
      const target = id ?? firstExercise(fresh)
      selectQuestion(target)
      switchView(next, name, target)
    })
  }

  function create(goal: string) {
    void run(async () => {
      const fresh = await api.createCourse(goal)
      const guides = fresh.current.lesson.guides ?? []
      const match = findGuide(guides, goal)
      setMethodQuery(guides[match]?.title ?? '')
      setSnapshot(fresh)
      selectQuestion(firstExercise(fresh))
      switchView('learn', fresh.current.name)
    })
  }

  function studyOutsideGrade() {
    if (!outside) return
    const { topic, id } = outside
    void run(async () => {
      const fresh = await api.createCourse('高三总复习，先练' + topic)
      // A successful change is durable even if a concurrent paper edit or a
      // failed follow-up request prevents opening this particular question.
      setSnapshot(fresh)
      setOutside(null)
      setMethodQuery('')
      selectQuestion(firstExercise(fresh))
      switchView('learn', fresh.current.name)
      const state = fresh.current.name === topic ? fresh : await api.getCourse(topic)
      if (!state.profile || !(state as Course).questions.some(q => q.id === id)) {
        throw new Error('学习地图已更新，这道题的标签有变化，请回到「我的试卷」重新选择。')
      }
      setSnapshot(state)
      selectQuestion(id)
      switchView('practice', topic, id)
    })
  }

  function follow(item: Recommendation) {
    pick(item.topic, 'practice', item.id)
  }

  async function refresh() {
    setSnapshot(await api.getCourse(course?.current.name))
  }

  async function submit(answer: Submission) {
    if (!course) return
    const id = qid ?? course.questions[0]?.id
    if (!id) return
    const topic = course.current.name
    await run(
      async () => {
        const scope = JSON.stringify([topic, id])
        const image = answer.image
        if (image && !photos.current.has(image)) photos.current.set(image, crypto.randomUUID())
        const key = JSON.stringify([
          answer.solution,
          answer.use_ai,
          answer.model_revision,
          image && photos.current.get(image),
        ])
        const request = requestId(attempts.current, scope, key)
        const result = await api.submitAttempt(topic, id, answer, request)
        setQid(id)
        setAssessment(result)
        await refresh()
        attempts.current.delete(scope)
      },
      true,
      answer.use_ai
    )
  }

  async function checkStep(input: CheckInput) {
    await run(async () => {
      const result = await api.checkCorrection(input)
      setAssessment(result)
      await refresh()
    }, true)
  }

  async function send(message: string, ai: boolean) {
    if (!course) return false
    const topic = course.current.name
    return run(
      async () => {
        const revision = ai ? course.model.revision : undefined
        const request = requestId(chats.current, topic, JSON.stringify([message, ai, revision]))
        await api.tutorChat(topic, message, ai, request, revision)
        await refresh()
        chats.current.delete(topic)
      },
      false,
      ai
    )
  }

  const alert = (error || notice) && (
    <div className={error ? s.warning : s.success} role={error ? 'alert' : 'status'}>
      <span>{error || notice}</span>
      <button
        type="button"
        aria-label={labels.dismiss}
        onClick={() => {
          setError('')
          setNotice('')
        }}
      >
        <X size={16} />
      </button>
    </div>
  )

  const current = course?.current
  const warning = course && syncWarning(course.vault)
  return (
    <FeaturePage scrollRef={scroller}>
      <div className={s.tutor} lang="zh-CN">
        {!tool && alert}
        {loading ? (
          <div className={s.loading} role="status">
            <LoaderCircle className="animate-spin" size={22} />
            {'正在打开学习地图…'}
          </div>
        ) : !snapshot ? (
          <button className={s.primary} onClick={() => window.location.reload()}>
            {'重新连接'}
          </button>
        ) : !course || !current ? (
          <StartCourse state={snapshot} busy={busy} onCreate={create} onModel={chooseModel} />
        ) : (
          <>
            <header className={s.courseHead}>
              <div>
                <h1>
                  {course.profile.grade + '数学'}
                  {course.rehearsal && <span className={s.rehearsal}>{'彩排模式'}</span>}
                </h1>
                <button
                  type="button"
                  className={s.goalLink}
                  disabled={busy}
                  onClick={() => openTool('profile')}
                >
                  <Settings2 size={14} />
                  {course.profile.goal}
                </button>
              </div>
              <div className={s.tools}>
                {view !== 'practice' && view !== 'chat' && (
                  <button
                    type="button"
                    className={s.secondary}
                    disabled={busy}
                    onClick={chooseModel}
                  >
                    <Cpu size={15} aria-hidden />
                    {course.model.configured ? '家教模型' : modelButton(course.model)}
                  </button>
                )}
                <button
                  type="button"
                  className={s.secondary}
                  disabled={busy}
                  onClick={() => openTool('collection')}
                >
                  <LibraryBig size={15} />
                  {'精选题库'}
                </button>
                <button
                  type="button"
                  className={s.secondary}
                  disabled={busy}
                  onClick={() => openTool('papers')}
                >
                  <FileUp size={15} />
                  {'我的试卷'}
                </button>
                <button
                  type="button"
                  className={s.secondary}
                  disabled={busy}
                  onClick={() => openTool('vault')}
                >
                  <BookMarked size={15} />
                  {'Obsidian'}
                  <i data-warning={Boolean(warning)} />
                </button>
              </div>
            </header>
            {warning && (
              <button type="button" className={s.warning} onClick={() => openTool('vault')}>
                {warning}
                <ArrowRight size={16} />
              </button>
            )}
            <div className={s.grid}>
              <aside className={s.desktopRail}>
                <TopicRail
                  key={current.chapter}
                  state={course}
                  busy={busy}
                  onPick={(name, query) => pick(name, 'learn', undefined, query)}
                />
              </aside>
              <div className={s.work}>
                <div className={s.topicHead}>
                  <div>
                    <button
                      type="button"
                      className={s.breadcrumb}
                      disabled={busy}
                      onClick={() => openTool('map')}
                    >
                      <ListTree size={15} />
                      {current.book + ' / ' + current.chapter}
                      <ChevronDown size={14} />
                    </button>
                    <h2>{current.name}</h2>
                  </div>
                  <button
                    type="button"
                    className={s.score}
                    onClick={() => switchView('review')}
                    disabled={busy}
                  >
                    <strong>{percent(current.mastery)}</strong>
                    <span>{'掌握度 · 已评 ' + current.attempts + ' 次'}</span>
                  </button>
                </div>
                <div className={s.tabs} role="group" aria-label={labels.method}>
                  {panels.map(({ id, label, icon: Icon }) => (
                    <button
                      type="button"
                      key={id}
                      aria-pressed={view === id}
                      onClick={() => switchView(id)}
                      disabled={busy}
                    >
                      <Icon size={16} />
                      {label}
                    </button>
                  ))}
                </div>
                <div hidden={view !== 'learn'}>
                  {view === 'learn' && (
                    <Lesson
                      methodQuery={methodQuery}
                      state={course}
                      onView={switchView}
                      onFollow={follow}
                    />
                  )}
                </div>
                <div hidden={view !== 'practice'}>
                  <PracticePanel
                    visible={view === 'practice'}
                    topic={current.name}
                    questions={course.questions}
                    activeId={qid}
                    onSelect={id => {
                      if (id === qid && review?.correction) setRestarted(review.correction.id)
                      selectQuestion(id)
                      if (view === 'practice') writeLink(view, current.name, id)
                    }}
                    onSubmit={submit}
                    assessment={review}
                    onCheck={checkStep}
                    onStudy={() => switchView('learn')}
                    savedSolution={savedSolution}
                    submitting={busy}
                    model={course.model}
                    onModel={chooseModel}
                    onFollow={follow}
                    onUploadPaper={() => openTool('papers')}
                    onDiscuss={
                      review && course.attempts[0]?.review.question_id === review.question_id
                        ? () => {
                            switchView('chat')
                            discuss.current?.()
                          }
                        : undefined
                    }
                  />
                </div>
                <div hidden={view !== 'chat'}>
                  <Conversation
                    state={course}
                    busy={busy}
                    discuss={discuss}
                    onSend={send}
                    onModel={chooseModel}
                    onSave={(text, previous) =>
                      run(async () => {
                        await api.noteUpdate(current.name, text, previous)
                        await refresh()
                      })
                    }
                    onPick={name => pick(name, 'chat')}
                    onVault={() => openTool('vault')}
                  />
                </div>
                {view === 'review' && (
                  <Review
                    state={course}
                    onTry={(name, id) => pick(name, 'practice', id)}
                    onFollow={follow}
                  />
                )}
              </div>
            </div>
            {tool && (
              <StudyModal
                title={toolTitle[tool]}
                wide={tool === 'papers' || tool === 'collection'}
                busy={busy}
                onClose={() => openTool(null)}
              >
                {!outside && alert}
                {tool === 'map' && (
                  <TopicRail
                    state={course}
                    busy={busy}
                    onPick={(name, query) => pick(name, 'learn', undefined, query)}
                  />
                )}
                {tool === 'profile' && <GoalForm state={course} busy={busy} onCreate={create} />}
                {tool === 'vault' && (
                  <VaultTools
                    state={course}
                    busy={busy}
                    onSync={read =>
                      void run(async () => {
                        const result = await api.syncVault(read)
                        await refresh()
                        setNotice(
                          read
                            ? '已读取 ' + result.imported + ' 个知识点的补充。'
                            : '已检查学习库，请查看同步状态。'
                        )
                      })
                    }
                    onDownload={() => void run(api.downloadVault)}
                  />
                )}
                {tool === 'collection' && (
                  <Collection
                    items={course.collection}
                    topics={course.topics}
                    busy={busy}
                    onPractice={(topic, id) => pick(topic, 'practice', id)}
                  />
                )}
                {tool === 'papers' && (
                  <PaperLibrary
                    state={course}
                    onSaved={() =>
                      void run(async () => {
                        await api.syncVault()
                        await refresh()
                      })
                    }
                    onPractice={(tags, id) => {
                      const first = tags.find(tag => course.topics.some(t => t.name === tag))
                      if (first) pick(first, 'practice', id)
                      else if (tags.length && course.profile.grade !== '高三') {
                        setError('')
                        setNotice('')
                        setOutside({ topic: tags[0], id })
                      } else setError('暂时找不到这道题的知识点，请更新学习地图后重试。')
                    }}
                  />
                )}
              </StudyModal>
            )}
            {outside && tool === 'papers' && (
              <StudyModal title={labels.outside} busy={busy} onClose={() => openTool('papers')}>
                <div className={s.stack}>
                  {alert}
                  <p>
                    {'「' +
                      outside.topic +
                      '」不在' +
                      course.profile.grade +
                      '的学习地图中。切换到高三总复习后会更新学习目标和 Obsidian 地图。原有的笔记、掌握度和作答记录都会保留。'}
                  </p>
                  <div className={s.buttonRow}>
                    <button
                      type="button"
                      className={s.secondary}
                      disabled={busy}
                      onClick={() => openTool('papers')}
                    >
                      {'留在当前课程'}
                    </button>
                    <button
                      type="button"
                      className={s.primary}
                      disabled={busy}
                      onClick={studyOutsideGrade}
                    >
                      {busy ? '正在更新学习地图…' : '切换到高三总复习并练这道题'}
                    </button>
                  </div>
                </div>
              </StudyModal>
            )}
          </>
        )}
        {snapshot && modelDialog !== null && (
          <ModelPicker
            onUpdate={updateModel}
            onClose={() => setModelDialog(null)}
            warning={modelDialog}
          />
        )}
      </div>
    </FeaturePage>
  )
}
