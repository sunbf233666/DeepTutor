'use client'

import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { FileUp, Loader2, X } from 'lucide-react'
import {
  getMathPapers,
  getMathQuestions,
  mathImageUrl,
  previewMathPaper,
  saveMathPaper,
  type MathPaper,
  type PreviewQuestion,
  type SavedQuestion,
} from '@/lib/practice-api'

const field = 'min-w-0 rounded-lg border border-border bg-background px-3 py-2 text-sm'
const action =
  'inline-flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50'

type Draft = {
  file: File
  year: string
  name: string
  questions: PreviewQuestion[]
  keys: Record<number, string>
}
const hints: Record<string, string> = {
  单选题: '如 B',
  多选题: '如 ACD',
  填空题: '单个数字或分数，如 2/3',
}

const archiveLabels = { all: '全部', gaokao: '高考原卷', mine: '个人上传' } as const
type Archive = keyof typeof archiveLabels
function fromArchive(papers: MathPaper[], source: Archive) {
  if (source === 'all') return papers
  return papers.filter(p => Boolean(p.gaokao) === (source === 'gaokao'))
}

export function MathPapers({
  onSaved,
  onPractice,
}: {
  onSaved?: () => void
  onPractice?: (tags: string[], questionId: number) => void
} = {}) {
  const { t } = useTranslation(undefined, { lng: onPractice ? 'zh' : undefined })
  const [papers, setPapers] = useState<MathPaper[]>([])
  const [topics, setTopics] = useState<string[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [source, setSource] = useState<Archive>('all')
  const [saved, setSaved] = useState<SavedQuestion[]>([])
  const [draft, setDraft] = useState<Draft | null>(null)
  const [filter, setFilter] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const picker = useRef<HTMLInputElement>(null)

  async function load(id?: number) {
    const catalog = await getMathPapers()
    setPapers(catalog.papers)
    setSource('all')
    setTopics(catalog.topics)
    setSelected(id ?? catalog.papers[0]?.id ?? null)
  }

  useEffect(() => {
    void load()
      .catch(reason => setError(String(reason)))
      .finally(() => setBusy(false))
  }, [])

  useEffect(() => {
    if (selected === null) return
    let active = true
    getMathQuestions(selected)
      .then(items => {
        if (active) setSaved(items)
      })
      .catch(reason => {
        if (active) setError(String(reason))
      })
    return () => {
      active = false
    }
  }, [selected])

  async function preview(file?: File) {
    if (!file || busy) return
    setError('')
    setNotice('')
    setBusy(true)
    setFilter('')
    try {
      const result = await previewMathPaper(file)
      if (result.existing !== null) {
        if (selected !== result.existing) setSaved([])
        await load(result.existing)
        setNotice(t('This paper is already in the bank.'))
        return
      }
      const stem = file.name.replace(/\.pdf$/i, '')
      const year = stem.match(/(?:19|20)\d{2}/)?.[0] ?? ''
      const name = stem.match(/[（(]([^()（）]+)[)）]$/)?.[1] ?? stem
      setDraft({ file, year, name, questions: result.questions, keys: {} })
    } catch (reason) {
      setError(String(reason))
    } finally {
      setBusy(false)
    }
  }

  function updateTags(number: number, tags: string[]) {
    if (!draft) return
    const questions = draft.questions.map(q => (q.number === number ? { ...q, tags } : q))
    setDraft({ ...draft, questions })
  }

  async function commit() {
    if (!draft || busy) return
    setBusy(true)
    setError('')
    try {
      const answers = draft.questions.map(q => draft.keys[q.number]?.trim() || '')
      const result = await saveMathPaper(
        draft.file,
        Number(draft.year),
        draft.name.trim(),
        draft.questions.map(q => q.tags),
        ...(answers.some(Boolean) ? [answers] : [])
      )
      setDraft(null)
      setNotice(
        result.created
          ? t('Added {{total}} questions.', { total: result.created })
          : t('This paper is already in the bank.')
      )
      if (selected !== result.id) setSaved([])
      await load(result.id)
      onSaved?.()
    } catch (reason) {
      setError(String(reason))
    } finally {
      setBusy(false)
    }
  }

  const missing = draft?.questions.filter(q => !q.tags.length).length ?? 0
  const questions = draft?.questions ?? saved.filter(q => !filter || q.tags.includes(filter))
  const available = new Set(saved.flatMap(q => q.tags))
  const visiblePapers = fromArchive(papers, source)
  const hasOriginals = onPractice && papers.some(p => p.gaokao)
  function choosePaper(id: number) {
    if (id !== selected) setSaved([])
    setSelected(id)
    setFilter('')
    setNotice('')
    setError('')
  }
  return (
    <section aria-label={t('Math papers')} className="space-y-4">
      {draft ? (
        <div className="rounded-xl border border-border bg-card p-4">
          <div className="flex flex-wrap items-end gap-3">
            <label className="grid w-28 gap-1 text-sm">
              {t('Exam year')}
              <input
                type="number"
                min={1900}
                max={2100}
                value={draft.year}
                className={field}
                disabled={busy}
                onChange={event => setDraft({ ...draft, year: event.target.value })}
              />
            </label>
            <label className="grid min-w-40 flex-1 gap-1 text-sm">
              {t('Paper name')}
              <input
                maxLength={100}
                value={draft.name}
                className={field}
                disabled={busy}
                onChange={event => setDraft({ ...draft, name: event.target.value })}
              />
            </label>
            <button
              type="button"
              className={field}
              disabled={busy}
              onClick={() => {
                setDraft(null)
                setError('')
              }}
            >
              {t('Cancel')}
            </button>
            <button
              type="button"
              className={action}
              onClick={() => void commit()}
              disabled={
                busy ||
                !!missing ||
                !draft.name.trim() ||
                !/^(19\d\d|20\d\d|2100)$/.test(draft.year)
              }
            >
              {t('Import {{total}} questions', { total: draft.questions.length })}
            </button>
          </div>
          <p className="mt-3 text-sm text-muted-foreground">
            {t('Review the split and tags. Click a tag to make it primary.')}
          </p>
          {missing > 0 && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              {t('Choose a topic for {{total}} unclassified questions.', { total: missing })}
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold">
                {t('{{papers}} papers · {{total}} questions', {
                  papers: papers.length,
                  total: papers.reduce((n, p) => n + p.total, 0),
                })}
              </h2>
              <p className="mt-1 text-xs text-muted-foreground">
                {t('Numbered Chinese math PDFs with selectable text, up to 20 MB and 30 pages.')}
              </p>
            </div>
            <input
              type="file"
              className="hidden"
              ref={picker}
              accept=".pdf,application/pdf"
              aria-label={t('Choose a math PDF')}
              onChange={event => {
                void preview(event.target.files?.[0])
                event.target.value = ''
              }}
            />
            <button
              type="button"
              className={action}
              disabled={busy}
              onClick={() => picker.current?.click()}
            >
              <FileUp size={16} />
              {t('Add paper')}
            </button>
          </div>
          {hasOriginals && (
            <div className="flex flex-wrap gap-2">
              {(Object.keys(archiveLabels) as Archive[]).map(value => {
                const matches = fromArchive(papers, value)
                const count = matches.length
                const label = archiveLabels[value]
                return (
                  <button
                    type="button"
                    key={value}
                    disabled={busy || !count}
                    aria-pressed={source === value}
                    className="rounded-lg border border-border px-3 py-1.5 text-sm aria-pressed:border-teal-700 aria-pressed:bg-teal-700 aria-pressed:text-white disabled:opacity-60"
                    onClick={() => {
                      setSource(value)
                      if (matches.length)
                        choosePaper(matches.find(p => p.id === selected)?.id ?? matches[0].id)
                    }}
                  >
                    {label + ' · ' + count + ' 套'}
                  </button>
                )
              })}
            </div>
          )}
          {papers.length > 0 && (
            <div className="flex flex-wrap gap-3">
              <select
                className={field + ' flex-1'}
                aria-label={t('Paper name')}
                value={selected ?? ''}
                disabled={busy}
                onChange={event => choosePaper(Number(event.target.value))}
              >
                {visiblePapers.map(p => (
                  <option key={p.id} value={p.id}>
                    {hasOriginals ? (p.gaokao ? '高考 · ' : '个人 · ') : ''}
                    {p.year} · {p.name} ({p.total})
                  </option>
                ))}
              </select>
              <select
                className={field}
                aria-label={t('All topics')}
                value={filter}
                onChange={event => setFilter(event.target.value)}
              >
                <option value="">{t('All topics')}</option>
                {topics
                  .filter(topic => available.has(topic))
                  .map(topic => (
                    <option key={topic}>{topic}</option>
                  ))}
              </select>
            </div>
          )}
        </>
      )}
      {busy && (
        <p role="status" className="flex items-center gap-2 text-sm">
          <Loader2 size={16} className="animate-spin" />
          {t('Processing…')}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="text-sm text-emerald-600">
          {notice}
        </p>
      )}
      {questions.map(q => (
        <article key={q.number} className="rounded-xl border border-border bg-card p-4">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-medium">
              {t('Question {{number}}', { number: q.number })} · {q.kind}
            </h3>
            {onPractice && 'id' in q && (
              <button
                type="button"
                className="rounded-lg bg-teal-800 px-3 py-1.5 text-xs text-white"
                onClick={() => onPractice(q.tags, q.id)}
                disabled={busy}
              >
                {'练这道题'}
              </button>
            )}
          </div>
          {/* These are authenticated local PNGs or unsaved preview bytes. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            loading="lazy"
            className="w-full max-w-3xl rounded-md bg-white"
            alt={q.title}
            src={'image' in q ? 'data:image/png;base64,' + q.image : mathImageUrl(q.id)}
          />
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {q.tags.map((tag, i) => (
              <span
                key={tag}
                className={
                  'inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs ' +
                  (i ? 'bg-muted' : 'bg-primary/10 text-primary')
                }
              >
                {draft ? (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        updateTags(q.number, [tag, ...q.tags.filter(value => value !== tag)])
                      }
                    >
                      {i === 0 && t('Primary') + ' · '}
                      {tag}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={t('Remove {{topic}}', { topic: tag })}
                      onClick={() =>
                        updateTags(
                          q.number,
                          q.tags.filter(value => value !== tag)
                        )
                      }
                    >
                      <X size={14} />
                    </button>
                  </>
                ) : (
                  <>
                    {i === 0 && t('Primary') + ' · '}
                    {tag}
                  </>
                )}
              </span>
            ))}
            {draft && (
              <select
                className={field + ' max-w-full text-xs'}
                value=""
                disabled={busy}
                aria-label={t('Add topic to question {{number}}', { number: q.number })}
                onChange={event => updateTags(q.number, [...q.tags, event.target.value])}
              >
                <option value="" disabled>
                  {q.tags.length ? t('Add topic') : t('Select primary topic')}
                </option>
                {topics
                  .filter(topic => !q.tags.includes(topic))
                  .map(topic => (
                    <option key={topic}>{topic}</option>
                  ))}
              </select>
            )}
          </div>
          {draft && hints[q.kind] && (
            <label className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              {'个人参考答案（选填）'}
              <input
                aria-label={'第 ' + q.number + ' 题个人参考答案'}
                className={field + ' max-w-full'}
                placeholder={hints[q.kind]}
                maxLength={100}
                disabled={busy}
                value={draft.keys[q.number] ?? ''}
                onChange={event =>
                  setDraft({ ...draft, keys: { ...draft.keys, [q.number]: event.target.value } })
                }
              />
              {'将用于本地核对和掌握度评估'}
            </label>
          )}
        </article>
      ))}
    </section>
  )
}
