'use client'

import { useId, useState } from 'react'
import { ArrowRight, ChevronDown, Search } from 'lucide-react'
import { VerificationSummary } from './CorrectionPanel'
import type { Mistake } from './course'
import s from './Tutor.module.css'
import m from './Mistakes.module.css'

const labels = {
  title: '错题回顾',
  filter: '订正状态',
  search: '搜索错题',
  placeholder: '搜索题名或知识点',
}
const batch = 5
const normalize = (value: string) => value.normalize('NFKC').toLowerCase()

function Feedback({ feedback, title }: { feedback: string; title: string }) {
  const [expanded, setExpanded] = useState(false)
  const id = useId()
  const text = feedback.trim()
  if (!text) return null
  const characters = Array.from(text)
  const long = characters.length > 60 || text.split('\n').length > 2
  const preview = characters.slice(0, 60).join('').split('\n').slice(0, 2).join(' ')
  return (
    <div className={m.feedback}>
      <p id={id}>
        <span>{'上次失分时的反馈 · '}</span>
        {long && !expanded ? preview + '…' : text}
      </p>
      {long && (
        <button
          type="button"
          aria-expanded={expanded}
          aria-controls={id}
          aria-label={(expanded ? '收起反馈' : '展开反馈') + ' · ' + title}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? '收起反馈' : '展开反馈'}
          <ChevronDown size={14} aria-hidden />
        </button>
      )}
    </div>
  )
}

export function Mistakes({
  items,
  onPractice,
}: {
  items: Mistake[]
  onPractice: (topic: string, id: number) => void
}) {
  const [corrected, setCorrected] = useState(false)
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(batch)
  const heading = useId()
  const words = normalize(query).trim().split(/\s+/).filter(Boolean)
  const matches = items.filter(item => {
    const text = normalize(item.topic + ' ' + item.title + ' ' + (item.verification?.method ?? ''))
    return words.every(word => text.includes(word))
  })
  const rows = matches.filter(item => item.corrected === corrected)
  return (
    <article className={s.sheet} aria-labelledby={heading}>
      <div className={s.row}>
        <h3 id={heading} className={s.sectionTitle}>
          {labels.title}
        </h3>
        {!items.length ? (
          <span className={s.fine}>{'暂无错题'}</span>
        ) : (
          <div className={s.filters} role="group" aria-label={labels.filter}>
            {[false, true].map(done => (
              <button
                type="button"
                key={String(done)}
                aria-pressed={corrected === done}
                onClick={() => {
                  setCorrected(done)
                  setLimit(batch)
                }}
              >
                {(done ? '已订正 ' : '待订正 ') +
                  matches.filter(item => item.corrected === done).length}
              </button>
            ))}
          </div>
        )}
      </div>
      {items.length > 0 && (
        <div className={m.body}>
          <label className={s.search}>
            <Search size={15} aria-hidden />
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
          {rows.length === 0 ? (
            <p className={s.empty} role="status">
              {words.length
                ? '当前列表没有匹配的错题。'
                : corrected
                  ? '暂无已订正的题目。'
                  : '所有错题都已订正。'}
            </p>
          ) : (
            <ul className={m.list}>
              {rows.slice(0, limit).map(item => {
                const title = item.title || item.topic
                const action = corrected
                  ? '再练一次'
                  : item.verification &&
                      ['repair', 'transfer', 'reteach'].includes(item.verification.stage)
                    ? '继续验证'
                    : '去订正'
                return (
                  <li key={item.id}>
                    <div className={m.top}>
                      <div>
                        <div className={m.meta}>
                          <span>{item.topic}</span>
                          <span data-repeated={item.misses > 1}>{'错 ' + item.misses + ' 次'}</span>
                        </div>
                        <strong>{title}</strong>
                      </div>
                      <button
                        type="button"
                        className={s.textButton}
                        aria-label={action + ' · ' + title}
                        onClick={() => onPractice(item.topic, item.id)}
                      >
                        {action}
                        <ArrowRight size={15} aria-hidden />
                      </button>
                    </div>
                    {item.verification && <VerificationSummary check={item.verification} />}
                    <Feedback feedback={item.feedback} title={title} />
                  </li>
                )
              })}
            </ul>
          )}
          {rows.length > limit && (
            <button type="button" className={m.more} onClick={() => setLimit(limit + batch)}>
              {'查看更多 · 还剩 ' + (rows.length - limit) + ' 题'}
              <ChevronDown size={14} aria-hidden />
            </button>
          )}
        </div>
      )}
    </article>
  )
}
