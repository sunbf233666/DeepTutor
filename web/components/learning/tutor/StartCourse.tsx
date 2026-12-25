'use client'

import { useState, type FormEvent } from 'react'
import { ArrowRight, Check, Cpu, LoaderCircle, PenLine, Plus, Sparkles } from 'lucide-react'
import { modelButton, type Snapshot } from './course'
import styles from './Tutor.module.css'

const grades = ['高一', '高二', '高三'] as const
function gradeIn(goal: string) {
  const text = goal.normalize('NFKC').replace(/\s+/g, '')
  if (/高(?:中)?[一1]|(?:10|十)年级|grade10(?!\d)/i.test(text)) return '高一'
  if (/高(?:中)?[二2]|(?:11|十一)年级|grade11(?!\d)/i.test(text)) return '高二'
  if (/高(?:中)?[三3]|(?:12|十二)年级|grade12(?!\d)/i.test(text)) return '高三'
  return undefined
}
const examples = {
  高一: [
    ['三角函数图象', '我读高一，想学画三角函数图象', '三角函数'],
    ['向量夹角', '高一，想学会求向量夹角', '向量'],
    ['分段函数', '我上高一，想搞懂分段函数的边界', '函数'],
  ],
  高二: [
    ['条件概率', '我读高二，想用掷骰子理解条件概率', '概率'],
    ['空间距离', '高二，想用点到平面的例子理解空间距离', '立体几何'],
    ['导数与单调性', '高二，想弄懂导数与单调性的关系', '导数'],
  ],
  高三: [
    ['百分位数', '我读高三，想复习百分位数', '统计'],
    ['椭圆标准方程', '高三总复习，想练椭圆标准方程', '圆锥曲线'],
    ['导数与最值', '我读高三，想强化导数与最值', '导数'],
  ],
} as const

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

// One period, with the zeros and both turning points on the sample grid.
const sine = Array.from({ length: 65 }, (_, i) =>
  [8 + (80 * i) / 64, (31 - 21 * Math.sin((i * Math.PI) / 32)).toFixed(2)].join(',')
).join(' ')

function SampleArt({ title }: { title: (typeof examples)[keyof typeof examples][number][0] }) {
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
      {title === '三角函数图象' && (
        <>
          <path d="M2 31H94M8 3V59" opacity=".5" />
          <path d="M28 31V10M68 31V52" strokeDasharray="3 3" opacity=".45" />
          <polyline points={sine} strokeWidth="2.4" />
          <circle cx="28" cy="10" r="3.5" fill="var(--citrus)" stroke="none" />
          <circle cx="68" cy="52" r="3.5" fill="var(--citrus)" stroke="none" />
        </>
      )}
      {title === '向量夹角' && (
        <>
          <path d="M10 52 54 9m-8 0h8v8M10 52H89l-6 -5m6 5-6 5" strokeWidth="2.4" />
          <path d="M27 35A24 24 0 0 1 34 52" stroke="var(--citrus)" strokeWidth="3" />
        </>
      )}
      {title === '分段函数' && (
        <>
          <path d="M3 49H93M46 4V58" opacity=".4" />
          <path d="M6 9 46 49 M46 34 Q68 34 89 7" strokeWidth="2.4" />
          <circle cx="46" cy="49" r="3.5" fill="var(--field)" />
          <circle cx="46" cy="34" r="3.5" stroke="none" fill="var(--citrus)" />
        </>
      )}
      {title === '条件概率' && (
        <>
          {/* The lower row is the event “even”, with 4 and 6 highlighted. */}
          <rect x="5" y="31" width="86" height="28" rx="9" />
          {[1, 3, 5, 2, 4, 6].map((n, i) => (
            <g key={n} transform={`translate(${20 + (i % 3) * 28} ${n % 2 ? 15 : 45})`}>
              <circle
                r="10"
                stroke="none"
                fill={n === 4 || n === 6 ? 'var(--citrus)' : 'currentColor'}
                opacity={n % 2 ? 0.12 : n === 2 ? 0.2 : 1}
              />
              <text
                y="5"
                textAnchor="middle"
                fontSize="14"
                fontWeight="600"
                stroke="none"
                fill={n === 4 || n === 6 ? '#142821' : 'currentColor'}
              >
                {n}
              </text>
            </g>
          ))}
        </>
      )}
      {title === '空间距离' && (
        <>
          <path d="M3 54 26 30H93L70 54Z" fill="currentColor" fillOpacity=".08" />
          <path d="M13 44H80M48 7 18 44" strokeDasharray="4 3" opacity=".55" />
          <path d="M48 7V44" stroke="var(--citrus)" strokeWidth="3" />
          <path d="M48 36H56V44" />
          <circle cx="48" cy="7" r="3.5" fill="currentColor" />
          <circle cx="48" cy="44" r="2.5" fill="var(--citrus)" stroke="none" />
        </>
      )}
      {title === '百分位数' &&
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
      {title === '椭圆标准方程' && (
        <>
          <ellipse cx="48" cy="31" rx="40" ry="23" />
          <path d="M2 31h92M48 4v54" opacity=".45" />
          <path d="M15 31 72 12.6 81 31" stroke="var(--citrus)" />
          <circle cx="15" cy="31" r="2" fill="currentColor" />
          <circle cx="81" cy="31" r="2" fill="currentColor" />
        </>
      )}
      {title.startsWith('导数') && (
        <>
          <path d="M2 31H94M48 2v56" opacity=".4" />
          <path d="M8 10Q48 90 88 10" strokeWidth="2.3" />
          {title === '导数与单调性' ? (
            <>
              <path d="M50 58 92 16" stroke="var(--citrus)" strokeWidth="2.3" />
              <circle cx="68" cy="40" r="3.5" stroke="none" fill="var(--citrus)" />
            </>
          ) : (
            <>
              <path d="M15 50H81" stroke="var(--citrus)" strokeWidth="2.3" />
              <circle cx="48" cy="50" r="3.5" stroke="none" fill="var(--citrus)" />
            </>
          )}
        </>
      )}
    </svg>
  )
}

type Props = {
  state: Snapshot
  busy: boolean
  onCreate: (goal: string) => void
  onModel?: () => void
}

export function GoalForm({ state, busy, onCreate, onModel }: Props) {
  const [goal, setGoal] = useState(state.profile?.goal ?? '')
  const [selected, setSelected] = useState(0)
  const [lastGrade, setLastGrade] = useState(grades.find(g => g === state.profile?.grade))
  const grade = gradeIn(goal) ?? lastGrade ?? '高二'
  const samples = examples[grade]
  function submit(event: FormEvent) {
    event.preventDefault()
    const text = goal.trim()
    // Honour an explicitly chosen grade even if the learner replaces the
    // example sentence with a short topic. A typed grade takes precedence.
    onCreate(
      text && lastGrade && !gradeIn(text) ? lastGrade + '，' + text : text || samples[selected][1]
    )
  }
  return (
    <form onSubmit={submit} className={styles.goalForm}>
      <div className={styles.row}>
        <label htmlFor="math-goal" className={styles.fieldLabel}>
          {'说说你的年级和学习目标'}
        </label>
        <div className={styles.grades}>
          {grades.map(g => (
            <button
              type="button"
              key={g}
              aria-pressed={grade === g && (!goal || !!lastGrade || goal.includes(g))}
              disabled={busy}
              onClick={() => {
                setLastGrade(g)
                setSelected(0)
                setGoal(examples[g][0][1])
              }}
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
          maxLength={lastGrade && !gradeIn(goal) ? 237 : 240}
          onChange={event => {
            const value = event.currentTarget.value
            const recognized = gradeIn(value)
            if (recognized && recognized !== lastGrade) {
              setLastGrade(recognized)
              setSelected(0)
            }
            setGoal(value)
          }}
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
      <div className={styles.provider}>
        <Cpu size={14} aria-hidden />
        {state.model.configured ? (
          <span>
            {'已配置 ' +
              state.model.name +
              (state.model.vision ? ' · 支持解答图' : ' · 文字答疑') +
              '。默认在本地核对。'}
          </span>
        ) : (
          <span>
            {'本地模式 · 可学习、练习和整理笔记。使用 AI 答疑或拍照诊断前，请先配置大模型 API。'}
          </span>
        )}
        {onModel && (
          <button type="button" className={styles.pill} disabled={busy} onClick={onModel}>
            {modelButton(state.model)}
            <ArrowRight size={14} aria-hidden />
          </button>
        )}
      </div>
      {!state.profile && (
        <div className={styles.examples}>
          {samples.map(([title, sample, chapter], i) => (
            <button
              type="button"
              key={title}
              onClick={() => {
                setLastGrade(grade)
                setSelected(i)
                setGoal(sample)
              }}
              aria-pressed={goal === sample || (!goal && i === selected)}
              disabled={busy}
            >
              <SampleArt title={title} />
              <span>
                <small>{chapter}</small>
                <strong>{title}</strong>
              </span>
              {goal === sample || (!goal && i === selected) ? (
                <Check size={17} />
              ) : (
                <Plus size={16} />
              )}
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
