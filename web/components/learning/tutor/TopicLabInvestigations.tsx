import { Axes, Dot, Label, angle, curve, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

const logs = curve(0.15, 2.65, x => [54 + 120 * x, 77 - 51 * Math.log(x)])
const order = ['甲', '乙', '丙', '丁', '戊']

export const investigations = {
  elevation: {
    title: '沿侧面观察线与平面的夹角',
    prompt:
      '从侧面看，水平边在平面内，竖线沿法向量 n。保持 OP = 5，转动 OP，比较线面角与 OP 和 n 的夹角。',
    dial: { label: '线面角 θ', min: 0, max: 90, step: 1, start: 38, unit: '°' },
    drag: {
      axis: 'xy',
      value: (x, y) => (Math.atan2(Math.max(0, 157 - y), Math.max(0, x - 119)) * 180) / Math.PI,
    },
    plot(t) {
      const s = Math.sin(angle(t)),
        c = Math.cos(angle(t))
      const x = 119 + 125 * c
      const y = 157 - 125 * s
      return [
        <>
          <path d="M43 157 H354 L326 181 H15Z" fill={trace} fillOpacity={0.13} />
          <path d="M43 157H354M119 157V18l-4 6m4 -6l4 6" stroke={trace} strokeWidth={2} />
          <path d={`M${x} ${y}V157`} stroke={ink} strokeWidth={2} strokeDasharray="4 4" />
          <path d={`M119 157L${x} ${y}`} stroke={hot} strokeWidth={2.7} />
          {t > 0 && (
            <path
              d={`M149 157A30 30 0 0 0 ${119 + 30 * c} ${157 - 30 * s}`}
              stroke={hot}
              strokeWidth={2}
            />
          )}
          <Dot x={x} y={y} />
          <Label x={x + 14} y={y - 6} text="P" color={hot} />
          <Label x={105} y={23} text="n" color={trace} />
          <Label x={106} y={174} text="O" />
          <Label x={314} y={175} text="平面 α" color={trace} />
        </>,
        [`到平面距离 ≈ ${fmt(5 * s)}`, `射影长 ≈ ${fmt(5 * c)}`, `与 n 夹角 ${90 - t}°`],
      ]
    },
  },
  distance: {
    title: '从两点作出直角三角形',
    prompt: '左右拖动 B。固定 A(−2, −1)，用坐标差看向量 AB 的方向，用勾股定理算它的长度。',
    dial: { label: 'B 的横坐标', min: -5, max: 5, step: 0.1, start: 1 },
    second: { label: 'B 的纵坐标', min: -3, max: 3, step: 0.1, start: 3 },
    drag: { axis: 'x', value: x => (x - 200) / 25 },
    plot(x, y) {
      const px = 200 + 25 * x,
        py = 100 - 25 * y
      const d = Math.hypot(x + 2, y + 1)
      return [
        <>
          <Axes />
          <path
            d={`M150 125H${px}V${py}Z`}
            fill={trace}
            fillOpacity={0.08}
            stroke={trace}
            strokeDasharray="4 4"
            strokeWidth={2}
          />
          <path d={`M150 125L${px} ${py}`} stroke={hot} strokeWidth={2.5} />
          <Dot x={150} y={125} color={ink} />
          <Dot x={px} y={py} />
          <Label x={x >= -2 ? 137 : 163} y={140} text="A" />
          <Label x={px + (x >= -2 ? 14 : -14)} y={py - 7} text="B" color={hot} />
        </>,
        [`Δx = ${fmt(x + 2)}`, `Δy = ${fmt(y + 1)}`, `距离 ≈ ${fmt(d)}`],
      ]
    },
  },
  tangentBound: {
    title: '曲线能越过它在 1 处的切线吗？',
    prompt:
      '橘线是 y = x − 1，绿线是 y = ln x。左右拖动，观察同一横坐标下的高度差。怎样用导数说明这个差始终非负？',
    dial: { label: '横坐标 x', min: 0.2, max: 2.4, step: 0.01, start: 2 },
    drag: { axis: 'x', value: x => (x - 54) / 120 },
    plot(x) {
      const px = 54 + 120 * x
      const py = 77 - 51 * Math.log(x)
      const y = 77 - 51 * (x - 1)
      return [
        <>
          <Axes x={54} y={77} />
          <polyline points={logs} stroke={trace} strokeWidth={2.5} />
          <path d="M54 128L354 0.5" stroke={hot} strokeWidth={2.3} />
          <path d={`M${px} ${y}V${py}`} stroke={ink} strokeWidth={1.9} strokeDasharray="3 3" />
          <Dot x={px} y={y} />
          <Dot x={px} y={py} color={trace} />
          <Label x={174} y={98} text="1" />
          <Label x={346} y={58} text="ln x" color={trace} />
          <Label x={254} y={22} text="x − 1" color={hot} />
        </>,
        [
          `差值 ≈ ${fmt(x - 1 - Math.log(x), 5)}`,
          `差值的导数 ≈ ${fmt(1 - 1 / x, 3)}`,
          x === 1 ? '达到最小值' : x < 1 ? '差值递减' : '差值递增',
        ],
      ]
    },
  },
  recurrence: {
    title: '把递推式移成等比数列',
    prompt:
      'a₁ = 2，aₙ₊₁ = 2aₙ + 3。每个绿色的柱子加上橘色的 3，就得到新数列。相邻两项的比变成多少？',
    dial: { label: '项数 n', min: 1, max: 6, step: 1, start: 4 },
    plot(n) {
      const term = 5 * 2 ** (n - 1) - 3
      const scale = 121 / (term + 3)
      const gap = 366 / n
      return [
        <>
          <path d="M12 162H388" stroke={ink} opacity={0.35} />
          {Array.from({ length: n }, (_, i) => {
            const x = 17 + gap * (i + 0.5)
            const h = 5 * 2 ** i * scale
            return (
              <g key={i}>
                <rect x={x - 20} y={162 - h} width={40} height={3 * scale} fill={hot} />
                <rect
                  x={x - 20}
                  y={162 - h + 3 * scale}
                  width={40}
                  height={h - 3 * scale}
                  fill={trace}
                />
                <Label x={x} y={154 - h} text={5 * 2 ** i} />
                <Label x={x} y={184} text={i + 1} />
              </g>
            )
          })}
        </>,
        [`aₙ = ${term}`, `aₙ + 3 = ${term + 3}`, `2ⁿ⁻¹ = ${2 ** (n - 1)}`],
      ]
    },
  },
  telescope: {
    title: '每加一项，就抵消一个分数',
    prompt: '每一段长度都是 1/k − 1/(k+1)。从 1 往左逐段拼接，最后剩下的空白有多长？',
    dial: { label: '项数 n', min: 1, max: 8, step: 1, start: 3 },
    plot(n) {
      const left = 36 + 328 / (n + 1)
      return [
        <>
          <path d="M36 78H364V118H36Z" stroke={ink} opacity={0.35} />
          {Array.from({ length: n }, (_, i) => {
            const x = 36 + 328 / (i + 2)
            return (
              <rect
                key={i}
                x={x}
                y={78}
                width={328 / ((i + 1) * (i + 2))}
                height={40}
                fill={i === n - 1 ? hot : trace}
                fillOpacity={i % 2 === 0 ? 1 : 0.8}
              />
            )
          })}
          <path d={`M${left} 68V118`} stroke={ink} strokeDasharray="3 3" />
          <Label x={left} y={58} text={`1/${n + 1}`} />
          <Label x={36} y={141} text="0" />
          <Label x={364} y={141} text="1" />
          <Label x={200} y={141} text="1/2" />
        </>,
        [`第 ${n} 项 = 1/${n * (n + 1)}`, `前 ${n} 项和 = ${n}/${n + 1}`, `剩余 1/${n + 1}`],
      ]
    },
  },
  growth: {
    title: '指数增长能一直领先吗？',
    prompt:
      '绿线表示 2ⁿ，橘线表示 n + 1。移动 n 检查差值的正负，再比较相邻两个差值，试着证明对所有正整数都成立。',
    dial: { label: '项数 n', min: 1, max: 5, step: 1, start: 3 },
    drag: { axis: 'x', value: x => 1 + (x - 52) / 74 },
    plot(n) {
      const xs = [1, 2, 3, 4, 5]
      const position = (k: number) => 52 + 74 * (k - 1)
      const y = (v: number) => 170 - 4.5 * v
      const x = position(n)
      return [
        <>
          <path d="M30 170H372" stroke={ink} opacity={0.45} />
          <polyline
            points={xs.map(k => `${position(k)},${y(2 ** k)}`).join(' ')}
            stroke={trace}
            strokeWidth={2}
          />
          <polyline
            points={xs.map(k => `${position(k)},${y(k + 1)}`).join(' ')}
            stroke={hot}
            strokeWidth={2}
          />
          {xs.map(k => (
            <Label key={k} x={position(k)} y={190} text={k} />
          ))}
          <path
            d={`M${x} ${y(2 ** n)}V${y(n + 1)}`}
            stroke={ink}
            strokeDasharray="4 4"
            strokeWidth={1.6}
          />
          <Dot x={x} y={y(2 ** n)} color={trace} />
          <Dot x={x} y={y(n + 1)} />
          <Label x={74} y={55} text="2ⁿ" color={trace} />
          <Label x={74} y={76} text="n + 1" color={hot} />
        </>,
        [`2ⁿ = ${2 ** n}`, `n + 1 = ${n + 1}`, `差值 ${2 ** n - n - 1}`],
      ]
    },
  },
  arrangements: {
    title: '两个人有多少种分工？',
    prompt:
      '行选主持人，列选记录员，两人不能相同。沿行逐类累加，与分两步相乘比较。若交换职务算同一组，总数会变成多少？',
    dial: { label: '候选人数', min: 2, max: 5, step: 1, start: 4, unit: '人' },
    plot(n) {
      const participants = order.slice(0, n)
      const left = 200 - 16 * (n - 1)
      const top = 115 - 16 * (n - 1)
      return [
        <>
          {participants.map((label, i) => (
            <g key={label}>
              <Label x={left - 33} y={top + i * 32 + 4} text={label} />
              <Label x={left + i * 32} y={top - 25} text={label} />
              {participants.map((name, j) => (
                <g key={name}>
                  <rect
                    x={left + 32 * j - 14}
                    y={top + 32 * i - 14}
                    width={30}
                    height={28}
                    rx={5}
                    fill={i === j ? ink : i < j ? trace : hot}
                    fillOpacity={i === j ? 0.08 : 0.23}
                  />
                  <Label
                    x={left + 32 * j}
                    y={top + 32 * i + 5}
                    text={i === j ? '×' : label + name}
                  />
                </g>
              ))}
            </g>
          ))}
        </>,
        [`排列 ${n} × ${n - 1} = ${n * (n - 1)}`, `组合 ${(n * (n - 1)) / 2}`],
      ]
    },
  },
} satisfies Record<string, Experiment>
