'use client'

import { useState } from 'react'
import {
  ArrowRight,
  BookOpen,
  ChevronDown,
  CircleCheck,
  CircleDot,
  CornerDownRight,
  ExternalLink,
  Lightbulb,
  MessagesSquare,
  NotebookPen,
  PenLine,
  Search,
  TriangleAlert,
} from 'lucide-react'
import type { Course, Topic, View } from './course'
import { VerificationSummary } from './CorrectionPanel'
import { WorkedMethods } from './WorkedMethods'
import { methodKey, percent } from './course'
import type { Recommendation } from './types'
import { TopicLab } from './TopicLab'
import { Mistakes } from './Mistakes'
import { textbookUrl } from './requests'
import s from './Tutor.module.css'

const labels = {
  map: '学习地图',
  coverage: '已测知识点',
  search: '查找知识点',
  placeholder: '搜知识点、章节或解法',
  written: '有笔记',
}

type OpenQuestion = (topic: string, id?: number) => void

export function TopicRail({
  state,
  onPick,
  busy,
}: {
  state: Course
  onPick: (name: string, query?: string) => void
  busy: boolean
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('全部')
  const [open, setOpen] = useState<Record<string, boolean>>({})
  const done = state.topics.filter(t => t.mastery !== null).length
  const needle = methodKey(query)
  const groups = new Map<string, Topic[]>()
  for (const topic of state.topics) {
    if (filter === '薄弱' && (topic.mastery === null || topic.mastery >= 65)) continue
    if (filter === '有笔记' && !topic.has_note) continue
    if (
      ![topic.book + topic.chapter + topic.name, ...(topic.methods ?? [])].some(item =>
        methodKey(item).includes(needle)
      )
    )
      continue
    groups.set(topic.chapter, [...(groups.get(topic.chapter) ?? []), topic])
  }
  const allChapters = Array.from(new Set(state.topics.map(t => t.chapter)))
  return (
    <nav className={s.rail} aria-label={labels.map}>
      <div className={s.railTop}>
        <div className={s.row}>
          <h2>{'学习地图'}</h2>
          <span className={s.fine}>{'已测 ' + done + ' / ' + state.topics.length}</span>
        </div>
        <progress max={state.topics.length} value={done} aria-label={labels.coverage} />
        <label className={s.search}>
          <Search aria-hidden size={15} />
          <input
            type="search"
            aria-label={labels.search}
            placeholder={labels.placeholder}
            value={query}
            onChange={event => {
              setQuery(event.currentTarget.value)
              setOpen({})
            }}
          />
        </label>
        <div className={s.filters}>
          {['全部', '薄弱', '有笔记'].map(name => (
            <button
              type="button"
              key={name}
              aria-pressed={filter === name}
              onClick={() => {
                setFilter(name)
                setOpen({})
              }}
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      <div className={s.tree}>
        {Array.from(groups).map(([chapter, topics]) => {
          const selected = state.current.chapter === chapter
          const expanded = open[chapter] ?? (Boolean(needle || filter !== '全部') || selected)
          const number = allChapters.indexOf(chapter) + 1
          return (
            <section key={chapter}>
              <button
                type="button"
                aria-expanded={expanded}
                className={s.chapter}
                onClick={() => setOpen({ ...open, [chapter]: !expanded })}
              >
                <small>{String(number).padStart(2, '0')}</small>
                <strong>{chapter}</strong>
                <ChevronDown size={14} aria-hidden />
              </button>
              {expanded &&
                topics.map(t => (
                  <button
                    type="button"
                    key={t.name}
                    disabled={busy}
                    className={s.node}
                    aria-current={t.name === state.current.name ? 'page' : undefined}
                    onClick={() => onPick(t.name, needle)}
                  >
                    {t.mastery !== null && t.mastery >= 65 ? (
                      <CircleCheck size={13} aria-hidden />
                    ) : (
                      <CircleDot
                        size={13}
                        className={t.mastery === null ? s.muted : s.bronze}
                        aria-hidden
                      />
                    )}
                    <span>{t.name}</span>
                    {t.has_note && <NotebookPen size={12} aria-label={labels.written} />}
                    <small>{percent(t.mastery)}</small>
                  </button>
                ))}
            </section>
          )
        })}
        {!groups.size && (
          <p className={s.empty}>
            {needle
              ? '没有匹配的知识点'
              : filter === '薄弱'
                ? '暂无低于 65% 的已测知识点。'
                : '和家教聊聊你的发现，笔记会出现在这里。'}
          </p>
        )}
      </div>
    </nav>
  )
}

export function Lesson({
  state,
  methodQuery = '',
  onView,
  onFollow,
}: {
  state: Course
  methodQuery?: string
  onView: (view: View) => void
  onFollow: (item: Recommendation) => void
}) {
  const {
    current: { name, lesson, page, note, count },
    recommendation,
  } = state
  return (
    <div className={s.stack}>
      <article className={s.sheet}>
        <div className={s.row}>
          <h2 className={s.sectionTitle}>
            <BookOpen size={17} />
            {'知识卡'}
          </h2>
          {lesson.guides?.length ? (
            <button
              className={s.textButton}
              type="button"
              onClick={() => {
                const target = document.getElementById('tutor-methods')
                target?.focus({ preventScroll: true })
                target?.scrollIntoView({ block: 'start' })
              }}
            >
              {'看分步例题 · ' + lesson.guides.length + ' 种方法'}
              <ArrowRight size={14} />
            </button>
          ) : null}
          {page && (
            <a
              className={s.textButton}
              href={textbookUrl(name, page)}
              target="_blank"
              rel="noreferrer"
            >
              {'教材原页 · PDF ' + page}
              <ExternalLink size={13} />
            </a>
          )}
        </div>
        <p className={s.summary}>{lesson.summary}</p>
        {state.current.book === '拓展与旧教材' && (
          <p className={s.fine}>{'选读内容，供拓展或衔接旧教材使用。请按本校教学进度安排。'}</p>
        )}
        {lesson.formula && <p className={s.formula}>{lesson.formula}</p>}
        {lesson.lab && (
          <div className={s.lab}>
            <TopicLab lab={lesson.lab} topic={name} language="zh" />
          </div>
        )}
        <div className={s.tips}>
          <div>
            <strong>
              <Lightbulb size={15} />
              {'例子'}
            </strong>
            <p>{lesson.example}</p>
          </div>
          <div>
            <strong>
              <TriangleAlert size={15} />
              {'易错点'}
            </strong>
            <p>{lesson.pitfall}</p>
          </div>
        </div>
        <div className={s.buttonRow}>
          <button type="button" className={s.primary} onClick={() => onView('practice')}>
            <PenLine size={15} />
            {count ? '练一练 · ' + count + ' 题' : '添加练习题'}
            <ArrowRight size={16} />
          </button>
          <button type="button" className={s.secondary} onClick={() => onView('chat')}>
            <MessagesSquare size={16} />
            {'和家教聊聊'}
          </button>
        </div>
      </article>
      {lesson.guides?.length ? (
        <WorkedMethods
          key={name + '|' + methodQuery}
          guides={lesson.guides}
          query={methodQuery}
          topic={name}
          practice={id => onFollow({ topic: name, id, title: name, reason: '方法训练' })}
        />
      ) : null}
      {recommendation && <NextStep item={recommendation} onFollow={onFollow} />}
      {note && (
        <article className={s.sheet}>
          <div className={s.row}>
            <h3 className={s.sectionTitle}>
              <NotebookPen size={16} />
              {'我的补充'}
            </h3>
            <button className={s.textButton} onClick={() => onView('chat')}>
              {'整理笔记'}
              <ArrowRight size={14} />
            </button>
          </div>
          <p className={s.paragraph}>{note}</p>
        </article>
      )}
    </div>
  )
}

function NextStep({
  item,
  onFollow,
}: {
  item: Recommendation
  onFollow: (item: Recommendation) => void
}) {
  return (
    <button type="button" className={s.next} onClick={() => onFollow(item)}>
      <span>
        <strong>
          <CornerDownRight size={15} />
          {'下一题 · ' + item.topic}
        </strong>
        <span>{item.reason}</span>
      </span>
      <ArrowRight size={19} />
    </button>
  )
}

const verdict = { correct: '正确', incorrect: '有错误', partial: '部分正确', ungraded: '待批改' }

export function Review({
  state,
  onTry,
  onFollow,
}: {
  state: Course
  onTry: OpenQuestion
  onFollow: (item: Recommendation) => void
}) {
  const [scope, setScope] = useState<'current' | 'all'>('current')
  const measured = state.topics.filter(t => t.mastery !== null)
  const weak = measured
    .filter(t => t.mastery !== null && t.mastery < 65)
    .sort((a, b) => (a.mastery ?? 0) - (b.mastery ?? 0))
  const list = scope === 'current' ? state.attempts : state.recent
  return (
    <div className={s.stack}>
      <article className={s.sheet}>
        <h2 className={s.sectionTitle}>{'我的进度'}</h2>
        <div className={s.metrics}>
          <span>
            <strong>{measured.length + ' / ' + state.topics.length}</strong>
            {'本年级已测'}
          </span>
          <span>
            <strong>{weak.length}</strong>
            {'薄弱知识点'}
          </span>
          <span>
            <strong>{state.topics.filter(t => t.has_note).length}</strong>
            {'已写笔记'}
          </span>
        </div>
        <p className={s.fine}>
          {
            '掌握度是练习估计值。首次答对约为 67%，答错约为 33%。只更新有作答依据的知识点，低于 65% 会优先推荐。'
          }
        </p>
        {weak.length > 0 && (
          <div className={s.buttonRow}>
            {weak.map(t => (
              <button type="button" key={t.name} className={s.pill} onClick={() => onTry(t.name)}>
                {t.name + ' · ' + percent(t.mastery)}
                <ArrowRight size={13} />
              </button>
            ))}
          </div>
        )}
      </article>
      {state.recommendation && <NextStep item={state.recommendation} onFollow={onFollow} />}
      <Mistakes items={state.mistakes} onPractice={onTry} />
      <article className={s.sheet}>
        <div className={s.row}>
          <h3 className={s.sectionTitle}>{'作答记录'}</h3>
          <div className={s.filters}>
            <button onClick={() => setScope('current')} aria-pressed={scope === 'current'}>
              {'当前知识点'}
            </button>
            <button onClick={() => setScope('all')} aria-pressed={scope === 'all'}>
              {'全课最近 5 次'}
            </button>
          </div>
        </div>
        {list.length === 0 && (
          <p className={s.empty}>{'这里还没有作答。先练一道题，看看思路和掌握度如何变化。'}</p>
        )}
        {list.map(({ topic, title, created, solution, has_image, review }, i) => (
          <details key={created + i} className={s.entry}>
            <summary>
              <small data-good={review.verdict === 'correct'}>{verdict[review.verdict]}</small>
              <span>
                <strong>{title}</strong>
                <small>{topic + ' · ' + new Date(created).toLocaleString('zh-CN')}</small>
              </span>
              <ChevronDown size={15} />
            </summary>
            <p className={s.quote}>
              {solution}
              {has_image && <span>{'（已提交图片，未保存原图）'}</span>}
            </p>
            <p>{review.feedback}</p>
            {review.correction && <VerificationSummary check={review.correction} />}
            {review.steps.map((text, i) => (
              <p key={i}>{i + 1 + '. ' + text}</p>
            ))}
            {review.correction?.change && (
              <p className={s.delta}>
                {'独立换题 · ' +
                  review.correction.change.name +
                  ' · ' +
                  percent(review.correction.change.before) +
                  ' → ' +
                  percent(review.correction.change.after)}
              </p>
            )}
            {review.changes.map(change => (
              <p key={change.name} className={s.delta}>
                {change.name + ' · ' + percent(change.before) + ' → ' + percent(change.after)}
              </p>
            ))}
            <button
              type="button"
              className={s.textButton}
              onClick={() => {
                const goal = state.topics.some(t => t.name === topic)
                  ? topic
                  : review.changes.find(change => state.topics.some(t => t.name === change.name))
                      ?.name
                if (goal) onTry(goal, review.question_id)
              }}
            >
              {'重做这道题'}
              <ArrowRight size={15} />
            </button>
          </details>
        ))}
      </article>
    </div>
  )
}
