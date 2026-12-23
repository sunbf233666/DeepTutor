'use client'

import { useState, type FormEvent } from 'react'
import { ArrowRight, Check, LoaderCircle, PenLine, Plus, Sparkles } from 'lucide-react'
import type { Snapshot } from './course'
import styles from './Tutor.module.css'

const samples = [
  ['等差数列', '我是高二学生，想学等差数列', '数列'],
  ['椭圆标准方程', '我上高二，想弄懂椭圆标准方程', '圆锥曲线'],
  ['导数与单调性', '高二，想用导数判断函数的单调性', '导数'],
]

function CoverArt() {
  return (
    <svg viewBox="0 0 380 300" className={styles.coverArt} fill="none" aria-hidden>
      <defs>
        <pattern id="tutor-dots" width="14" height="14" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r=".9" fill="currentColor" opacity=".29" />
        </pattern>
      </defs>
      <circle cx="190" cy="150" r="144" fill="url(#tutor-dots)" />
      <g stroke="currentColor">
        <path d="M17 150h346l-6 -4m6 4 -6 4M190 282V18l-4 6m4 -6 4 6" opacity=".55" />
        <g transform="rotate(-28 190 150)">
          <circle cx="190" cy="150" r="110" strokeDasharray="3 5" opacity=".4" />
          <path d="M24 150H356M190 48V252" strokeDasharray="4 4" opacity=".5" />
          <ellipse cx="190" cy="150" rx="150" ry="90" strokeWidth="2.4" />
          <ellipse cx="190" cy="150" rx="126" ry="55" opacity=".42" />
          <path
            d="M70 150 280 78 310 150Z"
            strokeWidth="1.5"
            fill="currentColor"
            fillOpacity=".07"
          />
          <circle cx="70" cy="150" r="5" fill="currentColor" />
          <circle cx="310" cy="150" r="5" fill="currentColor" />
          <circle
            cx="280"
            cy="78"
            r="7"
            fill="var(--citrus)"
            stroke="var(--sheet)"
            strokeWidth="2"
          />
          <circle r="4.5" fill="var(--citrus)" stroke="none" className={styles.tracer} />
        </g>
      </g>
      <g fill="currentColor" fontFamily="Georgia, serif" fontStyle="italic" fontSize="17">
        <text x="56" y="222">
          {'F₁'}
        </text>
        <text x="305" y="104">
          {'F₂'}
        </text>
        <text x="247" y="42">
          P
        </text>
        <text x="355" y="171">
          x
        </text>
        <text x="202" y="22">
          y
        </text>
        <text x="272" y="260" fontSize="19">
          {'a² − b² = c²'}
        </text>
      </g>
    </svg>
  )
}

function SampleArt({ index }: { index: number }) {
  return (
    <svg
      viewBox="0 0 96 62"
      width="96"
      height="62"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      aria-hidden
    >
      {index === 0 &&
        [0, 1, 2, 3, 4].map(n => (
          <rect
            key={n}
            x={8 + 17 * n}
            y={44 - n * 9}
            width="10"
            height={10 + n * 9}
            rx="2"
            stroke="none"
            fill={n === 3 ? 'var(--citrus)' : 'currentColor'}
            opacity={n === 4 ? 0.35 : 1}
          />
        ))}
      {index === 1 && (
        <>
          <ellipse cx="48" cy="31" rx="40" ry="23" />
          <path d="M2 31h92M48 4v54" opacity=".45" />
          <path d="M15 31 72 12.6 81 31" stroke="var(--citrus)" />
          <circle cx="15" cy="31" r="2" fill="currentColor" />
          <circle cx="81" cy="31" r="2" fill="currentColor" />
        </>
      )}
      {index === 2 && (
        <>
          <path d="M0 40H94M40 2v56" opacity=".5" />
          <path d="M5 53 Q28 -24 48 26 T90 6" strokeWidth="2.3" />
          <path d="M32 4 76 59" stroke="var(--citrus)" />
          <circle cx="48" cy="24" r="3.5" stroke="none" fill="var(--citrus)" />
        </>
      )}
    </svg>
  )
}

type Props = {
  state: Snapshot
  busy: boolean
  onCreate: (goal: string) => void
}

export function GoalForm({ state, busy, onCreate }: Props) {
  const [goal, setGoal] = useState(state.profile?.goal ?? '')
  const [selected, setSelected] = useState(0)
  function submit(event: FormEvent) {
    event.preventDefault()
    onCreate(goal.trim() || samples[selected][1])
  }
  const grade = ['高一', '高二', '高三'].find(g => goal.includes(g)) ?? (goal ? null : '高二')
  return (
    <form onSubmit={submit} className={styles.goalForm}>
      <div className={styles.row}>
        <label htmlFor="math-goal" className={styles.fieldLabel}>
          {'说说你的年级和学习目标'}
        </label>
        <div className={styles.grades}>
          {['高一', '高二', '高三'].map(g => (
            <button
              type="button"
              key={g}
              aria-pressed={grade === g}
              disabled={busy}
              onClick={() =>
                setGoal(
                  g === '高二'
                    ? samples[selected][1]
                    : g === '高一'
                      ? '我读高一，想复习函数单调性'
                      : '我读高三，想开始高考总复习'
                )
              }
            >
              {g}
            </button>
          ))}
        </div>
      </div>
      <div className={styles.composer}>
        <PenLine aria-hidden size={19} />
        <input
          value={goal}
          placeholder={samples[selected][1]}
          id="math-goal"
          disabled={busy}
          maxLength={240}
          onChange={event => setGoal(event.currentTarget.value)}
          autoComplete="off"
        />
        <button className={styles.primary} disabled={busy}>
          {busy ? <LoaderCircle size={16} className="animate-spin" /> : null}
          {busy ? '整理学习地图…' : state.profile ? '更新学习地图' : '生成学习地图'}
          {!busy && <ArrowRight size={16} />}
        </button>
      </div>
      <p className={styles.fine}>
        {state.profile
          ? '切换年级会更新地图，已保存的笔记和作答记录仍会保留。'
          : '按人教 A 版整理课程，同步生成独立的 Obsidian 学习库。年级和学习目标可以随时调整。'}
      </p>
      {!state.profile && (
        <div className={styles.examples}>
          {samples.map(([title, sample, chapter], i) => (
            <button
              type="button"
              key={title}
              onClick={() => {
                setSelected(i)
                setGoal(sample)
              }}
              aria-pressed={goal === sample || (!goal && i === 0)}
              disabled={busy}
            >
              <SampleArt index={i} />
              <span>
                <small>{chapter}</small>
                <strong>{title}</strong>
              </span>
              {goal === sample || (!goal && i === 0) ? <Check size={17} /> : <Plus size={16} />}
            </button>
          ))}
        </div>
      )}
    </form>
  )
}

export function StartCourse(props: Props) {
  const { bank } = props.state
  return (
    <div className={styles.start}>
      <div className={styles.cover}>
        <div className={styles.lead}>
          <span className={styles.kicker}>
            <Sparkles size={15} />
            {props.state.rehearsal ? 'DeepTutor · 高中数学 · 彩排模式' : 'DeepTutor · 高中数学'}
          </span>
          <h1>
            {'今天，想弄懂'}
            <br />
            <em>{'哪一道题？'}</em>
          </h1>
          <p>{'拖动图形看规律，写下解题思路。家教会跟着你的每一步，找出下一道值得练的题。'}</p>
          <div className={styles.stats}>
            <span>
              <strong>{bank.drill}</strong>
              {' 道原创题'}
            </span>
            <span>
              <strong>{bank.paper + bank.curated}</strong>
              {' 道试卷题'}
            </span>
            <span>
              <strong>{bank.curated + bank.drill + (bank.personal_keys ?? 0)}</strong>
              {' 道可离线核对'}
            </span>
          </div>
        </div>
        <CoverArt />
      </div>
      <GoalForm {...props} />
    </div>
  )
}
