import { Axes, Dot, Label, angle, curve, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

const piece = (x: number) => (x < 0 ? -x : x * x + 1)
const waveX = (degrees: number) => 200 + degrees * 0.95
const wave = (phase: number) =>
  curve(-180, 180, x => [waveX(x), 108 - 51 * Math.sin(angle(2 * x + phase))])
const referenceWave = wave(0)

const powerX = (x: number) => 30 + 150 * x
const powerY = (y: number) => 170 - 37 * y
const powers = [
  { label: 'x²', color: trace, f: (x: number) => x * x, start: 0, dash: undefined },
  { label: '√x', color: hot, f: Math.sqrt, start: 0, dash: '6 3' },
  { label: '1/x', color: ink, f: (x: number) => 1 / x, start: 0.25, dash: '2 4' },
].map(p => ({
  ...p,
  path: curve(p.start, 2, x => [powerX(x), powerY(p.f(x))]),
}))

export const functions = {
  powerOrder: {
    title: '跨过 1，三个幂的大小怎样变化？',
    prompt:
      '沿横轴移动正数 x，比较平方、平方根和倒数的高度。先试 0.5，再试 1 和 2。这里固定同一个正底数，只有底数大于 1 时，指数越大幂才越大。',
    dial: { label: '正底数 x', min: 0.5, max: 2, step: 0.05, start: 0.75 },
    drag: { axis: 'x', value: x => (x - 30) / 150 },
    plot(x) {
      return [
        <>
          <path d="M30 12V170H380" stroke={ink} strokeWidth={1.5} />
          <path d="M30 133H330 M180 170V22" stroke={ink} opacity={0.32} strokeDasharray="5 5" />
          {[1, 2, 3, 4].map(y => (
            <Label key={y} x={14} y={powerY(y) + 5} text={y} />
          ))}
          {[0, 0.5, 1, 1.5, 2].map(v => (
            <Label key={v} x={powerX(v)} y={189} text={v} />
          ))}
          <Label x={382} y={188} text="x" />
          {powers.map(p => (
            <g key={p.label}>
              <polyline
                points={p.path}
                stroke={p.color}
                strokeWidth={2.6}
                strokeDasharray={p.dash}
              />
              <Label x={349} anchor="start" y={powerY(p.f(2)) + 5} text={p.label} color={p.color} />
            </g>
          ))}
          <path d={'M' + powerX(x) + ' 15V170'} stroke={hot} strokeWidth={1.4} opacity={0.75} />
          {powers.map(p => (
            <Dot key={p.label} x={powerX(x)} y={powerY(p.f(x))} color={p.color} />
          ))}
        </>,
        [
          x < 1 ? 'x² < √x < 1 < 1/x' : x > 1 ? '1/x < 1 < √x < x²' : 'x² = √x = 1/x = 1',
          ...powers.map(p => p.label + ' ≈ ' + fmt(p.f(x), 3)),
        ],
      ]
    },
    steps(x) {
      return [
        '把三个幂的指数分别写成 2、1/2 和 −1。按指数从小到大排列，−1 < 1/2 < 2。',
        x === 1
          ? '底数为 1，三个点都落在 (1, 1)。'
          : x < 1
            ? '底数 ' + x + ' 在 0 与 1 之间，指数增加时，幂反而减小。'
            : '底数 ' + x + ' 大于 1，指数增加时，幂也增大。',
        '分别计算，平方为 ' +
          fmt(x * x, 4) +
          '，平方根约为 ' +
          fmt(Math.sqrt(x), 3) +
          '，倒数约为 ' +
          fmt(1 / x, 3) +
          '。图中只比较正数，0 没有倒数。',
      ]
    },
  },
  piecewiseChain: {
    title: '分段求值，再送进下一层',
    prompt:
      '沿横轴移动 x。f 在 0 处取实心点。先算 f(f(x))，再把其中一个 f 换成 g(x) = √x。哪种顺序要求输入非负？',
    dial: { label: '输入 x', min: -3, max: 3, step: 0.1, start: -2 },
    drag: { axis: 'x', value: x => (x - 200) / 55 },
    plot(x) {
      const inner = piece(x)
      const px = 200 + 55 * x,
        py = 165 - 14 * inner
      return [
        <>
          <Axes x={200} y={165} />
          <path d="M35 123L195 163.73" stroke={trace} strokeWidth={2.6} />
          <circle cx={200} cy={165} r={5.2} stroke={trace} strokeWidth={2} />
          <polyline
            points={curve(0, 3, t => [200 + 55 * t, 165 - 14 * piece(t)])}
            stroke={trace}
            strokeWidth={2.6}
          />
          <circle cx={200} cy={151} r={4.5} fill={trace} />
          <path d={`M${px} 165V${py}H200`} stroke={hot} strokeWidth={1.6} strokeDasharray="4 4" />
          <Dot x={px} y={py} />
          <Label x={92} y={43} text="x < 0" color={x < 0 ? hot : ink} />
          <Label x={92} y={65} text="f(x) = −x" color={x < 0 ? hot : ink} />
          <Label x={266} y={43} text="x ≥ 0" color={x >= 0 ? hot : ink} />
          <Label x={266} y={65} text="f(x) = x² + 1" color={x >= 0 ? hot : ink} />
          <Label x={px} y={187} color={hot} text={x} />
        </>,
        [
          `f(x) = ${fmt(inner)}`,
          `f(f(x)) = ${fmt(piece(inner), 4)}`,
          `g(f(x)) ≈ ${fmt(Math.sqrt(inner), 3)}`,
          x < 0 ? 'f(g(x)) 无实数值' : `f(g(x)) = ${fmt(x + 1)}`,
        ],
      ]
    },
  },
  additiveSteps: {
    title: '用相反的步数抵消',
    prompt:
      '设 f 满足加法关系且 f(1) = 2。每走一步都加上同一个值。调到 y = −x，观察两段相加后落在哪里。这里只标整数点。',
    dial: { label: '第一段 x', min: -4, max: 4, step: 1, start: 3 },
    second: { label: '第二段 y', min: -4, max: 4, step: 1, start: -3 },
    plot(x, y) {
      const end = x + y
      const pos = (t: number) => 200 + 21 * t
      return [
        <>
          <Label x={200} y={21} text="f(x + y) = f(x) + f(y)" />
          <path d="M200 32V167" stroke={ink} opacity={0.3} strokeDasharray="3 4" />
          {[x, y].map((delta, i) => {
            const start = i ? x : 0
            const sign = Math.sign(delta)
            const row = 64 + 51 * i
            const color = i ? hot : trace
            const to = pos(start + delta)
            return (
              <g key={i}>
                <Label
                  x={200}
                  y={row - 12}
                  color={color}
                  text={(i ? 'f(y)' : 'f(x)') + ' = ' + 2 * delta}
                />
                {Array.from({ length: Math.abs(delta) }, (_, j) => {
                  const from = pos(start + j * sign)
                  return (
                    <path
                      key={j}
                      d={`M${from} ${row}h${sign * 19}m${-sign * 5} -4l${sign * 5} 4 ${-sign * 5} 4`}
                      stroke={color}
                      strokeWidth={2.5}
                    />
                  )
                })}
                <Dot x={to} y={row} color={color} />
                <path
                  d={`M${to} ${row + 8}V${i ? 155 : 115}`}
                  stroke={color}
                  strokeDasharray="3 4"
                  strokeWidth={1.6}
                />
              </g>
            )
          })}
          <path d="M22 155H378" stroke={ink} opacity={0.5} />
          {Array.from({ length: 17 }, (_, i) => i - 8).map(t => (
            <g key={t}>
              <path d={`M${pos(t)} 151v8`} stroke={ink} opacity={0.6} />
              {t % 2 === 0 && <Label x={pos(t)} y={183} text={2 * t} />}
            </g>
          ))}
          <Dot x={pos(end)} y={155} color={ink} />
        </>,
        [
          `x + y = ${end}`,
          `f(x + y) = ${2 * end}`,
          end === 0 ? 'f(x) + f(−x) = f(0) = 0' : '每步对应 2 个单位',
        ],
      ]
    },
  },
  doubleAngle: {
    title: '角变成两倍，正弦也翻倍吗？',
    prompt: '拖动绿点改变 α，橘点转过 2α。比较右边两根柱子，尝试让 sin 2α 为负而 sin²α 仍为正。',
    dial: { label: '角 α', min: 0, max: 360, step: 1, start: 120, unit: '°' },
    drag: {
      axis: 'xy',
      value: (x, y) => ((Math.atan2(100 - y, x - 103) * 180) / Math.PI + 360) % 360,
    },
    plot(degrees) {
      const t = angle(degrees)
      const sin = Math.sin(t),
        cos = Math.cos(t)
      const double = 2 * sin * cos
      return [
        <>
          <circle cx={103} cy={100} r={76} stroke={ink} strokeWidth={1.5} opacity={0.6} />
          <path d="M12 100H194M103 11V189M213 100H385" stroke={ink} opacity={0.3} />
          {[t, 2 * t].map((a, i) => {
            const x = 103 + 76 * Math.cos(a),
              y = 100 - 76 * Math.sin(a)
            const color = i ? hot : trace
            return (
              <g key={i}>
                <path d={`M103 100L${x} ${y}`} stroke={color} strokeWidth={2.6} />
                <path d={`M${x} ${y}H103`} stroke={color} strokeWidth={1.5} strokeDasharray="3 4" />
                <Dot x={x} y={y} color={color} />
              </g>
            )
          })}
          {[double, sin * sin].map((v, i) => {
            const x = 254 + i * 92
            const color = i ? trace : hot
            return (
              <g key={i}>
                <Label x={x} y={22} text={i ? 'sin²α' : 'sin 2α'} color={color} />
                <rect
                  x={x - 17}
                  y={100 - 60 * Math.max(v, 0)}
                  width={34}
                  height={Math.abs(v) * 60}
                  fill={color}
                  fillOpacity={0.65}
                  rx={3}
                />
                <Label x={x} y={186} text={fmt(v, 3)} color={color} />
              </g>
            )
          })}
        </>,
        [
          `2α = ${2 * degrees}°`,
          `sin 2α = 2sin α cos α ≈ ${fmt(double, 3)}`,
          `cos 2α ≈ ${fmt(1 - 2 * sin * sin, 3)}`,
          `sin²α ≈ ${fmt(sin * sin, 3)}`,
        ],
      ]
    },
  },
  phaseShift: {
    title: '追踪同一个波峰',
    prompt:
      '虚线是 sin(2x)，实线是 sin(2x + φ)。拖动实线波峰，比较相位和水平位移。φ = 60° 时，波峰向哪边移动多少度？',
    dial: { label: '相位 φ', min: -180, max: 180, step: 2, start: 60, unit: '°' },
    drag: { axis: 'x', value: x => 2 * (45 - (x - 200) / 0.95) },
    plot(phase) {
      const shift = -phase / 2
      const start = waveX(45),
        target = waveX(45 + shift)
      return [
        <>
          <path d="M16 108H386M200 45V177" stroke={ink} opacity={0.32} />
          <polyline
            points={referenceWave}
            stroke={ink}
            strokeWidth={1.8}
            strokeDasharray="5 5"
            opacity={0.6}
          />
          <polyline points={wave(phase)} stroke={trace} strokeWidth={2.6} />
          {[-180, -90, 0, 90, 180].map(t => (
            <Label key={t} x={waveX(t)} y={191} text={t + '°'} />
          ))}
          <path
            d={`M${start} 57V33H${target}V57`}
            stroke={hot}
            strokeWidth={1.8}
            strokeDasharray="4 3"
          />
          <Dot x={start} y={57} color={ink} />
          <Dot x={target} y={57} />
          <Label
            x={200}
            y={21}
            color={hot}
            text={phase === 0 ? '波峰重合' : `向${phase > 0 ? '左' : '右'}移 ${Math.abs(shift)}°`}
          />
        </>,
        [`φ = ${phase}°`, `位移 −φ/2 = ${shift}°`, `波峰横坐标 ${45 + shift}°`],
      ]
    },
  },
} satisfies Record<string, Experiment>
