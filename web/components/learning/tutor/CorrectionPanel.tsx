'use client'

import { useEffect, useRef, useState } from 'react'
import { ArrowRight, BookOpen, Check, CircleHelp, Lightbulb, ScanLine } from 'lucide-react'
import type { CheckInput, CheckSummary, Correction, PracticePanelProps } from './types'
import { MathText } from './MathText'
import s from './CorrectionPanel.module.css'
import ui from './PracticePanel.module.css'

const labels = {
  sequence: '验证进度',
  field: '整数、小数或分数',
  step: '这一步的答案',
  answer: '换题答案',
  assist: '补讲',
  topic: '自测答案',
  retry: '重新练原题',
  heading: '订正与换题',
}

export function verificationLabel(check: CheckSummary) {
  const topicOnly = check.origin === 'topic'
  switch (check.stage) {
    case 'repair':
      return topicOnly ? '待重算原题' : '关键步待订正'
    case 'transfer':
      return topicOnly ? '待知识点自测' : '关键步已订正 · 待独立换题'
    case 'reteach':
      return '换题未通过 · 补讲后再测'
    case 'review':
      return '建议补学 · 换题未通过'
    case 'passed':
      return topicOnly ? '已完成同知识点自测' : '关键步已订正 · 换题通过'
  }
}

export function VerificationSummary({ check }: { check: CheckSummary }) {
  return (
    <p className={s.summary} data-good={check.stage === 'passed'}>
      <strong>{verificationLabel(check)}</strong>
      <span>{check.method}</span>
      {!!(check.repair_errors + check.transfer_errors) && (
        <span>
          {'订正未通过 ' +
            check.repair_errors +
            ' 次 · 换题未通过 ' +
            check.transfer_errors +
            ' 次'}
        </span>
      )}
    </p>
  )
}

function Progress({ check }: { check: Correction }) {
  const topicOnly = check.origin === 'topic'
  const current = check.stage === 'repair' ? 0 : check.stage === 'passed' ? 2 : 1
  const names = [
    topicOnly ? '重算原题' : '改正关键步',
    topicOnly ? '同考点练习' : '独立换题',
    '回原题验证',
  ]
  return (
    <ol aria-label={labels.sequence} className={s.progress}>
      {names.map((item, n) => (
        <li key={item} aria-current={n === current ? 'step' : undefined} data-done={n < current}>
          <span>{n < current ? <Check size={14} aria-hidden /> : n + 1}</span>
          {item}
        </li>
      ))}
    </ol>
  )
}

export function CorrectionPanel({
  check,
  busy,
  onCheck,
  onStudy,
  retry,
}: {
  check: Correction
  busy: boolean
  onCheck: NonNullable<PracticePanelProps['onCheck']>
  onStudy?: () => void
  retry: () => void
}) {
  const [answer, setAnswer] = useState('')
  const [working, setWorking] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const heading = useRef<HTMLHeadingElement>(null)
  const stage = check.stage
  const topicOnly = check.origin === 'topic'
  const needsInput = stage === 'repair' || stage === 'transfer'
  const readyForRetry = stage === 'passed' || stage === 'review'
  const disabled = busy || pending
  const field = topicOnly && stage === 'repair' ? '数值或选项字母' : labels.field
  const title = {
    repair: topicOnly ? '重新算出原题结果' : '只改原题中这一步',
    transfer: topicOnly ? '再练同一个知识点' : '换个题面，自己用一次',
    reteach: '先看哪里卡住，再换题',
    review: '这一步还需要巩固',
    passed: topicOnly ? '同知识点自测完成' : '同一方法，换题也做对了',
  }[stage]
  useEffect(() => {
    if (check.revision > 0) heading.current?.focus({ preventScroll: true })
  }, [check.revision])
  async function send(action: CheckInput['action']) {
    if (disabled) return
    setError('')
    setPending(true)
    try {
      await onCheck({
        id: check.id,
        revision: check.revision,
        action,
        answer: answer.trim(),
        working: working.trim(),
      })
    } catch (e) {
      setError(e instanceof Error ? e.message : '暂时不能核对，请再试一次。')
    } finally {
      setPending(false)
    }
  }
  return (
    <section className={s.panel} aria-label={labels.heading} data-good={stage === 'passed'}>
      <Progress check={check} />
      <div className={s.caption}>
        <span>{check.method}</span>
        <span>
          {topicOnly
            ? '个人答案 · 不计分'
            : check.origin === 'template'
              ? '个人卷题型匹配 · 自测不计分'
              : check.origin === 'model'
                ? 'AI 出题 · 自测不计分'
                : '已核实题目 · 本地判分'}
        </span>
      </div>
      <h4 tabIndex={-1} ref={heading}>
        {title}
      </h4>
      {check.quote && stage === 'repair' && (
        <blockquote className={s.quote}>
          <ScanLine size={16} aria-hidden />
          <div>
            <strong>
              {check.quote_source === 'image'
                ? '从解答图中读到的步骤，请核对识别内容'
                : '你写的这一步'}
            </strong>
            <p>
              <MathText text={check.quote} />
            </p>
          </div>
        </blockquote>
      )}
      {check.feedback && (
        <p role="status">
          <MathText text={check.feedback} />
        </p>
      )}
      {check.reteach && (
        <aside aria-label={labels.assist} className={s.reteach}>
          <strong>
            <Lightbulb size={16} aria-hidden />
            {'换个例子补讲'}
          </strong>
          <p>
            <MathText text={check.reteach} />
          </p>
        </aside>
      )}
      {needsInput && (
        <form
          className={s.form}
          onSubmit={e => {
            e.preventDefault()
            void send('submit')
          }}
        >
          <strong>
            <MathText text={check.prompt} />
          </strong>
          <div className={s.fields}>
            {check.work_label && (
              <label>
                {check.work_label}
                <input
                  autoComplete="off"
                  required
                  maxLength={100}
                  placeholder={labels.field}
                  value={working}
                  disabled={disabled}
                  onChange={e => setWorking(e.target.value)}
                />
              </label>
            )}
            <label>
              {stage === 'repair' ? labels.step : topicOnly ? labels.topic : labels.answer}
              <input
                autoComplete="off"
                required
                maxLength={100}
                value={answer}
                placeholder={field}
                disabled={disabled}
                onChange={e => setAnswer(e.target.value)}
              />
            </label>
            <button
              type="submit"
              className={ui.primary}
              disabled={disabled || !answer.trim() || !!(check.work_label && !working.trim())}
            >
              {stage === 'repair' ? '检查这一步' : '检验新题'}
              <ArrowRight size={15} aria-hidden />
            </button>
          </div>
          <small>
            {stage === 'repair'
              ? '这一步不增加掌握度。'
              : check.work_label
                ? '两处都答对才通过。'
                : '本题独立核对，提交后再看讲解。'}
          </small>
        </form>
      )}
      {stage === 'reteach' && (
        <button
          type="button"
          className={ui.primary}
          disabled={disabled}
          onClick={() => void send('next')}
        >
          {'换一道新题再测'}
          <ArrowRight size={15} aria-hidden />
        </button>
      )}
      {stage === 'passed' && check.change && (
        <p className={s.gain}>
          {check.change.name +
            ' · 换题通过　' +
            (check.change.before === null ? '待测' : check.change.before + '%') +
            ' → ' +
            check.change.after +
            '%'}
        </p>
      )}
      {stage === 'review' && (
        <p>{'本轮没有获得换题通过记录。回知识卡看分步例题，再独立做一次原题。'}</p>
      )}
      {stage === 'passed' && <p>{'最后再把原题完整做一遍，错题本会单独记录原题是否答对。'}</p>}
      {error && (
        <p role="alert" className={s.error}>
          {error}
        </p>
      )}
      {readyForRetry && (
        <div className={s.fields}>
          {onStudy && (
            <button type="button" className={ui.outline} disabled={disabled} onClick={onStudy}>
              <BookOpen size={15} />
              {'回知识卡补学'}
            </button>
          )}
          <button type="button" className={ui.primary} disabled={disabled} onClick={retry}>
            {stage === 'passed' ? '回原题独立订正' : labels.retry}
            <ArrowRight size={15} aria-hidden />
          </button>
        </div>
      )}
      {check.history.length > 0 && (
        <details className={s.history}>
          <summary>
            <CircleHelp size={14} aria-hidden />
            {'本轮核对记录 · 最近 ' + check.history.length + ' 步'}
          </summary>
          {check.history.map((entry, index) => (
            <div key={index}>
              <p>
                <MathText text={entry.prompt} />
              </p>
              <p>
                {entry.working &&
                  entry.work_label + '　' + entry.working + (entry.method_ok ? ' ✓' : ' ×') + '　'}
                {'作答　' + entry.answer + (entry.answer_ok ? ' ✓' : ' ×')}
              </p>
            </div>
          ))}
        </details>
      )}
    </section>
  )
}
