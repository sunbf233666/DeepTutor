import { Axes, Dot, Label, angle, curve, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

const cubic = (x: number) => x ** 3 - 3 * x
const cubicPath = curve(-2.08, 2.08, x => [200 + 79 * x, 100 - 34 * cubic(x)])
const quadraticPath = curve(-3.2, 3.2, x => [200 + 52 * x, 102 - 15 * (x * x - 4)])
const exponentialPath = curve(-2, 2.5, x => [156 + 24 * x, 144 - 24 * 2 ** x])
const logarithmPath = curve(-2, 2.5, x => [156 + 24 * 2 ** x, 144 - 24 * x])
const sinePath = curve(0, 720, t => [154 + 0.32 * t, 100 - 55 * Math.sin(angle(t))])
const branch = (y: number) => 3 * Math.hypot(1, y / 4)
const branches = [-1, 1].map(side =>
  curve(-6.5, 6.5, y => [200 + side * 14 * branch(y), 100 - y * 14])
)
const parabolaPath = curve(-7.5, 7.5, y => [168 + (12 * y * y) / 8, 100 - 12 * y])

export const curves = {
  ellipse: {
    title: '一根绳子画出椭圆',
    prompt:
      '拖动 P 或播放一圈，观察两段绳长。保持 a = 5，拖动焦点 F₁ 或 F₂，椭圆的宽窄和离心率怎样变化？',
    dial: { label: '参数角 t', min: 0, max: 360, step: 1, start: 55, unit: '°' },
    second: { label: '半焦距 c', min: 0.5, max: 4.9, step: 0.1, start: 3 },
    drag: {
      axis: 'xy',
      value: (x, y, c) => {
        // Undo the unequal semiaxes before recovering the eccentric anomaly.
        const rad = Math.atan2((100 - y) / Math.sqrt(25 - c * c), (x - 200) / 5)
        return ((rad * 180) / Math.PI + 360) % 360
      },
      second: {
        hit: (x, y, c) => Math.hypot(Math.abs(x - 200) - 18 * c, y - 100) < 9,
        value: x => Math.abs(x - 200) / 18,
      },
    },
    plot(t, c) {
      const b = Math.sqrt(25 - c * c)
      const x = 5 * Math.cos(angle(t))
      const y = b * Math.sin(angle(t))
      const left = 200 - 18 * c
      const right = 200 + 18 * c
      const px = 200 + 18 * x
      const py = 100 - 18 * y
      const d1 = Math.hypot(x + c, y)
      const d2 = Math.hypot(x - c, y)
      return [
        <>
          <Axes />
          <ellipse
            cx={200}
            cy={100}
            rx={90}
            ry={18 * b}
            fill={trace}
            fillOpacity={0.055}
            stroke={trace}
            strokeWidth={2.5}
          />
          <path d={`M${left} 100L${px} ${py}L${right} 100`} stroke={hot} strokeWidth={2.2} />
          <Dot x={left} y={100} color={ink} />
          <Dot x={right} y={100} color={ink} />
          <Label x={left - 3} y={py <= 100 ? 119 : 89} text="F₁" />
          <Label x={right + 3} y={py <= 100 ? 119 : 89} text="F₂" />
          <Dot x={px} y={py} />
          <Label
            x={px + (px < 200 ? -14 : 14)}
            y={Math.max(15, Math.min(192, py + (py <= 100 ? -7 : 17)))}
            text="P"
            color={hot}
          />
          <Label x={53} y={60} text="PF₁" color={hot} />
          <Label x={53} y={81} text={fmt(d1)} />
          <Label x={347} y={60} text="PF₂" color={hot} />
          <Label x={347} y={81} text={fmt(d2)} />
        </>,
        [`距离和 = ${fmt(d1 + d2)}`, `b ≈ ${fmt(b)}`, `e = ${fmt(c / 5)}`],
      ]
    },
  },
  hyperbola: {
    title: '双曲线上的距离差',
    prompt: '沿右支移动 P。比较 P 到两焦点的距离，再观察曲线靠近虚线的趋势。',
    dial: { label: '纵坐标 y', min: -6, max: 6, step: 0.1, start: 4 },
    drag: { axis: 'y', value: (_, y) => (100 - y) / 14 },
    plot(y) {
      const x = branch(y)
      const px = 200 + 14 * x
      const py = 100 - 14 * y
      const left = Math.hypot(x + 5, y)
      const right = Math.hypot(x - 5, y)
      return [
        <>
          <Axes />
          <path d="M125 0L275 200M125 200L275 0" stroke={ink} strokeDasharray="5 4" opacity={0.6} />
          {branches.map(d => (
            <polyline key={d} points={d} stroke={trace} strokeWidth={2.5} />
          ))}
          <path d={`M130 100L${px} ${py}L270 100`} stroke={hot} strokeWidth={2} />
          <Dot x={130} y={100} color={ink} />
          <Dot x={270} y={100} color={ink} />
          <Label x={116} y={121} text="F₁" />
          <Label x={285} y={121} text="F₂" />
          <Dot x={px} y={py} />
          <Label x={px + 15} y={py + 4} text="P" color={hot} />
          <Label x={55} y={70} text={`PF₁ ≈ ${fmt(left)}`} />
          <Label x={345} y={70} text={`PF₂ ≈ ${fmt(right)}`} />
        </>,
        ['x²/9 − y²/16 = 1', `距离差 = ${fmt(left - right)}`],
      ]
    },
  },
  parabola: {
    title: '焦点和准线离 P 一样远吗？',
    prompt: '虚线是准线，D 是垂足。移动 P，比较线段 PD 与 PF 的长度。试着找到离焦点最近的位置。',
    dial: { label: '纵坐标 y', min: -7, max: 7, step: 0.1, start: 4 },
    drag: { axis: 'y', value: (_, y) => (100 - y) / 12 },
    plot(y) {
      const x = (y * y) / 8
      const px = 168 + x * 12
      const py = 100 - y * 12
      return [
        <>
          <Axes x={168} />
          <path d="M144 7V193" stroke={ink} strokeDasharray="5 4" strokeWidth={1.5} />
          <Label x={84} y={79} text="x = −2" />
          <polyline points={parabolaPath} stroke={trace} strokeWidth={2.5} />
          <path d={`M144 ${py}H${px}L192 100`} stroke={hot} strokeWidth={2.5} />
          <Dot x={144} y={py} color={ink} />
          <Label x={128} y={py + 4} text="D" />
          <Dot x={192} y={100} color={ink} />
          <Label x={208} y={py <= 100 ? 119 : 91} text="F" />
          <Dot x={px} y={py} />
          <Label x={px + 16} y={py + 4} text="P" color={hot} />
          <Label x={315} y={49} text="y² = 8x" color={trace} />
        </>,
        [`x ≈ ${fmt(x)}`, `PD ≈ ${fmt(x + 2)}`, `PF ≈ ${fmt(Math.hypot(x - 2, y))}`],
      ]
    },
  },
  tangent: {
    title: '沿曲线滑动切线',
    prompt: '左右拖动切点，将 x 移到 −1 和 1，看看切线何时变平。经过这两点时，导数如何变号？',
    dial: { label: '切点 x', min: -2, max: 2, step: 0.02, start: 1.4 },
    drag: { axis: 'x', value: x => (x - 200) / 79 },
    plot(x) {
      const slope = 3 * (x * x - 1)
      const px = 200 + 79 * x
      const py = 100 - 34 * cubic(x)
      const trend = x === -1 ? '极大值点' : x === 1 ? '极小值点' : slope > 0 ? '递增' : '递减'
      return [
        <>
          <Axes />
          <path
            d="M121 100V32H200M279 100V168H200"
            stroke={ink}
            strokeDasharray="4 5"
            opacity={0.35}
          />
          <Label x={121} y={117} text="−1" />
          <Label x={279} y={92} text="1" />
          <Label x={215} y={36} text="2" />
          <Label x={180} y={173} text="−2" />
          <polyline points={cubicPath} stroke={trace} strokeWidth={2.7} />
          <path
            d={`M${px - 158} ${py + 68 * slope}L${px + 158} ${py - 68 * slope}`}
            stroke={hot}
            strokeWidth={2.25}
          />
          <Dot x={px} y={py} />
        </>,
        ['f(x) = x³ − 3x', `f′(x) ≈ ${fmt(slope)}`, trend],
      ]
    },
  },
  quadratic: {
    title: '找到抛物线与横轴的交点',
    prompt: '移动橙色点，同时观察关于 y 轴对称的另一个点。在哪段区间函数值小于 0？',
    dial: { label: '横坐标 x', min: -3, max: 3, step: 0.05, start: 1.5 },
    drag: { axis: 'x', value: x => (x - 200) / 52 },
    plot(x) {
      const y = x * x - 4
      const px = 200 + 52 * x
      const py = 102 - 15 * y
      return [
        <>
          <Axes y={102} />
          <polyline points={quadraticPath} stroke={trace} strokeWidth={2.6} />
          <path
            d={`M${400 - px} 102V${py}H${px}V102`}
            stroke={hot}
            strokeDasharray="4 4"
            strokeWidth={1.5}
          />
          <Label x={82} y={120} text="−2" />
          <Label x={318} y={120} text="2" />
          <Label x={200} y={184} text="(0, −4)" />
          <Dot x={400 - px} y={py} color={trace} />
          <Dot x={px} y={py} />
        </>,
        [
          'f(x) = x² − 4',
          `f(x) ≈ ${fmt(y)}`,
          y === 0 ? '零点' : y > 0 ? '在横轴上方' : '在横轴下方',
        ],
      ]
    },
  },
  exponential: {
    title: '指数与对数是怎样对应的？',
    prompt: '将点的横、纵坐标交换。观察两点连线与虚线 y = x 的关系，在 x = 0 时比较两点的位置。',
    dial: { label: '指数 x', min: -2, max: 2.5, step: 0.05, start: 2 },
    plot(x) {
      const y = 2 ** x
      const px = 156 + 24 * x
      const py = 144 - 24 * y
      return [
        <>
          <Axes x={156} y={144} />
          <path d="M100 200L300 0" stroke={ink} strokeDasharray="5 4" opacity={0.5} />
          <polyline points={exponentialPath} stroke={trace} strokeWidth={2.6} />
          <polyline points={logarithmPath} stroke={hot} strokeWidth={2.6} />
          <path d={`M${px} ${py}L${300 - py} ${300 - px}`} stroke={ink} strokeDasharray="4 4" />
          <Dot x={px} y={py} color={trace} />
          <Dot x={300 - py} y={300 - px} />
          <Label x={111} y={50} text="y = 2ˣ" color={trace} />
          <Label x={330} y={97} text="y = log₂x" color={hot} />
        </>,
        [`指数 (${x}, ${fmt(y)})`, `对数 (${fmt(y)}, ${x})`],
      ]
    },
  },
  sine: {
    title: '从单位圆画出正弦波',
    prompt: '将角度转过两圈。动点的高度就是正弦值，横坐标是余弦值。留意 90° 与 270° 处的正切。',
    dial: { label: '转角 θ', min: 0, max: 720, step: 1, start: 45, unit: '°' },
    drag: {
      axis: 'x',
      value: (x, y) =>
        x >= 145 ? (x - 154) / 0.32 : ((Math.atan2(100 - y, x - 76) * 180) / Math.PI + 360) % 360,
    },
    plot(t) {
      const [x, y] = [Math.cos(angle(t)), Math.sin(angle(t))]
      const px = 76 + 55 * x
      const py = 100 - 55 * y
      const qx = 154 + 0.32 * t
      return [
        <>
          <path d="M10 100H140M76 32V168M154 100H387M154 33V167" stroke={ink} opacity={0.45} />
          <circle cx={76} cy={100} r={55} stroke={trace} strokeWidth={2} />
          <polyline points={sinePath} stroke={trace} strokeWidth={2.25} />
          <path d={`M76 100L${px} ${py}H${qx}`} stroke={hot} strokeDasharray="4 4" />
          <path d={`M76 100L${px} ${py}V100M${qx} 100V${py}`} stroke={hot} strokeWidth={2} />
          <Dot x={px} y={py} />
          <Dot x={qx} y={py} />
          <Label x={154} y={183} text="0°" />
          <Label x={269} y={183} text="360°" />
          <Label x={378} y={183} text="720°" />
        </>,
        [
          `sin θ ≈ ${fmt(y)}`,
          `cos θ ≈ ${fmt(x)}`,
          t % 180 === 90 ? 'tan θ 无定义' : `tan θ ≈ ${fmt(y / x)}`,
        ],
      ]
    },
  },
} satisfies Record<string, Experiment>
