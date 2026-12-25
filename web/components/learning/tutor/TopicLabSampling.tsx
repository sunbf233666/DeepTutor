import { Dot, Label, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

const sorted = [2, 4, 7, 8, 11]

// Replay one fixed sample path. Going backwards and forwards reveals the same tosses.
const tosses = [
  '1110101101',
  '1001000110',
  '0101010010',
  '1001110000',
  '0010001101',
  '0111000111',
  '1010111010',
  '1101100101',
  '1000010010',
  '1010101000',
].join('')
function replay(sequence: string) {
  let heads = 0
  return Array.from(sequence, (toss, i) => {
    heads += Number(toss)
    return { heads, frequency: heads / (i + 1) }
  })
}
const trials = replay(tosses)
const trialStep = 324 / (trials.length - 1)
const trialX = (i: number) => 48 + trialStep * i
const trialY = (frequency: number) => 162 - 132 * frequency

const plotX = (x: number) => 43 + 49 * x
const plotY = (y: number) => 117 - 10 * y

// Five points on y = x + 1. Only the last observation can move vertically.
// Picking any observation changes the residual, never the fitted sample.
function fit(last: number, selected: number) {
  const values = [2, 3, 4, 5, 6, last]
  const meanX = (1 + values.length) / 2
  const meanY = values.reduce((a, b) => a + b) / values.length
  let xx = 0,
    yy = 0,
    xy = 0
  values.forEach((y, i) => {
    const u = i + 1 - meanX
    const v = y - meanY
    xx += u ** 2
    yy += v ** 2
    xy += u * v
  })
  const slope = xy / xx
  const intercept = meanY - slope * meanX
  const r = xy / Math.sqrt(xx * yy)
  const predicted = intercept + slope * selected
  const actual = values[selected - 1]
  const residual = actual - predicted
  return { values, meanX, meanY, xx, yy, xy, slope, intercept, r, predicted, actual, residual }
}

function regressionPlot(last: number, selected: number): ReturnType<Experiment['plot']> {
  const { values, xy, slope, intercept, r, predicted, actual, residual } = fit(last, selected)
  const px = plotX(selected)
  const py = plotY(predicted)
  const direction = Math.abs(xy) < 1e-10 ? '零线性相关' : r < 0 ? '负相关' : '正相关'
  return [
    <>
      {[-4, 0, 4, 8].map(y => (
        <g key={y}>
          <path d={'M43 ' + plotY(y) + 'H371'} stroke={ink} opacity={y === 0 ? 0.5 : 0.14} />
          <Label x={27} y={plotY(y) + 5} anchor="end" text={y} />
        </g>
      ))}
      <path d="M43 9V165" stroke={ink} opacity={0.6} />
      <Label x={26} y={17} text="y" />
      <Label x={385} y={121} text="x" />
      <path
        d={'M43 ' + plotY(1) + 'L' + plotX(6.5) + ' ' + plotY(7.5)}
        stroke={ink}
        opacity={0.5}
        strokeWidth={1.6}
        strokeDasharray="5 5"
      />
      <path
        d={'M43 ' + plotY(intercept) + 'L' + plotX(6.5) + ' ' + plotY(intercept + 6.5 * slope)}
        stroke={trace}
        strokeWidth={2.6}
      />
      <path d={'M' + px + ' ' + plotY(actual) + 'V' + py} stroke={hot} strokeWidth={2.6} />
      {values.map((y, i) => (
        <g key={i}>
          <circle cx={plotX(i + 1)} cy={plotY(y)} r={4.5} fill={i === 5 ? hot : ink} />
          {selected === i + 1 && (
            <rect
              x={px - 15}
              y={169}
              width={30}
              height={26}
              rx={7}
              fill={hot}
              fillOpacity={0.15}
              stroke={hot}
            />
          )}
          <Label x={plotX(i + 1)} y={187} text={i + 1} color={i + 1 === selected ? hot : ink} />
        </g>
      ))}
      <circle cx={plotX(6)} cy={plotY(last)} r={10} fill={hot} fillOpacity={0.15} />
      <path d={'M' + px + ' ' + (py - 7) + 'l7 7-7 7-7-7Z'} stroke={trace} strokeWidth={2.2} />
      <Label x={359} y={plotY(last) + 5} text="A" color={hot} />
    </>,
    [
      '相关系数 r ≈ ' + fmt(r, 3) + ' · ' + direction,
      '斜率 b ≈ ' + fmt(slope, 3),
      '截距 a ≈ ' + fmt(intercept, 3),
      'x = ' + selected + '，预测 ŷ ≈ ' + fmt(predicted, 3),
      '残差 e ≈ ' + actual + ' − ' + fmt(predicted, 3) + ' = ' + fmt(residual, 3),
    ],
  ]
}

function regressionSteps(last: number, selected: number) {
  const { values, meanX, meanY, xx, yy, xy, slope, intercept, predicted, actual, residual, r } =
    fit(last, selected)
  return [
    '按 x 从 1 到 6 配对，y 依次为 ' +
      values.join('、') +
      '。均值 x̄ = ' +
      meanX +
      '，ȳ ≈ ' +
      fmt(meanY, 3) +
      '。',
    '每个坐标先减本列均值。离差平方和 Sxx = ' +
      xx +
      '，Syy ≈ ' +
      fmt(yy, 3) +
      '。逐对相乘再求和，Sxy = ' +
      fmt(xy, 3) +
      '。',
    '相关系数 r = Sxy / √(Sxx × Syy) ≈ ' +
      fmt(r, 3) +
      '。相关不能证明因果，r 为 0 也不能排除非线性关系。',
    '用 x 预测 y，斜率 b = Sxy / Sxx ≈ ' +
      fmt(slope, 3) +
      '。直线经过样本中心，截距 a = ȳ − b × x̄ ≈ ' +
      fmt(intercept, 3) +
      '。',
    '代入 x = ' +
      selected +
      '，ŷ = a + bx ≈ ' +
      fmt(predicted, 3) +
      '。实际值 ' +
      actual +
      ' 减预测值，得残差 ' +
      fmt(residual, 3) +
      (Math.abs(residual) < 1e-10
        ? '，点在线上。'
        : residual > 0
          ? '，点在线上方。'
          : '，点在线下方。'),
    '前五点都在虚线 y = x + 1 上。移动离群点会影响整条拟合直线。发现离群点应先检查数据来源，再决定如何处理。',
  ]
}

const pct = (p: number) => fmt(p * 100, 2) + '%'

// Let one branch have zero probability without ever dividing by it.
// The within-bag rates describe the contents even if a bag is never drawn.
function bagTree(a: number, blue: number) {
  const pa = a / 100
  const qa = blue / 100
  const qb = 0.25
  // Work in whole tickets so a tie like 53.125% always rounds to 53.13%.
  const tickets = [a * blue, a * (100 - blue), (100 - a) * 25, (100 - a) * 75]
  const leaves = tickets.map(n => n / 10000)
  const hits = tickets[0] + tickets[2]
  const posterior = hits === 0 ? null : Math.round((10000 * tickets[0]) / hits) / 10000
  return { pa, qa, qb, leaves, total: hits / 10000, posterior }
}

function treePlot(a: number, blue: number): ReturnType<Experiment['plot']> {
  const { pa, qa, qb, leaves, total, posterior } = bagTree(a, blue)
  return [
    <>
      <Label x={42} y={22} text="选袋" />
      <Label x={180} y={22} text="袋内比例" />
      <Label x={343} y={22} text="路径概率" />
      {[pa, 1 - pa].map((prob, i) => {
        const y = 62 + i * 76
        return (
          <g key={i}>
            <path
              d={'M22 100L101 ' + y}
              stroke={ink}
              strokeWidth={1 + 3 * prob}
              opacity={prob ? 0.6 : 0.16}
            />
            <Label x={50} y={i ? 146 : 61} text={pct(prob)} color={i ? ink : hot} />
            <Label x={117} y={y + 5} text={i ? '乙' : '甲'} />
          </g>
        )
      })}
      {[qa, 1 - qa, qb, 1 - qb].map((prob, i) => {
        const y = 43 + 38 * i
        const tone = i % 2 ? ink : trace
        return (
          <g key={i}>
            <path
              d={'M132 ' + (i < 2 ? 62 : 138) + 'L214 ' + y}
              stroke={tone}
              strokeWidth={1 + 5 * leaves[i]}
              opacity={leaves[i] ? 0.75 : 0.2}
            />
            <Label
              x={222}
              y={y + 5}
              anchor="start"
              text={(i % 2 ? '白 ' : '蓝 ') + pct(prob)}
              color={tone}
            />
            <rect
              x={302}
              y={y - 13}
              width={81}
              height={27}
              rx={6}
              fill={tone}
              fillOpacity={i % 2 ? 0.04 : 0.13}
            />
            <Label x={343} y={y + 5} text={pct(leaves[i])} color={tone} />
          </g>
        )
      })}
      <Dot x={22} y={100} />
      <path d="M24 183H126" stroke={ink} strokeWidth={3} opacity={0.2} />
      <Dot x={24 + 1.02 * a} y={183} />
      <Label x={142} y={187} anchor="start" text="沿一条路径乘，两条蓝球路径加" />
    </>,
    [
      '甲袋且蓝 ' + pct(leaves[0]),
      '乙袋且蓝 ' + pct(leaves[2]),
      'P(蓝) = ' + pct(total),
      posterior === null ? '没有蓝球结果，P(甲 | 蓝) 无定义' : 'P(甲 | 蓝) ≈ ' + pct(posterior),
    ],
  ]
}

function treeSteps(a: number, blue: number) {
  const { pa, qa, qb, total, posterior, leaves } = bagTree(a, blue)
  return [
    '先选袋再摸球。甲袋蓝球占 ' +
      pct(qa) +
      '，乙袋蓝球占 ' +
      pct(qb) +
      '。这两个比例只描述各自袋内的组成。',
    '沿树枝相乘，甲袋且蓝为 ' +
      pct(pa) +
      ' × ' +
      pct(qa) +
      ' = ' +
      pct(leaves[0]) +
      '，乙袋且蓝为 ' +
      pct(1 - pa) +
      ' × ' +
      pct(qb) +
      ' = ' +
      pct(leaves[2]) +
      '。',
    '两条蓝球路径互斥，P(蓝) = ' +
      pct(leaves[0]) +
      ' + ' +
      pct(leaves[2]) +
      ' = ' +
      pct(total) +
      '。选袋机会不等时，要用各自权重。',
    posterior === null
      ? '摸到蓝球的概率为零，不能把零作分母。此时无法定义已知蓝球来自甲袋的条件概率。'
      : '已知摸到蓝球，只保留两条蓝球路径。P(甲 | 蓝) = ' +
        pct(leaves[0]) +
        ' ÷ ' +
        pct(total) +
        ' ≈ ' +
        pct(posterior) +
        '。竖线右边的条件决定分母。',
  ]
}

export const sampling = {
  regression: {
    title: '一个离群点能改变整条回归线吗？',
    prompt:
      '上下拖动橙点 A。虚线只用前五点，实线用全部六点。把 A 的高度从 7 调到 0，再调到 −4，观察 r。选一个 x，菱形标出预测值，残差是实际值减预测值。相关不代表因果。',
    dial: { label: '点 A 的高度', min: -4, max: 9, step: 0.5, start: 2 },
    second: { label: '查看残差的 x', min: 1, max: 6, step: 1, start: 6 },
    drag: {
      axis: 'y',
      value: (_, y) => (117 - y) / 10,
      second: { hit: (_, y) => y >= 168, value: x => (x - 43) / 49 },
    },
    plot: regressionPlot,
    steps: regressionSteps,
  },
  eventTree: {
    title: '摸到了蓝球，它来自甲袋的概率是多少？',
    prompt:
      '先选甲袋或乙袋，再从袋中随机摸一球。乙袋的蓝球占 25%。拖动底部橙点改变选甲袋的概率，比较甲袋里蓝球的比例和摸到蓝球后来自甲袋的概率。',
    dial: { label: '选甲袋的概率', min: 0, max: 100, step: 5, start: 25, unit: '%' },
    second: { label: '甲袋蓝球占比', min: 0, max: 100, step: 5, start: 75, unit: '%' },
    drag: { axis: 'x', value: x => (x - 24) / 1.02 },
    plot: treePlot,
    steps: treeSteps,
  },
  histogram: {
    title: '等高的柱子，人数一样吗？',
    prompt:
      '共 100 人，第一组固定 20 人。上下拖动橙色柱顶，在后两组之间调配人数。纵轴是频率除以组距，面积才是频率。试试让两根等高的柱子表示不同的人数。',
    dial: { label: '第二组人数', min: 0, max: 80, step: 1, start: 40, unit: '人' },
    drag: { axis: 'y', value: (_, y) => (164 - y) / 1.7 },
    plot(middle) {
      const groups = [20, middle, 80 - middle]
      const edges = [0, 2, 6, 10]
      return [
        <>
          {[0, 0.1, 0.2].map(tick => (
            <g key={tick}>
              <path d={'M58 ' + (164 - tick * 680) + 'H378'} stroke={ink} opacity={0.22} />
              <Label x={43} y={169 - tick * 680} anchor="end" text={tick} />
            </g>
          ))}
          {groups.map((people, i) => {
            const width = edges[i + 1] - edges[i]
            const x = 58 + 32 * edges[i]
            const height = (680 * people) / (100 * width)
            const tone = i === 1 ? hot : trace
            return (
              <g key={i}>
                <rect
                  x={x}
                  y={164 - height}
                  width={32 * width}
                  height={height}
                  fill={tone}
                  fillOpacity={0.2}
                  stroke={tone}
                  strokeWidth={1.8}
                />
                <Label x={x + width * 16} y={156 - height} text={people + '%'} color={tone} />
              </g>
            )
          })}
          <path d="M58 15V164H380" stroke={ink} strokeWidth={1.5} />
          {edges.map(edge => (
            <Label key={edge} x={58 + 32 * edge} y={186} text={edge} />
          ))}
        </>,
        [
          '第二组 [2, 6)',
          '高度 ' + fmt(middle / 400, 4),
          '面积 ' + fmt(middle / 100) + ' = ' + middle + '%',
          '总面积 1',
        ],
      ]
    },
  },
  percentile: {
    title: '恰好落在两项之间，取哪一个？',
    prompt:
      '拖动标尺，比较 59%、60%、61%。这五个数据已经排好序。位置 i = 5 × p / 100，若 i 是整数就取第 i 和第 i + 1 项的平均数，否则向上取整定位。',
    dial: { label: '百分比 p', min: 1, max: 99, step: 1, start: 60, unit: '%' },
    drag: { axis: 'x', value: x => (x - 20) / 3.6 },
    plot(p) {
      const position = (sorted.length * p) / 100
      const left = Math.ceil(position) - 1
      const right = Math.floor(position)
      const value = (sorted[left] + sorted[right]) / 2
      const pointer = 20 + 3.6 * p
      return [
        <>
          {sorted.map((v, i) => {
            const x = 56 + 72 * i
            const active = i === left || i === right
            const color = active ? hot : trace
            return (
              <g key={v}>
                <Label x={x} y={28} text={'第 ' + (i + 1) + ' 项'} />
                <rect
                  x={x - 28}
                  y={43}
                  width={56}
                  height={48}
                  rx={10}
                  fill={color}
                  fillOpacity={active ? 0.17 : 0.06}
                  stroke={color}
                  strokeWidth={active ? 2.5 : 1}
                />
                <text x={x} y={74} fill={color} fontSize={21} fontWeight={600} textAnchor="middle">
                  {v}
                </text>
                {active && (
                  <path d={'M' + x + ' 96L' + pointer + ' 133'} stroke={hot} strokeWidth={2} />
                )}
              </g>
            )
          })}
          <path d="M20 136H380" stroke={ink} strokeWidth={1.5} />
          {[0, 20, 40, 60, 80, 100].map(edge => (
            <g key={edge}>
              <path d={'M' + (20 + edge * 3.6) + ' 136v8'} stroke={ink} />
              <Label x={edge === 100 ? 375 : 20 + edge * 3.6} y={166} text={edge + '%'} />
            </g>
          ))}
          <Dot x={pointer} y={136} />
        </>,
        [
          'i = ' + fmt(position),
          left === right
            ? '取第 ' + (left + 1) + ' 项'
            : '(' + sorted[left] + ' + ' + sorted[right] + ') ÷ 2',
          '第 ' + p + ' 百分位数 = ' + value,
        ],
      ]
    },
  },
  trialFrequency: {
    title: '再抛一次，就更接近一半吗？',
    prompt:
      '拖动橙点，回放同一组模拟抛硬币记录。横轴是次数，纵轴是正面频率。虚线标出公平硬币正面朝上的概率，找一段频率暂时偏离虚线的过程。',
    dial: { label: '抛掷次数 n', min: 1, max: trials.length, step: 1, start: 40 },
    drag: { axis: 'x', value: x => 1 + (x - 48) / trialStep },
    plot(n) {
      const current = trials[n - 1]
      const x = trialX(n - 1)
      const y = trialY(current.frequency)
      return [
        <>
          <path d="M48 20V162H380" stroke={ink} strokeWidth={1.5} />
          <path d="M48 96H375" stroke={hot} strokeDasharray="6 5" strokeWidth={1.8} />
          {[0, 0.5, 1].map(rate => (
            <Label key={rate} x={28} y={trialY(rate) + 5} text={rate} />
          ))}
          {[1, 25, 50, 75, 100].map(tick => (
            <Label key={tick} x={trialX(tick - 1)} y={186} text={tick} />
          ))}
          <polyline
            points={trials
              .slice(0, n)
              .map((item, i) => trialX(i) + ',' + trialY(item.frequency))
              .join(' ')}
            stroke={trace}
            strokeWidth={2.3}
          />
          <path d={'M' + x + ' ' + y + 'V162'} stroke={ink} opacity={0.4} strokeDasharray="4 4" />
          <Dot x={x} y={y} />
        </>,
        [
          '正面 ' + current.heads + ' 次',
          '频率 ' + current.heads + '/' + n + ' ≈ ' + fmt(current.frequency, 3),
          '与 0.5 相差约 ' + fmt(Math.abs(current.frequency - 0.5), 3),
        ],
      ]
    },
  },
} satisfies Record<string, Experiment>
