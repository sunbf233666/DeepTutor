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

export const sampling = {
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
