'use client'

import { useState } from 'react'
import { ArrowRight, Check, ChevronDown, Search } from 'lucide-react'
import { isChallenge, type Topic } from './course'
import type { TutorQuestion } from './types'
import s from './Collection.module.css'

const sources = {
  all: '全部',
  drill: '原创训练',
  challenge: '进阶训练',
  curated: '精选真题',
} as const
const labels = {
  collection: '按知识点选题',
  source: '题目来源',
  search: '搜索精选题库',
  placeholder: '搜索知识点、题名或试卷',
  chapter: '按教材章节筛选',
}
const batch = 10
const chapterOf = (topic: Topic) => topic.book + ' · ' + topic.chapter
const weak = (topic: Topic) => topic.mastery !== null && topic.mastery < 65
const normalize = (text: string) => text.normalize('NFKC').toLowerCase().replace(/\s+/g, '')

function origin(q: TutorQuestion) {
  if (q.source === 'drill') return sources.drill
  return [q.year, q.paper, '第 ' + q.number + ' 题'].filter(Boolean).join(' · ')
}

export function Collection({
  items,
  topics,
  onPractice,
  busy,
}: {
  items: TutorQuestion[]
  topics: Topic[]
  onPractice: (name: string, id: number) => void
  busy: boolean
}) {
  const [source, setSource] = useState<keyof typeof sources>('all')
  const [chapter, setChapter] = useState('')
  const [query, setQuery] = useState('')
  const [fresh, setFresh] = useState(false)
  const [missing, setMissing] = useState(false)
  const [limit, setLimit] = useState(batch)
  const lookup = new Map(topics.map(t => [t.name, t]))
  const questions = items.flatMap(q => {
    if (q.source === 'paper') return []
    const tags = q.tags.map(tag => lookup.get(tag)).filter((t): t is Topic => !!t)
    const group = isChallenge(q) ? ('challenge' as const) : q.source
    return tags.length ? [{ q, tags, group }] : []
  })
  const available = new Set(questions.flatMap(({ tags }) => tags.map(t => t.name)))
  const chapters = new Set(topics.filter(t => available.has(t.name)).map(chapterOf))
  const words = query.trim().split(/\s+/).map(normalize).filter(Boolean)
  const matches = questions.flatMap(({ q, tags, group }) => {
    if (source !== 'all' && source !== group) return []
    const inChapter = tags.filter(t => !chapter || chapterOf(t) === chapter)
    if (!inChapter.length) return []
    const text = normalize(
      [
        origin(q),
        sources[group],
        q.kind,
        q.title,
        q.text,
        ...tags.flatMap(t => [t.name, chapterOf(t)]),
      ].join(' ')
    )
    if (!words.every(word => text.includes(word))) return []
    const weakest = inChapter.filter(weak).sort((a, b) => (a.mastery ?? 0) - (b.mastery ?? 0))[0]
    const searched = inChapter.find(t => words.some(word => normalize(t.name).includes(word)))
    const target = missing && weakest ? weakest : (searched ?? inChapter[0])
    return [{ q, tags, target, weakest, group }]
  })
  const visible = matches
    .filter(({ q, weakest }) => (!fresh || !q.tried) && (!missing || weakest))
    .sort(
      (a, b) =>
        Number(a.q.tried) - Number(b.q.tried) ||
        (a.weakest?.mastery ?? 100) - (b.weakest?.mastery ?? 100)
    )

  function reset() {
    setQuery('')
    setSource('all')
    setChapter('')
    setFresh(false)
    setMissing(false)
    setLimit(batch)
  }

  return (
    <section className={s.collection} aria-label={labels.collection} aria-busy={busy}>
      <div className={s.tabs} role="group" aria-label={labels.source}>
        {(Object.keys(sources) as (keyof typeof sources)[]).map(key => {
          const count = questions.filter(({ group }) => key === 'all' || group === key).length
          if (key === 'challenge' && !count && source !== key) return null
          return (
            <button
              key={key}
              type="button"
              aria-pressed={source === key}
              onClick={() => {
                setSource(key)
                setLimit(batch)
              }}
            >
              {sources[key]}
              <span>{count}</span>
            </button>
          )
        })}
      </div>
      <div className={s.fields}>
        <label className={s.search}>
          <Search size={16} aria-hidden />
          <input
            type="search"
            aria-label={labels.search}
            placeholder={labels.placeholder}
            value={query}
            onChange={event => {
              setQuery(event.currentTarget.value)
              setLimit(batch)
            }}
          />
        </label>
        <select
          aria-label={labels.chapter}
          value={chapter}
          onChange={event => {
            setChapter(event.currentTarget.value)
            setLimit(batch)
          }}
        >
          <option value="">{'全部教材章节'}</option>
          {Array.from(chapters, name => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div className={s.filters}>
        <button
          type="button"
          aria-pressed={fresh}
          onClick={() => {
            setFresh(!fresh)
            setLimit(batch)
          }}
        >
          {fresh && <Check size={13} aria-hidden />}
          {'未练 ' + matches.filter(({ q }) => !q.tried).length}
        </button>
        <button
          type="button"
          aria-pressed={missing}
          onClick={() => {
            setMissing(!missing)
            setLimit(batch)
          }}
        >
          {missing && <Check size={13} aria-hidden />}
          {'薄弱 ' + matches.filter(({ weakest }) => weakest).length}
        </button>
        <span role="status">{'共 ' + visible.length + ' 题'}</span>
        {(source !== 'all' || chapter || query || missing || fresh) && (
          <button type="button" onClick={reset}>
            {'清除筛选'}
          </button>
        )}
      </div>
      {visible.length > 0 && (
        <p className={s.hint}>
          {missing
            ? '只看掌握度低于 65% 的考点。点击题名，先练这道题里最薄弱的考点。'
            : '点击题名开始练习，或点下方的知识点，指定要练的考点。'}
        </p>
      )}
      <ol className={s.list}>
        {visible.slice(0, limit).map(({ q, tags, target, group }) => {
          // Extracted paper text can lose superscripts and fraction bars.
          // Show a short topic heading for long OCR stems. The exercise opens the original crop.
          const title =
            !q.title || (q.source === 'curated' && q.title.length > 30)
              ? tags
                  .slice(0, 2)
                  .map(t => t.name)
                  .join('与')
              : q.title
          return (
            <li key={q.id}>
              <button
                type="button"
                className={s.open}
                disabled={busy}
                onClick={() => onPractice(target.name, q.id)}
                aria-label={
                  title +
                  ' · ' +
                  (group === 'challenge' ? sources.challenge : origin(q)) +
                  ' · 练习' +
                  target.name
                }
              >
                <span>
                  <span className={s.meta}>
                    <span>{origin(q)}</span>
                    {group === 'challenge' && <span className={s.challenge}>{'进阶'}</span>}
                    <span>{q.kind}</span>
                    <span>{q.tried ? '已练' : '未练'}</span>
                  </span>
                  <strong>{title}</strong>
                </span>
                <span className={s.go}>
                  {q.tried ? '再练' : '练一练'}
                  <ArrowRight size={16} aria-hidden />
                </span>
              </button>
              <div className={s.tags}>
                {tags.map(t => (
                  <button
                    type="button"
                    key={t.name}
                    data-weak={weak(t)}
                    disabled={busy}
                    onClick={() => onPractice(t.name, q.id)}
                    aria-label={'按' + t.name + '练习' + title}
                  >
                    {t.name}
                    {t.mastery !== null && <span>{t.mastery + '%'}</span>}
                  </button>
                ))}
              </div>
            </li>
          )
        })}
      </ol>
      {!visible.length && (
        <p className={s.empty}>
          {!questions.length
            ? '本年级暂无精选题目，可以到「我的试卷」添加练习。'
            : missing && !matches.some(row => row.weakest)
              ? '当前没有掌握度低于 65% 的已测考点。'
              : '没有符合条件的题目，试试其他关键词或章节。'}
        </p>
      )}
      {visible.length > limit && (
        <button type="button" className={s.more} onClick={() => setLimit(limit + batch)}>
          {'再看 ' + Math.min(batch, visible.length - limit) + ' 题'}
          <ChevronDown size={15} aria-hidden />
        </button>
      )}
    </section>
  )
}
