'use client'

import { useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowRight, BookOpenCheck, Check, Lightbulb, RotateCcw } from 'lucide-react'

import { type MethodGuide, findGuide } from './course'
import { checkMethod } from './requests'
import { MathText } from './MathText'
import ui from './Tutor.module.css'
import s from './WorkedMethods.module.css'

const labels = {
  align: '错位相减演示',
  power: '相同幂的系数',
  answer: '自测答案',
  placeholder: '整数、小数或分数',
  steps: '分步推导',
  examples: '方法与例题',
  choose: '选择解题方法',
}

function AlignPowers() {
  const [n, setN] = useState(4)
  const [q, setQ] = useState(2)
  const [stage, setStage] = useState(0)
  const columns = Array.from({ length: n + 1 }, (_, i) => i + 1)
  const tail = n * q ** (n + 1)
  const smaller = (q * (q ** n - 1)) / (q - 1)
  const label = q + 'S'
  const shift = stage > 0
  return (
    <figure className={s.alignment} aria-label={labels.align}>
      <figcaption>
        <strong>{'动手对齐相同的幂'}</strong>
        <span>{'乘公比后，系数不变，指数加 1'}</span>
      </figcaption>
      <div className={s.sliders}>
        <label>
          {'项数 n = ' + n}
          <input
            type="range"
            min={2}
            max={7}
            value={n}
            onChange={e => setN(Number(e.target.value))}
          />
        </label>
        <label>
          {'公比 q = ' + q}
          <input
            type="range"
            min={2}
            max={4}
            value={q}
            onChange={e => setQ(Number(e.target.value))}
          />
        </label>
      </div>
      <div className={s.tableBox}>
        <table aria-label={labels.power}>
          <thead>
            <tr>
              <th scope="col">{'乘数'}</th>
              {columns.map(i => (
                <th key={i} scope="col">
                  {q}
                  <sup>{i}</sup>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">{'S'}</th>
              {columns.map(i => (
                <td key={i}>{i <= n ? i : '—'}</td>
              ))}
            </tr>
            <tr key={shift ? 'moved' : 'initial'} className={shift ? s.moved : undefined}>
              <th scope="row">{shift ? label : 'S'}</th>
              {columns.map(i => {
                const coefficient = shift ? i - 1 : i
                return <td key={i}>{coefficient > 0 && coefficient <= n ? coefficient : '—'}</td>
              })}
            </tr>
            {stage === 2 && (
              <tr className={s.diff}>
                <th scope="row">{label + ' − S'}</th>
                {columns.map(i => (
                  <td key={i}>{i > n ? '+' + n : '−1'}</td>
                ))}
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div aria-live="polite" className={s.explanation}>
        {stage === 0 ? (
          <p>
            {'每格写的是该列的系数，横线表示没有这一项。第一行的第二格表示 2 × ' +
              q +
              '²。先把和 S 抄一遍。'}
          </p>
        ) : stage === 1 ? (
          <p>
            {'第二行乘 ' +
              q +
              ' 后向右移一格。看第二列，下行的 1 减上行的 2 会得到多少？最后一格上方没有项。'}
          </p>
        ) : (
          <>
            <p>{'下行减上行。前 ' + n + ' 列都剩 −1 倍，末列只剩下行的 ' + n + ' 倍。'}</p>
            <p className={s.mathLine}>
              <MathText
                text={
                  '$(' +
                  q +
                  '-1)S=' +
                  n +
                  '\\cdot' +
                  q +
                  '^{' +
                  (n + 1) +
                  '}-(' +
                  columns
                    .slice(0, n)
                    .map(i => String(q ** i))
                    .join('+') +
                  ')= ' +
                  tail +
                  '-' +
                  smaller +
                  '$'
                }
              />
            </p>
            <p>
              <strong>
                {'S = (' +
                  tail +
                  ' − ' +
                  smaller +
                  ') ÷ ' +
                  (q - 1) +
                  ' = ' +
                  (tail - smaller) / (q - 1)}
              </strong>
            </p>
          </>
        )}
      </div>
      <button type="button" className={ui.secondary} onClick={() => setStage((stage + 1) % 3)}>
        {stage === 2 ? <RotateCcw size={14} /> : <ArrowRight size={14} />}
        {stage === 0 ? '乘 ' + q + '，向右对齐' : stage === 1 ? '逐列相减' : '重新演示'}
      </button>
    </figure>
  )
}

function IndependentCheck({ topic, guide }: { topic: string; guide: MethodGuide }) {
  const [answer, setAnswer] = useState('')
  const [pending, setPending] = useState(false)
  const [result, setResult] = useState<{ correct: boolean; feedback: string } | null>(null)
  return (
    <form
      className={s.check}
      onSubmit={async event => {
        event.preventDefault()
        if (!answer.trim() || pending) return
        setPending(true)
        try {
          setResult(await checkMethod(topic, guide.title, answer.trim()))
        } catch (error) {
          setResult({
            correct: false,
            feedback: error instanceof Error ? error.message : '暂时无法核对，请稍后再试。',
          })
        } finally {
          setPending(false)
        }
      }}
    >
      <div className={s.checkTitle}>
        <strong>{'合上例题，试一题'}</strong>
        <span>{'自测不计入掌握度'}</span>
      </div>
      <p>
        <MathText text={guide.prompt} />
      </p>
      <div className={s.inputRow}>
        <input
          aria-label={labels.answer}
          placeholder={labels.placeholder}
          value={answer}
          maxLength={100}
          autoComplete="off"
          disabled={pending}
          onChange={e => {
            setAnswer(e.target.value)
            setResult(null)
          }}
        />
        <button className={ui.primary} type="submit" disabled={pending || !answer.trim()}>
          {pending ? '核对中…' : '核对答案'}
        </button>
      </div>
      <div role="status" className={result?.correct ? s.pass : s.retry}>
        {result && (
          <>
            {result.correct && (
              <>
                <Check aria-hidden size={16} />
                {'答对了。'}
              </>
            )}
            <MathText text={result.feedback} />
          </>
        )}
      </div>
    </form>
  )
}

function Walkthrough({
  topic,
  guide,
  practice,
}: {
  topic: string
  guide: MethodGuide
  practice?: () => void
}) {
  const [shown, setShown] = useState(1)
  const total = guide.steps.length
  return (
    <div className={s.detail}>
      <h3>{guide.title}</h3>
      <p>
        <MathText text={guide.cue} />
      </p>
      <div className={s.formulas}>
        {guide.formulas.map((formula, i) => (
          <p key={i}>
            <MathText text={formula} />
          </p>
        ))}
      </div>
      {topic === '数列求和' && guide.aliases.includes('错位相减') && <AlignPowers />}
      <h4>{'例题'}</h4>
      <p className={s.problem}>
        <MathText text={guide.problem} />
      </p>
      <ol aria-label={labels.steps} aria-live="polite" className={s.steps}>
        {guide.steps.slice(0, shown).map((step, i) => (
          <li key={i}>
            <span>{i + 1}</span>
            <p>
              <MathText text={step} />
            </p>
          </li>
        ))}
      </ol>
      <div className={ui.buttonRow}>
        {shown < total && (
          <button type="button" className={ui.secondary} onClick={() => setShown(shown + 1)}>
            <ArrowDown size={14} />
            {'下一步 · ' + (shown + 1) + ' / ' + total}
          </button>
        )}
        <button
          type="button"
          className={ui.textButton}
          onClick={() => setShown(shown === total ? 0 : total)}
        >
          {shown === total ? '收起推导，自己重算' : '展开全部步骤'}
        </button>
      </div>
      <p className={s.trap}>
        <Lightbulb size={17} />
        <span>
          <strong>{'易错提醒　'}</strong>
          <MathText text={guide.trap} />
        </span>
      </p>
      <IndependentCheck topic={topic} guide={guide} />
      {practice && (
        <button className={ui.textButton} type="button" onClick={practice}>
          {'去题库练这个方法'}
          <ArrowRight size={14} />
        </button>
      )}
    </div>
  )
}

export function WorkedMethods({
  topic,
  guides,
  query,
  practice,
}: {
  topic: string
  guides: MethodGuide[]
  query: string
  practice: (id: number) => void
}) {
  const section = useRef<HTMLElement>(null)
  const initial = findGuide(guides, query)
  const [selected, setSelected] = useState(() => Math.max(0, initial))
  useEffect(() => {
    if (initial >= 0 && query !== topic) {
      section.current?.scrollIntoView?.({ block: 'start', inline: 'nearest' })
    }
  }, [initial, query, topic])
  const method = guides[selected] ?? guides[0]
  if (!method) return null
  const id = method.question_id
  return (
    <section
      ref={section}
      id="tutor-methods"
      className={ui.sheet}
      aria-label={labels.examples}
      tabIndex={-1}
    >
      <div className={ui.row}>
        <h2 className={ui.sectionTitle}>
          <BookOpenCheck size={17} />
          {'方法与例题'}
        </h2>
        <span className={ui.fine}>{selected + 1 + ' / ' + guides.length}</span>
      </div>
      {guides.length > 1 && (
        <div className={s.choices} role="group" aria-label={labels.choose}>
          {guides.map((guide, i) => (
            <button
              type="button"
              key={guide.title}
              aria-pressed={selected === i}
              onClick={() => setSelected(i)}
            >
              {guide.title.replace(/^(选读|补充方法|拓展训练) · /, '').split(' · ')[0]}
            </button>
          ))}
        </div>
      )}
      <Walkthrough
        key={method.title}
        guide={method}
        topic={topic}
        practice={id !== undefined ? () => practice(id) : undefined}
      />
    </section>
  )
}
