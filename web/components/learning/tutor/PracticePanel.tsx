'use client'

import { type ChangeEvent, type FormEvent, useEffect, useId, useRef, useState } from 'react'
import {
  ArrowRight,
  Camera,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  CircleHelp,
  Cpu,
  FileUp,
  ImagePlus,
  Lightbulb,
  LoaderCircle,
  MessageCircle,
  MonitorCheck,
  PenLine,
  RotateCcw,
  ScanLine,
  Sparkles,
  X,
  ZoomIn,
} from 'lucide-react'
import { mathImageUrl } from '@/lib/practice-api'
import { isChallenge, modelButton, modelIdentity } from './course'
import type { Assessment, PracticePanelProps, TutorQuestion } from './types'
import { useTutorDrafts, type TutorDrafts } from './useTutorDrafts'
import { CorrectionPanel } from './CorrectionPanel'
import { MathText } from './MathText'
import styles from './PracticePanel.module.css'

const sourceLabels = {
  drill: '原创练习',
  challenge: '进阶训练',
  curated: '精选真题',
  gaokao: '高考原卷',
  paper: '我的试卷',
} as const
const sources = Object.keys(sourceLabels) as (keyof typeof sourceLabels)[]
function groupOf(q: TutorQuestion) {
  if (isChallenge(q)) return 'challenge'
  return q.source === 'paper' && q.gaokao ? 'gaokao' : q.source
}
const verdicts = {
  correct: '答对了',
  partial: '部分正确',
  incorrect: '再想一想',
  ungraded: '待批改',
}
const origins = { model: 'AI 诊断', verified: '本地核对', ungraded: '未评分' }
const labels = {
  title: '练一练',
  upload: '添加试卷',
  browse: '切换练习题',
  prev: '上一题',
  next: '下一题',
  final: '最终答案',
  steps: '解题步骤',
  attach: '拍照或上传',
  camera: '拍摄解答图',
  remove: '移除解答图',
  submit: '提交作答',
  submitting: '批改中…',
  follow: '练推荐题',
  retry: '重新作答',
  edit: '补充作答',
  mode: '批改方式',
  source: '题目来源',
  progress: '掌握度变化',
  photo: '解答图预览',
}
const maxLength = 6000
const maxBytes = 8 * 1024 * 1024
const imageTypes = ['image/png', 'image/jpeg', 'image/webp']
type Photo = { file: File; service: string }
type PracticeDraft = { choice: string; steps: string; photo: Photo | null }

function PhotoPreview({ file }: { file: File }) {
  const preview = useRef<HTMLImageElement>(null)
  useEffect(() => {
    const url = URL.createObjectURL(file)
    if (preview.current) preview.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [file])
  // eslint-disable-next-line @next/next/no-img-element
  return <img ref={preview} alt={labels.photo} />
}

function questionName(question: TutorQuestion) {
  if (question.id < 0) return question.title
  return [question.year, question.paper, '第 ' + question.number + ' 题']
    .filter(Boolean)
    .join(' · ')
}

export function PracticePanel(props: PracticePanelProps & { visible?: boolean }) {
  const { topic, activeId, questions, onSelect, onUploadPaper, submitting } = props
  const drafts = useTutorDrafts<PracticeDraft>()
  const question = questions.find(q => q.id === activeId) ?? questions[0]
  const id = question?.id
  const scope = JSON.stringify([topic, id])
  const identity = modelIdentity(props.model)
  useEffect(() => {
    // Also forget photos on other questions, even if the learner later
    // switches back to the original model.
    drafts.updateAll(draft => (draft.photo ? { ...draft, photo: null } : draft))
  }, [drafts, identity])
  useEffect(() => {
    if (id != null && id !== activeId && !submitting) onSelect(id)
  }, [id, activeId, onSelect, submitting])

  const group = question ? questions.filter(q => groupOf(q) === groupOf(question)) : []
  const index = group.findIndex(q => q.id === id)
  return (
    <section lang="zh-CN" aria-label={topic + ' · ' + labels.title} className={styles.practice}>
      <header className={styles.header}>
        <div className={styles.row}>
          <PenLine size={18} className={styles.orange} aria-hidden />
          <h3>{labels.title}</h3>
          <span className={styles.subtle}>{topic + ' · ' + questions.length + ' 题'}</span>
        </div>
        <div className={styles.row}>
          <button
            className={styles.link}
            type="button"
            disabled={submitting}
            onClick={props.onModel}
          >
            <Cpu size={15} aria-hidden />
            {props.model.configured ? props.model.name + ' · ' : ''}
            {modelButton(props.model)}
          </button>
          <button
            className={styles.link}
            type="button"
            disabled={submitting}
            onClick={onUploadPaper}
          >
            <FileUp size={15} aria-hidden />
            {labels.upload}
          </button>
        </div>
      </header>
      {!question ? (
        <p className={styles.subtle}>{'这个知识点暂无练习。可以添加自己的试卷，或换个知识点。'}</p>
      ) : (
        <>
          <div role="group" aria-label={labels.source} className={styles.sources}>
            {sources.map(source => {
              const pool = questions.filter(q => groupOf(q) === source)
              if (!pool.length) return null
              return (
                <button
                  key={source}
                  type="button"
                  disabled={submitting}
                  aria-pressed={source === groupOf(question)}
                  onClick={() => {
                    if (source !== groupOf(question))
                      onSelect((pool.find(q => !q.tried) ?? pool[0]).id)
                  }}
                >
                  {sourceLabels[source]}
                  <span>{pool.length}</span>
                </button>
              )
            })}
          </div>
          <div className={styles.picker}>
            <div className={styles.selectBox}>
              <select
                aria-label={labels.browse}
                disabled={submitting}
                value={id}
                onChange={event => onSelect(Number(event.currentTarget.value))}
              >
                {group.map((item, i) => (
                  <option key={item.id} value={item.id}>
                    {String(i + 1).padStart(2, '0') +
                      '　' +
                      questionName(item) +
                      (item.tried ? ' · 已练' : '')}
                  </option>
                ))}
              </select>
              <ChevronDown size={15} aria-hidden />
            </div>
            {group.length > 1 && (
              <>
                <button
                  type="button"
                  aria-label={labels.prev}
                  disabled={submitting || index <= 0}
                  onClick={() => onSelect(group[index - 1].id)}
                >
                  <ChevronLeft size={17} aria-hidden />
                </button>
                <span className={styles.subtle}>
                  {index + 1} / {group.length}
                </span>
                <button
                  type="button"
                  aria-label={labels.next}
                  disabled={submitting || index >= group.length - 1}
                  onClick={() => onSelect(group[index + 1].id)}
                >
                  <ChevronRight size={17} aria-hidden />
                </button>
              </>
            )}
          </div>
          <Attempt
            key={JSON.stringify([scope, identity])}
            {...props}
            question={question}
            drafts={drafts}
            scope={scope}
          />
        </>
      )}
    </section>
  )
}

function Prompt({ question }: { question: TutorQuestion }) {
  const [broken, setBroken] = useState(false)
  return (
    <div className={styles.prompt}>
      <div className={styles.meta}>
        <strong>{question.kind}</strong>
        {isChallenge(question) && <strong className={styles.challenge}>{'进阶'}</strong>}
        <span>{question.tags.join(' · ')}</span>
        {question.personal_key && <span>{'个人录入参考答案'}</span>}
      </div>
      {question.id > 0 && !broken ? (
        <a
          href={mathImageUrl(question.id)}
          className={styles.paper}
          target="_blank"
          rel="noopener noreferrer"
        >
          {/* Authenticated page crops must keep the current workspace and browser cookies. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={mathImageUrl(question.id)}
            alt={question.title}
            onError={() => setBroken(true)}
          />
          <span>
            <ZoomIn size={13} aria-hidden />
            {'查看原图'}
          </span>
        </a>
      ) : (
        <p>{question.text || question.title}</p>
      )}
      {broken && (
        <span role="alert" className={styles.error}>
          {'题图加载失败，请刷新后重试。'}
        </span>
      )}
    </div>
  )
}

type AttemptProps = PracticePanelProps & {
  question: TutorQuestion
  drafts: TutorDrafts<PracticeDraft>
  scope: string
  visible?: boolean
}

function Attempt({
  question,
  model,
  onSelect,
  onSubmit,
  onCheck,
  onStudy,
  savedSolution,
  onModel,
  submitting,
  assessment,
  onFollow,
  onDiscuss,
  drafts,
  scope,
  visible = true,
}: AttemptProps) {
  const fieldId = useId()
  const service = modelIdentity(model)
  const [choice, setChoice] = useState(() => drafts.read(scope)?.choice ?? '')
  const [steps, setSteps] = useState(() => drafts.read(scope)?.steps ?? '')
  const [photo, setPhoto] = useState(() => {
    const saved = drafts.read(scope)?.photo
    return model.configured && model.vision && saved?.service === service ? saved : null
  })
  const [consent, setConsent] = useState('')
  const [error, setError] = useState('')
  const [waiting, setWaiting] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const camera = useRef<HTMLInputElement>(null)
  const result = assessment?.question_id === question.id ? assessment : null
  const busy = submitting || waiting
  const hasOptions = question.options.length > 0
  const multiple = question.kind === '多选题'
  const choiceQuestion = hasOptions || multiple || question.kind === '单选题'
  const needsVision = question.id > 0
  const canUseAI =
    model.configured && !!model.revision && !!model.name && (!needsVision || model.vision)
  const useAI = canUseAI && consent === service
  const allowPhoto = useAI && model.vision
  const image = allowPhoto && photo?.service === service ? photo.file : null
  const clean = steps.trim()
  const final = choice.trim()
  // Preserve pasted solutions, including ones with a final answer line.
  const solution = final ? [clean, '答案：' + final].filter(Boolean).join('\n') : clean
  const conflicting =
    !!final &&
    /(?:^|\n)\s*(?:(?:最终)?答案\s*[:：为是=]|(?:故|因此|所以|我)?选(?:择)?\s*[A-D])/i.test(clean)
  const tooLong = solution.length > maxLength
  const blocked = !visible || busy || conflicting || tooLong || (!solution && !image)
  const uploadHint =
    !model.configured || !model.revision || !model.name
      ? '使用 AI 诊断前，请先配置大模型 API。拍照诊断需要支持图片的模型。'
      : !model.vision
        ? needsVision
          ? '这道题含题图，请切换到支持图片的模型。'
          : '当前模型不支持图片。'
        : '选择 AI 诊断后可上传解答图。'

  useEffect(() => {
    // Acknowledged answers belong to review history, not a new attempt.
    // Keep only unfinished work. Blob URLs and consent never enter the cache.
    drafts.save(scope, !result && (choice || steps || photo) ? { choice, steps, photo } : null)
  }, [drafts, scope, choice, steps, photo, result])

  function attach(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0]
    event.currentTarget.value = ''
    if (!file) return
    setPhoto(null)
    if (!imageTypes.includes(file.type) || !file.size || file.size > maxBytes) {
      setError('请选择一张不超过 8 MB 的 JPG、PNG 或 WebP 图片。')
      return
    }
    setError('')
    setPhoto({ file, service })
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (blocked) return
    setError('')
    setWaiting(true)
    try {
      await onSubmit({
        solution,
        image,
        use_ai: useAI,
        ...(useAI ? { model_revision: model.revision } : {}),
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '提交失败，请重试。')
    } finally {
      setWaiting(false)
    }
  }

  function retry() {
    if (result?.verdict !== 'ungraded') {
      setSteps('')
      setChoice('')
      setPhoto(null)
      setConsent('')
    }
    setError('')
    onSelect(question.id)
  }

  return (
    <>
      <Prompt question={question} />
      {result ? (
        <Review
          result={result}
          solution={savedSolution ?? solution}
          onCheck={onCheck}
          onStudy={onStudy}
          photo={visible && image ? photo : null}
          onFollow={onFollow}
          onDiscuss={onDiscuss}
          retry={retry}
          busy={busy}
        />
      ) : (
        <form onSubmit={submit} className={styles.form}>
          {choiceQuestion ? (
            <fieldset
              className={styles.options}
              data-compact={!hasOptions}
              data-long={question.options.some(option => option.length > 10)}
              disabled={busy}
              aria-label={labels.final}
            >
              {(hasOptions ? question.options : ['', '', '', '']).map((option, index) => {
                const letter = String.fromCharCode(65 + index)
                return (
                  <label key={letter}>
                    <input
                      type={multiple ? 'checkbox' : 'radio'}
                      name={fieldId + '-answer'}
                      value={letter}
                      checked={choice.includes(letter)}
                      onChange={event =>
                        setChoice(
                          !multiple
                            ? letter
                            : event.currentTarget.checked
                              ? (choice + letter).split('').sort().join('')
                              : choice.replace(letter, '')
                        )
                      }
                    />
                    <span>{letter}</span>
                    {option}
                  </label>
                )
              })}
            </fieldset>
          ) : (
            question.kind === '填空题' && (
              <label className={styles.answer}>
                <strong>{labels.final}</strong>
                <input
                  value={choice}
                  onChange={event => setChoice(event.target.value)}
                  disabled={busy}
                  maxLength={120}
                  autoComplete="off"
                  placeholder={'输入整数、分数或小数'}
                />
              </label>
            )
          )}
          <div className={styles.writing}>
            <div className={styles.row}>
              <label htmlFor={fieldId}>
                <strong>{labels.steps}</strong>
              </label>
              <span className={styles.subtle}>
                {question.verified ? '可只提交答案' : '请写出推导和结论'}
              </span>
              {choiceQuestion && choice && (
                <button
                  type="button"
                  className={styles.link}
                  onClick={() => setChoice('')}
                  disabled={busy}
                >
                  {'取消选项'}
                </button>
              )}
            </div>
            <textarea
              id={fieldId}
              value={steps}
              onChange={event => setSteps(event.target.value)}
              disabled={busy}
              maxLength={maxLength}
              rows={3}
              placeholder={
                question.verified
                  ? '写下你的思路，例如先列出已知条件，再代入公式…'
                  : '把关键步骤分行写下，或选择 AI 诊断并上传解答图。'
              }
            />
            {solution.length > 5500 && (
              <span className={styles.subtle}>{solution.length + ' / ' + maxLength}</span>
            )}
            {conflicting && (
              <p role="alert" className={styles.error}>
                {'最终答案已单独填写，请移除步骤里的答案行，或清空上方作答。'}
              </p>
            )}
            {tooLong && (
              <p role="alert" className={styles.error}>
                {'请将步骤和答案合计缩短至 6000 字以内。'}
              </p>
            )}
          </div>
          <div role="group" aria-label={labels.mode} className={styles.modes}>
            <button
              type="button"
              aria-pressed={!useAI}
              disabled={busy}
              onClick={() => {
                setConsent('')
                setPhoto(null)
                setError('')
              }}
            >
              <MonitorCheck size={15} aria-hidden />
              {'本地核对'}
            </button>
            <button
              type="button"
              aria-pressed={useAI}
              disabled={busy}
              onClick={() => {
                if (!canUseAI) return onModel()
                if (photo && photo.service !== service) setPhoto(null)
                setConsent(service)
                setError('')
              }}
            >
              <Sparkles size={15} aria-hidden />
              {'AI 诊断'}
            </button>
          </div>
          <p className={styles.privacy} aria-live="polite">
            {useAI ? (
              <>
                {'提交后，题目和作答' + (model.vision ? '（含所附图片）' : '') + '将发送给 '}
                <strong>{model.name}</strong>
                {'。请勿上传姓名、学号等个人信息。'}
              </>
            ) : (
              <>
                {question.personal_key
                  ? '将按个人录入的参考答案在本地核对，请确认答案可靠。'
                  : question.verified
                    ? '答案在本地核对，不会发送给外部模型。'
                    : '此题暂无标准答案。本地提交仅保留作答，不改变掌握度。'}
                {!canUseAI
                  ? ' ' + uploadHint
                  : model.vision
                    ? ' 选择 AI 诊断后可拍照或上传解答图。'
                    : ' 选择 AI 诊断后可分析文字步骤。'}
              </>
            )}
          </p>
          {photo && !image && (
            <p className={styles.privacy}>
              {'这道题有未提交的照片。选择 AI 诊断可预览，选择本地核对可移除。'}
            </p>
          )}
          {visible && image && photo && (
            <div className={styles.thumbnail}>
              <PhotoPreview file={photo.file} />
              <span>{photo.file.name}</span>
              <button
                type="button"
                aria-label={labels.remove}
                className={styles.link}
                disabled={busy}
                onClick={() => setPhoto(null)}
              >
                <X size={16} aria-hidden />
              </button>
            </div>
          )}
          {error && (
            <p role="alert" className={styles.error}>
              {error}
            </p>
          )}
          <div className={styles.actions}>
            {allowPhoto && (
              <>
                <input
                  type="file"
                  hidden
                  aria-label={labels.attach}
                  accept={imageTypes.join(',')}
                  ref={fileInput}
                  disabled={busy}
                  onChange={attach}
                />
                <input
                  type="file"
                  hidden
                  aria-label={labels.camera}
                  accept="image/*"
                  capture="environment"
                  ref={camera}
                  disabled={busy}
                  onChange={attach}
                />
                <button
                  type="button"
                  disabled={busy}
                  className={styles.camera}
                  onClick={() => camera.current?.click()}
                >
                  <Camera size={16} aria-hidden />
                  {'拍照'}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  className={styles.outline}
                  onClick={() => fileInput.current?.click()}
                >
                  <ImagePlus size={16} aria-hidden />
                  {image ? '更换图片' : '上传图片'}
                </button>
              </>
            )}
            {useAI && !model.vision && <span className={styles.subtle}>{uploadHint}</span>}
            <button type="submit" className={styles.primary} disabled={blocked}>
              {busy ? (
                <LoaderCircle size={16} className={styles.spin} aria-hidden />
              ) : (
                <Check size={16} aria-hidden />
              )}
              {busy ? labels.submitting : useAI ? '发送并诊断' : labels.submit}
            </button>
          </div>
        </form>
      )}
    </>
  )
}

function Review({
  result,
  solution,
  photo,
  onFollow,
  onDiscuss,
  onCheck,
  onStudy,
  retry,
  busy,
}: {
  result: Assessment
  solution: string
  photo: Photo | null
  onFollow: PracticePanelProps['onFollow']
  onDiscuss?: PracticePanelProps['onDiscuss']
  onCheck?: PracticePanelProps['onCheck']
  onStudy?: PracticePanelProps['onStudy']
  retry: () => void
  busy: boolean
}) {
  const { verdict, changes } = result
  const check = onCheck ? result.correction : undefined
  const recommendation = check ? null : result.recommendation
  const pending = verdict === 'ungraded'
  const Icon = verdict === 'correct' ? CircleCheck : pending ? CircleHelp : ScanLine
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (!result.correction?.revision) heading.current?.focus()
  }, [result])

  return (
    <div className={styles.review}>
      <div className={styles.header}>
        <h4
          tabIndex={-1}
          ref={heading}
          className={verdict === 'correct' ? styles.good : styles.orange}
        >
          <Icon size={19} aria-hidden />
          {check?.stage === 'passed' ? '原题回顾' : verdicts[verdict]}
        </h4>
        <span className={styles.subtle}>{origins[result.source]}</span>
      </div>
      {(solution || photo) && (
        <details className={styles.submission}>
          <summary>{'查看我的作答'}</summary>
          {solution && <p>{solution}</p>}
          {photo && <PhotoPreview file={photo.file} />}
        </details>
      )}
      <p className={styles.feedback}>
        <MathText text={result.feedback} />
      </p>
      {check && onCheck && (
        <CorrectionPanel
          key={check.id + '|' + check.revision}
          check={check}
          onCheck={onCheck}
          busy={busy}
          onStudy={onStudy}
          retry={retry}
        />
      )}
      {result.steps.length > 0 && (
        <ol className={styles.steps}>
          {result.steps.map((step, index) => (
            <li key={index}>
              <span aria-hidden>{index + 1}</span>
              <p>
                <MathText text={step} />
              </p>
            </li>
          ))}
        </ol>
      )}
      {!check && result.next_hint && (
        <div className={styles.hint}>
          <Lightbulb size={16} aria-hidden />
          <p>{result.next_hint}</p>
        </div>
      )}
      {!!changes.length && (
        <div aria-label={labels.progress} role="group" className={styles.changes}>
          <strong>{check ? '原题作答 · ' + labels.progress : labels.progress}</strong>
          {changes.map(({ name, before, after }) => (
            <div key={name}>
              <span>{name}</span>
              <span>{before === null ? '待测' : before + '%'}</span>
              <ArrowRight size={13} aria-hidden />
              <strong className={before != null && after < before ? styles.orange : styles.good}>
                {after + '%'}
              </strong>
            </div>
          ))}
        </div>
      )}
      {recommendation && (
        <div className={styles.next}>
          <strong>{'下一题 · ' + recommendation.topic + '　' + recommendation.title}</strong>
          <p className={styles.subtle}>{recommendation.reason}</p>
        </div>
      )}
      <div className={styles.actions}>
        {!check && (
          <button type="button" disabled={busy} onClick={retry} className={styles.outline}>
            <RotateCcw size={15} aria-hidden />
            {pending ? labels.edit : labels.retry}
          </button>
        )}
        {onDiscuss && !pending && (
          <button type="button" disabled={busy} onClick={onDiscuss} className={styles.outline}>
            <MessageCircle size={15} aria-hidden />
            {'追问这道题'}
          </button>
        )}
        {recommendation && (
          <button
            type="button"
            disabled={busy}
            className={styles.primary}
            onClick={() => onFollow(recommendation)}
          >
            {labels.follow}
            <ArrowRight size={15} aria-hidden />
          </button>
        )}
      </div>
    </div>
  )
}
