import { Dot, Label, angle, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'
import { sampling } from './TopicLabSampling'

function Arrow({
  x,
  y,
  dx,
  dy,
  color,
}: {
  x: number
  y: number
  dx: number
  dy: number
  color: string
}) {
  if (!dx && !dy) return null
  const length = Math.hypot(dx, dy)
  return (
    <g
      transform={
        'translate(' + x + ' ' + y + ') rotate(' + (Math.atan2(dy, dx) * 180) / Math.PI + ')'
      }
    >
      <path d={'M0 0H' + length} stroke={color} strokeWidth={3} />
      <path d={'M' + length + ' 0l-7 -4v8Z'} fill={color} />
    </g>
  )
}

const degree = { min: 0, max: 90, step: 5, unit: '°' }
const height = { label: '高度 h', min: 0, max: 3, step: 0.25, start: 2 }

// A parallel projection: the x-axis is horizontal, y tilts away, z is vertical.
const plane = (
  <path
    d="M23 175H300L377 97H100Z"
    fill={trace}
    fillOpacity={0.1}
    stroke={trace}
    strokeWidth={1.4}
  />
)

function Projection({ x, name, heights }: { x: number; name: string; heights: number[] }) {
  return (
    <g transform={'translate(' + x + ' 0)'}>
      <Label x={0} y={26} text={name} />
      <path d="M-48 153H48" stroke={ink} strokeWidth={1.5} />
      {heights.map((h, i) => (
        <g key={i} transform={'translate(' + (i ? 0 : -26) + ' 0)'}>
          {Array.from({ length: h }, (_, j) => (
            <rect
              key={j}
              x={0}
              y={153 - 26 * (j + 1)}
              width={26}
              height={26}
              fill={trace}
              fillOpacity={0.2}
              stroke={trace}
              strokeWidth={1.5}
            />
          ))}
          <Label x={13} y={177} text={h} />
        </g>
      ))}
    </g>
  )
}

// Convert grid coordinates into the same 400×200 viewport used by all labs.
const gridX = (x: number) => 36 + 20 * x
const gridY = (y: number) => 170 - 20 * y
const gridPoint = (x: number, y: number) => gridX(x) + ',' + gridY(y)

export const space = {
  ...sampling,
  vectorBasis: {
    title: '沿两条斜交方向拼出一个向量',
    prompt:
      '取 e₁ = (1, 0)、e₂ = (1, 1)。先横走 λ 步，再斜走 μ 步。拖动橙色合向量的末端，观察哪个坐标随 λ 改变。把 μ 调成负数，再试一次。',
    dial: { label: '横向系数 λ', min: -3, max: 3, step: 0.5, start: 3 },
    second: { label: '斜向系数 μ', min: -3, max: 3, step: 0.5, start: 2 },
    drag: { axis: 'x', value: (x, _, mu) => (x - 200) / 25 - mu },
    plot(lambda, mu) {
      const a = 25 * lambda
      const b = 25 * mu
      return [
        <>
          <path d="M20 100H380M110 190L290 10" stroke={ink} opacity={0.38} strokeDasharray="5 5" />
          {[-3, -2, -1, 1, 2, 3].map(i => (
            <g key={i} fill={ink} opacity={0.5}>
              <circle cx={200 + 25 * i} cy={100} r={2.5} />
              <circle cx={200 + 25 * i} cy={100 - 25 * i} r={2.5} />
            </g>
          ))}
          <path
            d={'M200 100l' + b + ' ' + -b + 'h' + a + 'l' + -b + ' ' + b + 'Z'}
            fill={trace}
            fillOpacity={0.08}
            stroke={trace}
            strokeDasharray="4 4"
          />
          <Arrow x={200} y={100} dx={a} dy={0} color={trace} />
          <Arrow x={200 + a} y={100} dx={b} dy={-b} color={trace} />
          <Arrow x={200} y={100} dx={a + b} dy={-b} color={hot} />
          <Dot x={200} y={100} color={ink} />
        </>,
        [
          'λe₁ = (' + lambda + ', 0)',
          'μe₂ = (' + mu + ', ' + mu + ')',
          '合向量 (' + fmt(lambda + mu) + ', ' + mu + ')',
        ],
      ]
    },
  },
  spaceLines: {
    title: '图上相交，空间里也相交吗？',
    prompt:
      '绿线是 x 轴，橙线通过 (0, 0, h)，始终在水平面 z = h 内。上下拖动橙点，或把两线方向夹角调到 0°，比较它们的位置关系。',
    dial: height,
    second: { ...degree, label: '方向夹角', start: 65 },
    drag: { axis: 'y', value: (_, y) => (136 - y) / 26 },
    plot(h, degrees) {
      const y = 136 - h * 26
      const dy = 44 * Math.sin(angle(degrees))
      const dx = 90 * Math.cos(angle(degrees)) + (77 * dy) / 78
      const relation = h === 0 ? (degrees ? '相交' : '重合') : degrees ? '异面' : '平行'
      return [
        <>
          {plane}
          <path d="M35 136H365" stroke={trace} strokeWidth={3.5} />
          <path d={'M200 136V' + y} stroke={ink} strokeWidth={2} strokeDasharray="4 5" />
          <path
            d={'M' + (200 - dx) + ' ' + (y + dy) + 'L' + (200 + dx) + ' ' + (y - dy)}
            stroke={hot}
            strokeWidth={3}
          />
          <Dot x={200} y={136} color={trace} />
          <Dot x={200} y={y} />
          <Label x={53} y={120} text="x 轴" color={trace} />
          <Label x={48} y={32} text={'h = ' + h} color={hot} />
        </>,
        [degrees ? '方向不同' : '方向相同', h ? '两线高度不同' : '同过原点', '两线' + relation],
      ]
    },
  },
  linePlane: {
    title: '转动直线，看它与底面怎样相遇',
    prompt:
      '两条绿线在底面内相交。拖动橙线的右端，让它绕离底面高 h 的点转动。角度为 0° 时改变 h，观察平行和包含的区别。',
    dial: { ...degree, label: '线面角', start: 0 },
    second: { ...height, max: 2, start: 1 },
    drag: {
      axis: 'xy',
      value: (x, y, h) => {
        const side = x < 200 ? -1 : 1
        return (
          (Math.atan2(Math.max(0, side * (136 - h * 28 - y)), Math.abs(x - 200)) * 180) / Math.PI
        )
      },
    },
    plot(degrees, h) {
      const y = 136 - h * 28
      const c = Math.cos(angle(degrees))
      const s = Math.sin(angle(degrees))
      const before = Math.min(163 / c, s ? (191 - y) / s : 163)
      const after = Math.min(163 / c, s ? (y - 9) / s : 163)
      const crossing = degrees ? 200 - (h * 28 * c) / s : null
      const relation = degrees ? (degrees === 90 ? '垂直' : '斜交') : h ? '平行' : '直线在平面内'
      return [
        <>
          {plane}
          <path d="M45 136H355M161.5 175L238.5 97" stroke={trace} strokeWidth={2} />
          <path d={'M200 136V' + y} stroke={ink} strokeDasharray="3 4" />
          <path
            d={
              'M' +
              (200 - before * c) +
              ' ' +
              (y + before * s) +
              'L' +
              (200 + after * c) +
              ' ' +
              (y - after * s)
            }
            stroke={hot}
            strokeWidth={3}
          />
          {degrees === 90 && <path d="M200 123h13v13" stroke={hot} strokeWidth={2} />}
          <Dot x={200} y={y} />
          {crossing !== null && crossing >= 200 - before * c && (
            <Dot x={crossing} y={136} color={ink} />
          )}
          <Label x={57} y={32} text={'θ = ' + degrees + '°'} color={hot} />
        </>,
        [
          relation,
          degrees === 0
            ? h
              ? '没有公共点'
              : '无数个公共点'
            : crossing !== null && crossing < 200 - before * c
              ? '交点在图外'
              : '一个公共点',
          degrees === 90 ? '同时垂直于两条绿线' : '高度 h = ' + h,
        ],
      ]
    },
  },
  sphereBox: {
    title: '从长方体的对角截面找球心',
    prompt:
      '右图从上方看 3 × 4 的底面。沿底面对角线竖直切开，左图是经过球心的截面。上下拖动，改变长方体的高。为什么橙色线段恰好是直径？',
    dial: { label: '长方体高 h', min: 1, max: 7, step: 0.25, start: 6 },
    drag: { axis: 'y', value: (_, y) => (100 - y) / 10 },
    plot(h) {
      const diagonal = Math.hypot(5, h)
      const top = 100 - 10 * h
      return [
        <>
          <circle
            cx={114}
            cy={100}
            r={10 * diagonal}
            stroke={trace}
            strokeWidth={2.4}
            fill={trace}
            fillOpacity={0.06}
          />
          <rect x={64} y={top} width={100} height={20 * h} stroke={ink} strokeWidth={2} />
          <path d={'M64 ' + (200 - top) + 'L164 ' + top} stroke={hot} strokeWidth={3} />
          <Dot x={114} y={100} color={ink} />
          <Dot x={164} y={top} />
          <rect x={260} y={65} width={96} height={72} stroke={ink} strokeWidth={2} />
          <path d="M260 137L356 65" stroke={trace} strokeWidth={3} />
          <Label x={308} y={45} text="底面" />
          <Label x={308} y={159} text="4" />
          <Label x={374} y={106} text="3" />
          <Label x={291} y={94} text="5" color={trace} />
        </>,
        ['底面对角线 5', '体对角线 ≈ ' + fmt(diagonal, 3), '球半径 R ≈ ' + fmt(diagonal / 2, 3)],
      ]
    },
  },
  threeViews: {
    title: '轮廓相同，积木数一定相同吗？',
    prompt:
      '中间是俯视图，格内标出每摞的高度。左右拖动调整左前格，再改变右后格。让正面高度保持 3、2，侧面从前到后保持 2、3，至少要几块？',
    dial: { label: '左前高度', min: 1, max: 4, step: 1, start: 1 },
    second: { label: '右后高度', min: 1, max: 4, step: 1, start: 1 },
    drag: { axis: 'x', value: x => 1 + (x - 50) / 100 },
    plot(frontLeft, backRight) {
      const front = [Math.max(frontLeft, 3), Math.max(2, backRight)]
      const side = [Math.max(frontLeft, 2), Math.max(3, backRight)]
      return [
        <>
          <Projection x={62} name="正视图" heights={front} />
          <Projection x={338} name="侧视图" heights={side} />
          <Label x={200} y={26} text="俯视图" />
          <Label x={200} y={56} text="后" />
          <Label x={200} y={177} text="前" />
          {[3, backRight, frontLeft, 2].map((h, i) => {
            const x = i % 2 ? 220 : 180
            const y = i < 2 ? 87 : 127
            const color = i === 1 || i === 2 ? hot : ink
            return (
              <g key={i}>
                <rect
                  x={x - 20}
                  y={y - 20}
                  width={40}
                  height={40}
                  fill={color}
                  fillOpacity={h / 16}
                  stroke={ink}
                />
                <text
                  x={x}
                  y={y + 6}
                  fontSize={19}
                  fontWeight={600}
                  textAnchor="middle"
                  fill={color}
                >
                  {h}
                </text>
              </g>
            )
          })}
        </>,
        [
          '正面 ' + front.join('、'),
          '侧面 ' + side.join('、'),
          '共 ' + (frontLeft + backRight + 5) + ' 块',
        ],
      ]
    },
  },
  linearRegion: {
    title: '平移直线，寻找最后一个接触点',
    prompt:
      'x、y 均非负。绿色区域同时满足两条不等式，边界也算。拖动橙线 4x + 5y = z，观察交线段何时缩成一点，再继续移动会怎样？',
    dial: { label: '目标值 z', min: 0, max: 40, step: 0.5, start: 25 },
    drag: { axis: 'xy', value: (x, y) => (4 * (x - 36) + 5 * (170 - y)) / 20 },
    plot(z) {
      // Substitute y = (z − 4x)/5 into x + 2y ≤ 10 and 2x + y ≤ 11.
      const left = Math.max(0, (2 * z - 50) / 3)
      const right = Math.min(z / 4, (55 - z) / 6)
      const at = (x: number) => gridPoint(x, (z - 4 * x) / 5)
      const visible = left <= right
      return [
        <>
          <polygon
            points={[gridPoint(0, 0), gridPoint(5.5, 0), gridPoint(4, 3), gridPoint(0, 5)].join(
              ' '
            )}
            fill={trace}
            fillOpacity={0.22}
            stroke={trace}
            strokeWidth={2.5}
          />
          <path d="M36 22V170H249" stroke={ink} strokeWidth={1.5} />
          <path d="M36 70L236 170M76 30L146 170" stroke={trace} strokeWidth={1.8} />
          <Label x={25} y={24} text="y" />
          <Label x={256} y={185} text="x" />
          <Label x={24} y={186} text="0" />
          <Label x={13} y={75} text="5" />
          <Label x={146} y={188} text="5.5" />
          <Label x={236} y={188} text="10" />
          <Label x={324} y={48} text="x + 2y ≤ 10" color={trace} />
          <Label x={324} y={76} text="2x + y ≤ 11" color={trace} />
          <Label x={324} y={117} text="4x + 5y = z" color={hot} />
          <Label x={324} y={146} text={'z = ' + z} color={hot} />
          <path
            d={'M' + at(Math.max(-0.7, (z - 35) / 4)) + 'L' + at(z / 4 + 0.45)}
            stroke={hot}
            strokeDasharray="5 4"
            strokeWidth={2}
          />
          {visible && (
            <>
              <path d={'M' + at(left) + 'L' + at(right)} stroke={hot} strokeWidth={4} />
              <Dot x={gridX(left)} y={gridY((z - 4 * left) / 5)} />
              {left < right && <Dot x={gridX(right)} y={gridY((z - 4 * right) / 5)} />}
            </>
          )}
        </>,
        [
          'z = ' + z,
          !visible
            ? '无可行点'
            : left === right
              ? z === 0
                ? '最小值 · (0, 0)'
                : '最大值 · (4, 3)'
              : '可行线段的 x 范围 ≈ [' + fmt(left) + ', ' + fmt(right) + ']',
        ],
      ]
    },
  },
} satisfies Record<string, Experiment>
