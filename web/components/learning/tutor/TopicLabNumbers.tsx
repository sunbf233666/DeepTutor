import { Dot, Label, curve, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

const count = { label: '项数 n', min: 1, max: 8, step: 1, start: 6 }
const pickTerm = { axis: 'x', value: (x: number) => 1 + (x - 39) / 46 } as const

// Terms occupy fixed columns, even when d = 0. The arrows count additions,
// not the distance between numerical values on a number line.
const termSpacing = 48
const termX = (i: number) => 32 + termSpacing * i
const termName = (n: number) => 'a' + '₁₂₃₄₅₆₇₈'[n - 1]
const signed = (v: number) => String(v).replace('-', '−')

function termGaps(n: number, d: number): ReturnType<Experiment['plot']> {
  const gaps = n - 1
  const increment = d < 0 ? signed(d) : '+' + d
  const factor = d < 0 ? '(' + signed(d) + ')' : String(d)
  const value = (i: number) => signed(5 + i * d)
  const summary = n + ' 项 · ' + gaps + ' 个间隔'
  const formula = termName(n) + ' = 5 + ' + gaps + ' × ' + factor + ' = ' + value(gaps)
  const chart = (
    <g textAnchor="middle" fontWeight={600} fontSize={18}>
      {Array.from({ length: count.max }, (_, i) => {
        const x = termX(i)
        const reached = i < n
        const current = i === gaps
        const tone = current ? hot : trace
        return (
          <g key={i}>
            {i > 0 && reached && (
              <g stroke={tone} strokeWidth={2.5}>
                <path d={'M' + (x - 42) + ' 81 q18 -48 36 0 l-8 -5 m8 5 l2 -9'} />
                <text x={x - 24} y={44} fill={tone} stroke="none">
                  {increment}
                </text>
              </g>
            )}
            <rect
              x={x - 21}
              y={85}
              width={42}
              height={40}
              rx={value(i).length > 2 ? 12 : 20}
              fill={tone}
              fillOpacity={current ? 0.17 : reached ? 0.06 : 0}
              stroke={tone}
              strokeWidth={current ? 3 : 1.5}
              strokeDasharray={reached ? undefined : '3 4'}
              strokeOpacity={reached ? 1 : 0.4}
            />
            {reached && (
              <text x={x} y={111} fill={ink} fontSize={value(i).length > 2 ? 16 : 19}>
                {value(i)}
              </text>
            )}
            <text x={x} y={149} fill={current ? hot : ink} opacity={reached ? 1 : 0.55}>
              {termName(i + 1)}
            </text>
          </g>
        )
      })}
      {gaps > 0 && (
        <path d={'M32 158 v7 H' + termX(gaps) + ' v-7'} stroke={trace} strokeWidth={2} />
      )}
      <text x={200} y={191} fill={ink}>
        {gaps ? '间隔数 = ' + n + ' − 1 = ' + gaps : '首项是起点 · 0 个间隔'}
      </text>
    </g>
  )
  return [chart, [summary, '加 ' + gaps + ' 次公差', formula]]
}

function series(n: number, terms: number[]) {
  const max = Math.max(1, ...terms)
  const min = Math.min(0, ...terms)
  const scale = 121 / (max - min)
  const base = 36 + max * scale
  const total = terms.slice(0, n).reduce((sum, x) => sum + x, 0)
  const chart = (
    <>
      <path d={`M13 ${base}H387`} stroke={ink} opacity={0.5} />
      {terms.map((x, i) => {
        const top = base - x * scale
        const col = 39 + 46 * i
        const color = i + 1 === n ? hot : trace
        return (
          <g key={i} opacity={i < n ? 1 : 0.3}>
            <rect
              x={col - 14}
              y={Math.min(base, top)}
              width={28}
              height={Math.abs(x) * scale}
              fill={color}
              rx={4}
            />
            <Label
              x={col}
              y={top + (x >= 0 ? -7 : 15)}
              text={fmt(x, 1)}
              color={i < n ? ink : trace}
            />
            <Label x={col} y={193} text={i + 1} color={color} />
          </g>
        )
      })}
    </>
  )
  return [chart, [`第 ${n} 项 ≈ ${fmt(terms[n - 1], 3)}`, `前 ${n} 项和 ≈ ${fmt(total, 3)}`]] as [
    typeof chart,
    string[],
  ]
}

function binomial(n: number, k: number) {
  let result = 1
  for (let i = 0; i < k; i++) result = (result * (n - i)) / (i + 1)
  return result
}

export const numbers = {
  termGaps: {
    title: '到第 n 项，要加几次公差？',
    prompt: '首项是 5。点选或拖到任一项，数一数经过的箭头。把公差调到 0 或负数，间隔数会变吗？',
    dial: count,
    drag: { axis: 'x', value: x => 1 + (x - termX(0)) / termSpacing },
    second: { label: '公差 d', min: -4, max: 5, step: 1, start: 3 },
    plot: termGaps,
  },
  arithmetic: {
    title: '把前 n 项加起来',
    prompt: '首项是 8。点击任一柱子累加到这一项。将公差调为负数，加入负数时前 n 项和怎样变化？',
    dial: count,
    drag: pickTerm,
    second: { label: '公差 d', min: -4, max: 5, step: 1, start: 3 },
    plot(n, d) {
      return series(
        n,
        Array.from({ length: 8 }, (_, i) => 8 + i * d)
      )
    },
  },
  geometric: {
    title: '每一步都乘同一个数',
    prompt: '首项是 8，柱顶数值取近似值。比较 q 小于、等于和大于 1 时，项数增加带来的变化。',
    dial: count,
    drag: pickTerm,
    second: { label: '公比 q', min: 0.5, max: 1.5, step: 0.05, start: 1.25 },
    plot(n, q) {
      return series(
        n,
        Array.from({ length: 8 }, (_, i) => 8 * q ** i)
      )
    },
  },
  binomial: {
    title: '独立投篮，最可能命中几次？',
    prompt:
      '柱高表示恰好命中 k 次的概率，橙色标出最高的柱。将命中率调到 50%，用柱顶的组合数解释图形为什么对称。',
    dial: { label: '命中率', min: 0, max: 100, step: 1, start: 50, unit: '%' },
    second: { label: '次数 n', min: 2, max: 8, step: 1, start: 4 },
    plot(rate, n) {
      const p = rate / 100
      const probs = Array.from(
        { length: n + 1 },
        (_, k) => binomial(n, k) * p ** k * (1 - p) ** (n - k)
      )
      const peak = Math.max(...probs)
      const step = 340 / (n + 1)
      const modes = probs.flatMap((v, i) => (Math.abs(v - peak) < 1e-10 ? [i] : []))
      return [
        <>
          <path d="M30 26V158H378M30 34H378M30 96H378" stroke={ink} opacity={0.22} />
          <Label x={20} y={38} text="1" />
          <Label x={17} y={100} text="0.5" />
          <Label x={20} y={162} text="0" />
          {probs.map((prob, k) => {
            const x = 34 + step * (k + 0.5)
            const h = prob * 124
            return (
              <g key={k}>
                <rect
                  x={x - step * 0.34}
                  width={step * 0.68}
                  y={158 - h}
                  height={h}
                  rx={4}
                  fill={modes.includes(k) ? hot : trace}
                />
                <Label x={x} y={150 - h} text={binomial(n, k)} />
                <Label x={x} y={180} text={k} />
              </g>
            )
          })}
          <Label x={386} y={180} text="k" />
        </>,
        [
          `E(X) = ${fmt(n * p)}`,
          `最可能命中 ${modes.join(' 或 ')} 次`,
          `峰值 ≈ ${fmt(peak * 100, 1)}%`,
        ],
      ]
    },
  },
  normal: {
    title: '同一个均值，不同的离散程度',
    prompt:
      '均值固定为 0。调大标准差看看曲线怎样变化。阴影始终覆盖均值两侧各一个标准差，面积约为 68.27%。',
    dial: { label: '标准差 σ', min: 0.5, max: 2, step: 0.01, start: 1 },
    plot(s) {
      const density = (x: number) => Math.exp(-0.5 * (x / s) ** 2) / (s * Math.sqrt(2 * Math.PI))
      const point = (x: number): [number, number] => [200 + 28 * x, 162 - 174 * density(x)]
      const shade = curve(-s, s, point)
      return [
        <>
          <path d="M12 162H388M200 12V162" stroke={ink} opacity={0.35} />
          <polygon
            points={`${200 - 28 * s},162 ${shade} ${200 + 28 * s},162`}
            fill={trace}
            fillOpacity={0.24}
          />
          <polyline points={curve(-6.5, 6.5, point)} stroke={trace} strokeWidth={2.6} />
          {[-s, s].map(x => (
            <g key={x}>
              <path d={`M${200 + 28 * x} 162V${point(x)[1]}`} stroke={hot} strokeWidth={2} />
              <Label x={200 + 28 * x} y={181} text={x < 0 ? '−σ' : 'σ'} />
            </g>
          ))}
          <Label x={200} y={181} text="0" />
        </>,
        [`方差 ${fmt(s * s, 4)}`, `密度峰值 ≈ ${fmt(density(0), 3)}`],
      ]
    },
  },
  conditional: {
    title: '只看一组，还是看全体？',
    prompt:
      '两组各 50 人，橘色表示达标。乙组一半达标。改变甲组达标人数，让组别与达标在这张表中恰好独立。',
    dial: { label: '甲组达标', min: 0, max: 50, step: 1, start: 35, unit: '人' },
    plot(a) {
      const total = a + 25
      const chi = (100 * (a - 25) ** 2) / (total * (100 - total))
      return [
        <>
          {[a, 25].map((n, i) => {
            const y = 30 + 82 * i
            const width = (292 * n) / 50
            return (
              <g key={i}>
                <Label x={36} y={y + 23} text={i ? '乙组' : '甲组'} />
                <rect x={70} y={y} width={292} height={34} rx={4} fill={trace} fillOpacity={0.25} />
                <rect x={70} y={y} width={width} height={34} rx={4} fill={hot} />
                <Label x={71} y={y + 54} text={`达标 ${n} 人`} anchor="start" />
                <Label x={362} y={y + 54} text={`未达标 ${50 - n} 人`} anchor="end" />
              </g>
            )
          })}
        </>,
        [`甲组 ${a * 2}%`, `总体 ${total}%`, `χ² ≈ ${fmt(chi)}`],
      ]
    },
  },
  stats: {
    title: '一个数能把平均数拉多远？',
    prompt:
      '固定 1、2、3、4，改变橘色的第 5 个数。比较平均数、中位数和标准差，留意数值特别大时的变化。',
    dial: { label: '第 5 个数', min: 0, max: 20, step: 1, start: 14 },
    plot(x) {
      const data = [1, 2, 3, 4, x]
      const mean = (10 + x) / 5
      const sorted = [...data].sort((a, b) => a - b)
      const sd = Math.sqrt(data.reduce((s, item) => s + (item - mean) ** 2, 0) / 5)
      const y = 159 - 6 * mean
      return [
        <>
          <path d="M20 159H380" stroke={ink} opacity={0.4} />
          {data.map((v, i) => (
            <g key={i}>
              <rect
                x={40 + i * 57}
                y={159 - 6 * v}
                width={32}
                height={6 * v}
                rx={3}
                fill={i === 4 ? hot : trace}
              />
              <Label x={56 + i * 57} y={180} text={v} />
            </g>
          ))}
          <path d={`M20 ${y}H315`} stroke={ink} strokeDasharray="5 4" strokeWidth={1.7} />
          <Label x={350} y={y + 4} text="平均数" />
        </>,
        [
          `平均数 ${fmt(mean)}`,
          `中位数 ${sorted[2]}`,
          `标准差 ≈ ${fmt(sd)}`,
          `极差 ${sorted[4] - sorted[0]}`,
        ],
      ]
    },
  },
  intervals: {
    title: '移动区间，寻找重叠部分',
    prompt:
      '全集为 [−6, 6]，固定 A，平移 B。试着让交集只剩一个点，再让 B 完全落在 A 中。全集里 A 之外的点组成它的补集。',
    dial: { label: 'B 的左端点', min: -6, max: 4, step: 0.5, start: 1 },
    plot(k) {
      const b = k + 2
      const lo = Math.max(-2, k)
      const hi = Math.min(2, b)
      const intersection = lo > hi ? '∅' : lo === hi ? `{${lo}}` : `[${lo}, ${hi}]`
      const union =
        lo > hi
          ? k > 2
            ? `[−2, 2] ∪ [${k}, ${b}]`
            : `[${k}, ${b}] ∪ [−2, 2]`
          : `[${Math.min(-2, k)}, ${Math.max(2, b)}]`
      const line = (label: string, y: number, left: number, right: number, color: string) => (
        <>
          <Label x={36} y={y + 5} text={label} />
          <path d={`M65 ${y}H377`} stroke={ink} opacity={0.25} />
          {left <= right && (
            <>
              <path
                d={`M${221 + 26 * left} ${y}H${221 + 26 * right}`}
                stroke={color}
                strokeWidth={5}
              />
              <Dot x={221 + 26 * left} y={y} color={color} />
              <Dot x={221 + 26 * right} y={y} color={color} />
            </>
          )}
        </>
      )
      return [
        <>
          {line('A', 32, -2, 2, trace)}
          {line('B', 80, k, b, ink)}
          {line('A∩B', 128, lo, hi, hot)}
          {[-6, -4, -2, 0, 2, 4, 6].map(i => (
            <g key={i}>
              <path
                d={`M${221 + 26 * i} 16V156`}
                stroke={ink}
                opacity={0.25}
                strokeDasharray="3 5"
              />
              <Label x={221 + 26 * i} y={177} text={i} />
            </g>
          ))}
        </>,
        [`A∩B = ${intersection}`, `A∪B = ${union}`],
      ]
    },
  },
} satisfies Record<string, Experiment>
