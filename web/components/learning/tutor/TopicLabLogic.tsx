import { Dot, Label, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'
import { functions } from './TopicLabFunctions'

const thresholdX = (v: number) => 200 + 28 * v
const thresholdValue = (x: number) => (x - 200) / 28
const truth = (value: boolean) => (value ? '真' : '假')
const signed = (value: number) => (value < 0 ? '(' + value + ')' : String(value))

export const logic = {
  ...functions,
  overlapCount: {
    title: '同一列的人只算一次',
    prompt:
      '阅读组 8 人，跑步组 6 人。拖动第二排，让两组的格子上下对齐。每多一人参加两组，总人数会怎样变？',
    dial: { label: '两组都参加', min: 0, max: 6, step: 1, start: 3, unit: '人' },
    drag: { axis: 'x', value: x => 8 - (x - 66) / 23 },
    plot(shared) {
      const start = 8 - shared
      return [
        <>
          {[8, 6, 14 - shared].map((size, row) => {
            const y = [40, 95, 161][row]
            return (
              <g key={row}>
                <Label x={28} y={y + 5} text={['阅读', '跑步', '合并'][row]} />
                {Array.from({ length: size }, (_, i) => {
                  const col = row === 1 ? start + i : i
                  const both = col >= start && col < 8
                  return (
                    <rect
                      key={i}
                      x={57 + col * 23}
                      y={y - 12}
                      width={18}
                      height={24}
                      rx={4}
                      fill={both ? hot : trace}
                      fillOpacity={row === 2 ? 1 : 0.75}
                    />
                  )
                })}
              </g>
            )
          })}
          {Array.from({ length: shared }, (_, i) => (
            <path
              key={i}
              d={`M${66 + (start + i) * 23} 56V79`}
              stroke={hot}
              strokeDasharray="3 3"
              strokeWidth={2}
            />
          ))}
          <path d="M52 130H385" stroke={ink} opacity={0.3} />
          <Dot x={66 + start * 23} y={95} color={ink} />
        </>,
        [
          `重复计入 ${shared} 人`,
          `至少一组 8 + 6 − ${shared} = ${14 - shared} 人`,
          `恰好一组 ${14 - shared * 2} 人`,
        ],
      ]
    },
  },
  implication: {
    title: '从哪个条件能推出另一个？',
    prompt:
      '在实数范围内，拖动两条射线的空心端点。哪条射线完全落在另一条内？用虚线标出的数检验反方向。',
    dial: { label: 'p 的下界 a', min: -4, max: 4, step: 1, start: 2 },
    second: { label: 'q 的下界 b', min: -4, max: 4, step: 1, start: 0 },
    drag: {
      axis: 'x',
      value: thresholdValue,
      second: { hit: (_, y) => y > 91, value: thresholdValue },
    },
    plot(a, b) {
      const mid = (a + b) / 2
      const verdict = a === b ? '充要条件' : a > b ? '充分不必要条件' : '必要不充分条件'
      return [
        <>
          {[a, b].map((bound, i) => {
            const x = thresholdX(bound)
            const y = 62 + i * 72
            const color = i ? hot : trace
            return (
              <g key={i}>
                <Label
                  x={18}
                  y={y - 25}
                  anchor="start"
                  color={color}
                  text={(i ? 'q' : 'p') + '  ·  x > ' + bound}
                />
                <path d={`M22 ${y}H380`} stroke={ink} opacity={0.3} />
                <path d={`M${x + 6} ${y}H380m-7 -5l7 5 -7 5`} stroke={color} strokeWidth={3} />
                <circle cx={x} cy={y} r={5.5} stroke={color} strokeWidth={2.5} />
                <Label x={x} y={y + 22} text={bound} color={color} />
              </g>
            )
          })}
          {a !== b && (
            <path
              d={`M${thresholdX(mid)} 48V147`}
              stroke={ink}
              strokeWidth={1.5}
              strokeDasharray="3 4"
            />
          )}
          <Label
            x={200}
            y={185}
            text={a === b ? '两条射线完全重合' : `x = ${mid} 只满足 ${a > b ? 'q' : 'p'}`}
          />
        </>,
        [`p ⇒ q 为${truth(a >= b)}`, `q ⇒ p 为${truth(b >= a)}`, `p 是 q 的${verdict}`],
      ]
    },
  },
  quantifiers: {
    title: '一条线检验七个整数',
    prompt:
      '只看 −3 到 3 的七个整数。上下拖动虚线，绿点满足 x² ≥ k，橘点就是反例。线穿过点时它归哪边？',
    dial: { label: '门槛 k', min: 0, max: 10, step: 1, start: 1 },
    drag: { axis: 'y', value: (_, y) => (150 - y) / 12 },
    plot(k) {
      const inputs = [-3, -2, -1, 0, 1, 2, 3]
      const hits = inputs.filter(x => x * x >= k).length
      const level = 150 - 12 * k
      return [
        <>
          <path d="M22 150H380" stroke={ink} opacity={0.4} />
          <Label x={20} y={19} anchor="start" text="x²" />
          <Label x={384} y={178} text="x" />
          {inputs.map(x => {
            const color = x * x >= k ? trace : hot
            const cx = 200 + 48 * x
            const y = 150 - 12 * x * x
            return (
              <g key={x}>
                <path d={`M${cx} 150V${y}`} strokeWidth={18} opacity={0.17} stroke={color} />
                <Dot x={cx} y={y} color={color} />
                <Label x={cx} y={178} text={x} />
              </g>
            )
          })}
          <path d={`M22 ${level}H365`} stroke={ink} strokeDasharray="4 4" strokeWidth={1.6} />
          <Label x={379} y={level + 5} text={k} />
        </>,
        [
          `${hits}/7 满足`,
          `∀x，x² ≥ ${k} 为${truth(hits === 7)}`,
          `原命题的否定 ∃x，x² < ${k} 为${truth(hits < 7)}`,
          `∃x，x² ≥ ${k} 为${truth(hits > 0)}`,
        ],
      ]
    },
  },
  orderScale: {
    title: '同乘一个数，谁跑到了右边？',
    prompt: '固定 a = −2，b = 3。拖动下方的橘点改变乘数。经过 0 时，两个点的位置关系有什么变化？',
    dial: { label: '乘数 c', min: -4, max: 4, step: 0.5, start: -2 },
    drag: { axis: 'x', value: x => (x - 200) / 39 },
    plot(c) {
      const a = -2 * c,
        b = 3 * c
      const x = 200 + 13 * a,
        y = 200 + 13 * b
      return [
        <>
          <path d="M20 56H380M20 144H380M200 24V167" stroke={ink} opacity={0.4} />
          <path d={`M174 56L${x} 144`} stroke={trace} strokeWidth={2.5} />
          <path d={`M239 56L${y} 144`} stroke={hot} strokeWidth={2.5} />
          <Dot x={174} y={56} color={trace} />
          <Dot x={239} y={56} />
          <Label x={164} y={38} color={trace} text="a = −2" />
          <Label x={244} y={38} color={hot} text="b = 3" />
          <Dot x={x} y={144} color={trace} />
          <Dot x={y} y={144} />
          {c === 0 ? (
            <Label x={200} y={178} text="两个点都落在 0" />
          ) : (
            <>
              <Label x={x} y={168} color={trace} text={a} />
              <Label x={y} y={188} color={hot} text={b} />
            </>
          )}
        </>,
        [
          'a < b',
          `ac = ${a} ${a < b ? '<' : a > b ? '>' : '='} ${b} = bc`,
          c < 0 ? '乘负数，顺序反转' : c > 0 ? '乘正数，顺序保持' : '乘零，大小信息丢失',
        ],
      ]
    },
  },
  absoluteBand: {
    title: '同一个半径，端点算不算？',
    prompt:
      '两行都以 a 为中心。拖动上方端点调节 r，或拖动下方中心。把右侧的 r 调到零或负数，再比较两行。',
    dial: { label: '右侧的数 r', min: -1, max: 4, step: 0.5, start: 3 },
    second: { label: '中心 a', min: -2, max: 2, step: 1, start: 2 },
    drag: {
      axis: 'x',
      value: (x, _, a) => Math.abs(thresholdValue(x) - a),
      second: { hit: (_, y) => y > 100, value: thresholdValue },
    },
    plot(r, a) {
      const l = a - r,
        h = a + r
      const inside = r > 0 ? `(${l}, ${h})` : '∅'
      const closed = r > 0 ? `[${l}, ${h}]` : r === 0 ? `{${a}}` : '∅'
      return [
        <>
          {[false, true].map((inclusive, i) => {
            const y = 65 + 89 * i
            const color = inclusive ? hot : trace
            return (
              <g key={i}>
                <Label
                  x={200}
                  y={y - 29}
                  text={`|x − a| ${inclusive ? '≤' : '<'} ${r}`}
                  color={color}
                />
                <path d={`M16 ${y}H384`} stroke={ink} opacity={0.4} />
                <path d={`M${thresholdX(a)} ${y - 7}v14`} stroke={ink} strokeWidth={2} />
                {r > 0 && (
                  <>
                    <path
                      d={`M${thresholdX(l) + 5} ${y}H${thresholdX(h) - 5}`}
                      stroke={color}
                      strokeWidth={4}
                    />
                    {[l, h].map(v => (
                      <g key={v}>
                        <circle
                          cx={thresholdX(v)}
                          cy={y}
                          r={5}
                          stroke={color}
                          strokeWidth={2}
                          fill={inclusive ? color : 'none'}
                        />
                        <Label x={thresholdX(v) + (v < a ? -6 : 6)} y={y + 24} text={v} />
                      </g>
                    ))}
                  </>
                )}
                {r === 0 && inclusive && <Dot x={thresholdX(a)} y={y} />}
                {r <= 0 && (
                  <Label
                    x={thresholdX(a)}
                    y={y + 24}
                    text={r === 0 && inclusive ? a : '∅'}
                    color={color}
                  />
                )}
              </g>
            )
          })}
        </>,
        [`中心 a = ${a}`, `严格不等式 ${inside}`, `含等号 ${closed}`],
      ]
    },
  },
  squareGap: {
    title: '拼出两块等面积的矩形',
    prompt:
      '把边长为 a、b 的两个正方形并排。两块绿色矩形的面积各为 ab，橘色小正方形的边长是多少？试着让它消失。',
    dial: { label: '边长 a', min: 1, max: 8, step: 1, start: 7 },
    second: { label: '边长 b', min: 1, max: 8, step: 1, start: 3 },
    plot(a, b) {
      const side = 16 * Math.max(a, b),
        short = 16 * Math.min(a, b)
      const left = 200 - (side + short) / 2
      const gap = (a - b) ** 2
      return [
        <>
          <Label
            x={200}
            y={20}
            text={gap === 0 ? '两块矩形恰好铺满' : `剩余边长 |a − b| = ${Math.abs(a - b)}`}
            color={gap ? hot : trace}
          />
          <g transform={`translate(${left} 165)`}>
            <rect
              y={-side}
              width={short}
              height={side}
              fill={trace}
              fillOpacity={0.25}
              stroke={trace}
              strokeWidth={1.8}
            />
            <rect
              x={short}
              y={-short}
              width={side}
              height={short}
              fill={trace}
              fillOpacity={0.5}
              stroke={trace}
              strokeWidth={1.8}
            />
            {gap > 0 && (
              <rect
                x={short}
                y={-side}
                width={side - short}
                height={side - short}
                fill={hot}
                fillOpacity={0.35}
                stroke={hot}
                strokeWidth={2}
              />
            )}
            <path d={`M${side} 0V-${short}`} stroke={ink} strokeDasharray="3 4" strokeWidth={1.5} />
            <Label x={side / 2} y={20} text={side / 16} />
            <Label x={side + short / 2} y={20} text={short / 16} />
          </g>
        </>,
        [
          `a² + b² = ${a * a + b * b}`,
          `2ab = ${2 * a * b}`,
          `差 = (a − b)² = ${gap}`,
          `2(a² + b²) − (a + b)² = ${gap}`,
        ],
      ]
    },
  },
  coefficientPairs: {
    title: '从乘法表挑出同次项',
    prompt:
      'P(x) = (1 + 2x + 3x²)(4 + bx)。先选次数 k，合并同色格子的贡献。再看 P(1) 和 P(−1) 的平均值，为什么只剩偶次项？',
    dial: { label: '目标次数 k', min: 0, max: 3, step: 1, start: 2 },
    second: { label: '一次项系数 b', min: -4, max: 4, step: 1, start: -1 },
    plot(k, b) {
      const coefficients = [4, 8 + b, 12 + 2 * b, 3 * b]
      const plus = 6 * (4 + b),
        minus = 2 * (4 - b)
      const powers = ['1', 'x', 'x²', 'x³']
      const cells = [1, 2, 3].flatMap((a, j) =>
        [4, b].map((v, i) => ({ j, i, power: i + j, product: a * v }))
      )
      return [
        <>
          {['1', '2x', '3x²'].map((name, j) => (
            <Label key={name} x={120 + j * 103} y={24} text={name} />
          ))}
          <Label x={36} y={64} text="4" />
          <Label x={36} y={113} text={`${b}x`} />
          {cells.map(({ j, i, power, product }) => {
            const color = power === k ? hot : trace
            const x = 120 + 103 * j,
              y = 59 + 49 * i
            return (
              <g key={j + '-' + i}>
                <rect
                  x={x - 48}
                  y={y - 21}
                  width={96}
                  height={42}
                  rx={7}
                  fill={color}
                  fillOpacity={power === k ? 0.18 : 0.055}
                  stroke={color}
                  strokeWidth={power === k ? 2 : 0.7}
                />
                <Label
                  x={x}
                  y={y + 5}
                  text={power === 0 ? product : product + '·' + powers[power]}
                  color={power === k ? hot : ink}
                />
              </g>
            )
          })}
          <Label
            x={200}
            y={156}
            color={hot}
            text={
              cells
                .filter(cell => cell.power === k)
                .map(cell => signed(cell.product))
                .join(' + ') +
              ' = ' +
              coefficients[k]
            }
          />
          <Label x={200} y={185} text={`P(1) = ${plus}    ·    P(−1) = ${minus}`} />
        </>,
        [
          `${k} 次项系数 = ${coefficients[k]}`,
          `偶次项系数和 = ${(plus + minus) / 2}`,
          `奇次项系数和 = ${(plus - minus) / 2}`,
        ],
      ]
    },
  },
  factorTriple: {
    title: '三个相邻整数里的 2 和 3',
    prompt:
      '改变中间的整数 n。每列代表一个因子，勾号表示它能被左侧的数整除。为什么乘积一定能被 6 整除？',
    dial: { label: '中间的数 n', min: -12, max: 12, step: 1, start: 5 },
    plot(n) {
      const factors = [n - 1, n, n + 1]
      const product = (n - 1) * n * (n + 1)
      return [
        <>
          <Label x={45} y={90} text="2 的倍数" color={trace} />
          <Label x={45} y={131} text="3 的倍数" color={hot} />
          {factors.map((v, i) => {
            const x = 135 + 97 * i
            return (
              <g key={i}>
                <Label x={x} y={23} text={['n − 1', 'n', 'n + 1'][i]} />
                <Label x={x} y={51} text={v} />
                {[2, 3].map((d, j) => {
                  const y = 85 + 41 * j,
                    color = j ? hot : trace
                  const divisible = v % d === 0
                  return (
                    <g key={d}>
                      <rect
                        x={x - 42}
                        y={y - 17}
                        width={84}
                        height={34}
                        rx={7}
                        fill={color}
                        fillOpacity={divisible ? 0.2 : 0.04}
                      />
                      {divisible ? (
                        <path d={`M${x - 8} ${y}l5 6 12 -13`} stroke={color} strokeWidth={3} />
                      ) : (
                        <path d={`M${x - 5} ${y}h10`} stroke={ink} opacity={0.4} />
                      )}
                    </g>
                  )
                })}
              </g>
            )
          })}
          <Label x={200} y={178} text={factors.map(signed).join(' × ') + ' = ' + product} />
        </>,
        [
          `n³ − n = ${product}`,
          `除以 6 得 ${product / 6}`,
          `${factors.filter(v => v % 2 === 0).length} 个偶数，1 个 3 的倍数`,
        ],
      ]
    },
  },
} satisfies Record<string, Experiment>
