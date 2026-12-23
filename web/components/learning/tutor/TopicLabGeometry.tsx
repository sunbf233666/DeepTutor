import { Axes, Dot, Label, angle, fmt, hot, ink, trace } from './TopicLabPlots'
import type { Experiment } from './TopicLabPlots'

export const geometry = {
  chord: {
    title: '直线扫过圆时，弦长怎样变化？',
    prompt: '把直线移到 h = 4 或 −4，观察两个交点怎样合成一个。圆心距离直线越近，弦就越长吗？',
    dial: { label: '直线高度 h', min: -5, max: 5, step: 0.05, start: 2 },
    drag: { axis: 'y', value: (_, y) => (100 - y) / 17 },
    plot(h) {
      const d = Math.abs(h)
      const half = Math.sqrt(Math.max(0, 16 - d * d))
      const y = 100 - 17 * h
      return [
        <>
          <Axes />
          <circle
            cx={200}
            cy={100}
            r={68}
            stroke={trace}
            strokeWidth={2.5}
            fill={trace}
            fillOpacity={0.05}
          />
          <path d={`M25 ${y}H375`} stroke={hot} strokeWidth={1.5} />
          <path d={`M200 100V${y}`} stroke={ink} strokeWidth={2} strokeDasharray="5 4" />
          <Dot x={200} y={100} color={ink} />
          <Label x={187} y={y <= 100 ? 118 : 90} text="O" />
          <Label x={67} y={y < 25 ? y + 19 : y - 7} text={`y = ${h}`} color={hot} />
          {d <= 4 && (
            <>
              <path d={`M200 100L${200 - 17 * half} ${y}`} stroke={trace} strokeWidth={2} />
              <path d={`M${200 - 17 * half} ${y}h${34 * half}`} stroke={hot} strokeWidth={4} />
              <Dot x={200 - 17 * half} y={y} />
              {half > 0 && <Dot x={200 + 17 * half} y={y} />}
            </>
          )}
        </>,
        [
          'r = 4',
          `d = ${d}`,
          d > 4 ? '相离 · 无交点' : d === 4 ? '相切 · 一个交点' : `相交 · 弦长 ≈ ${fmt(2 * half)}`,
        ],
      ]
    },
  },
  circles: {
    title: '移动小圆，数交点',
    prompt: '两个圆的半径分别是 5、2。试着找出让两个圆恰好有一个公共点的两种距离。',
    dial: { label: '圆心距 d', min: 0, max: 9, step: 0.05, start: 5 },
    drag: { axis: 'x', value: x => (x - 145) / 17 },
    plot(d) {
      const cx = 145 + 17 * d
      const u = d ? (21 + d * d) / (2 * d) : 0
      const h = Math.sqrt(Math.max(0, 25 - u * u))
      return [
        <>
          <circle
            cx={145}
            cy={100}
            r={85}
            stroke={trace}
            strokeWidth={2.4}
            fill={trace}
            fillOpacity={0.05}
          />
          <circle
            cx={cx}
            cy={100}
            r={34}
            stroke={hot}
            strokeWidth={2.4}
            fill={hot}
            fillOpacity={0.09}
          />
          <path d={`M145 100H${cx}`} stroke={ink} strokeDasharray="4 4" strokeWidth={1.6} />
          <Dot x={145} y={100} color={trace} />
          <Dot x={cx} y={100} />
          <Label x={103} y={66} text="R = 5" color={trace} />
          <Label x={cx} y={123} text="r = 2" color={hot} />
          {d >= 3 && d <= 7 && (
            <>
              <Dot x={145 + 17 * u} y={100 + 17 * h} color={ink} />
              {h > 0 && <Dot x={145 + 17 * u} y={100 - 17 * h} color={ink} />}
            </>
          )}
        </>,
        [
          'R − r = 3',
          'R + r = 7',
          d < 3 ? '内含' : d === 3 ? '内切' : d < 7 ? '相交' : d === 7 ? '外切' : '外离',
        ],
      ]
    },
  },
  slope: {
    title: '过原点的直线能有多陡？',
    prompt: '转过直角时留意斜率的符号。竖直线与水平线的方程分别是什么？',
    dial: { label: '倾斜角 α', min: 0, max: 179, step: 1, start: 45, unit: '°' },
    plot(t) {
      const c = Math.cos(angle(t))
      const s = Math.sin(angle(t))
      const px = 200 + 72 * c
      const py = 100 - 72 * s
      return [
        <>
          <Axes />
          <path d={`M${px} ${py}V100H200`} stroke={ink} strokeWidth={1.5} strokeDasharray="4 3" />
          <path
            d={`M${200 - 195 * c} ${100 + 195 * s}L${200 + 195 * c} ${100 - 195 * s}`}
            stroke={trace}
            strokeWidth={2.5}
          />
          {t > 0 && (
            <path
              d={`M225 100A25 25 0 0 0 ${200 + 25 * c} ${100 - 25 * s}`}
              stroke={hot}
              strokeWidth={2}
            />
          )}
          <Dot x={px} y={py} />
          <Dot x={200} y={100} color={ink} />
        </>,
        [
          t === 90 ? 'x = 0' : t === 0 ? 'y = 0' : 'y = kx',
          t === 90 ? '斜率不存在' : `k ≈ ${fmt(s / c)}`,
        ],
      ]
    },
  },
  triangle: {
    title: '固定两边，改变夹角',
    prompt: '两边长分别为 3 和 4。当夹角 C 达到 90°，第三边和面积各是多少？再试一对互补角。',
    dial: { label: '夹角 C', min: 15, max: 165, step: 1, start: 60, unit: '°' },
    drag: {
      axis: 'xy',
      value: (x, y) => (Math.atan2(Math.max(0, 164 - y), x - 173) * 180) / Math.PI,
    },
    plot(t) {
      const px = 173 + 126 * Math.cos(angle(t))
      const py = 164 - 126 * Math.sin(angle(t))
      const c = Math.sqrt(25 - 24 * Math.cos(angle(t)))
      return [
        <>
          <path
            d={`M173 164H341L${px} ${py}Z`}
            fill={trace}
            fillOpacity={0.1}
            stroke={trace}
            strokeWidth={2.5}
          />
          <path d={`M${px} ${py}V164H173`} stroke={ink} strokeDasharray="4 4" opacity={0.65} />
          <path d={`M341 164L${px} ${py}`} stroke={hot} strokeWidth={2.5} />
          <path
            d={`M203 164A30 30 0 0 0 ${173 + 30 * Math.cos(angle(t))} ${164 - 30 * Math.sin(angle(t))}`}
            stroke={trace}
            strokeWidth={2}
          />
          <Label x={173} y={184} text="C" />
          <Label x={257} y={184} text="4" />
          <Label
            x={(173 + px) / 2 - 13 * Math.sin(angle(t))}
            y={(164 + py) / 2 - 13 * Math.abs(Math.cos(angle(t)))}
            text="3"
          />
          <Dot x={px} y={py} />
        </>,
        [`第三边 ≈ ${fmt(c)}`, `面积 ≈ ${fmt(6 * Math.sin(angle(t)))}`],
      ]
    },
  },
  projection: {
    title: '投影为什么会是负数？',
    prompt:
      '绿色向量 b 沿正 x 轴，橙色向量 a 的长度是 3。将夹角转过 90°，留意投影方向和数量积的符号。',
    dial: { label: '向量夹角', min: 0, max: 180, step: 1, start: 120, unit: '°' },
    drag: {
      axis: 'xy',
      value: (x, y) => (Math.atan2(Math.max(0, 155 - y), x - 190) * 180) / Math.PI,
    },
    plot(t) {
      const projection = 3 * Math.cos(angle(t))
      const px = 190 + 42 * projection
      const py = 155 - 126 * Math.sin(angle(t))
      return [
        <>
          <path d="M30 155H378" stroke={ink} opacity={0.45} />
          <path d="M190 155H358l-8 -5m8 5l-8 5" stroke={trace} strokeWidth={3} />
          <Label x={364} y={141} text="b" color={trace} />
          <path d={`M190 155L${px} ${py}`} stroke={hot} strokeWidth={2.7} />
          <path d={`M${px} ${py}V155`} stroke={ink} strokeWidth={1.4} strokeDasharray="4 4" />
          <path d={`M190 167H${px}`} stroke={hot} strokeWidth={4} />
          <Dot x={px} y={py} />
          <Label x={px} y={py - 12} text="a" color={hot} />
          <Label x={274} y={187} text="|b| = 4" color={trace} />
          <Dot x={190} y={155} color={ink} />
        </>,
        [
          `数量投影 ≈ ${fmt(projection)}`,
          `a·b ≈ ${fmt(4 * projection)}`,
          `直线夹角 ${Math.min(t, 180 - t)}°`,
        ],
      ]
    },
  },
  dihedral: {
    title: '沿着公共棱观察二面角',
    prompt: '从棱的方向看，两面截成两条射线。转到 120°，思考为什么不能把余弦直接取绝对值。',
    dial: { label: '二面角 θ', min: 5, max: 175, step: 1, start: 120, unit: '°' },
    drag: {
      axis: 'xy',
      value: (x, y) => (Math.atan2(Math.max(0, 150 - y), x - 200) * 180) / Math.PI,
    },
    plot(t) {
      const c = Math.cos(angle(t))
      const s = Math.sin(angle(t))
      return [
        <>
          <path
            d={`M200 150H254A54 54 0 0 0 ${200 + 54 * c} ${150 - 54 * s}Z`}
            fill={hot}
            fillOpacity={0.12}
          />
          <path
            d={`M254 150A54 54 0 0 0 ${200 + 54 * c} ${150 - 54 * s}`}
            stroke={hot}
            strokeWidth={2}
          />
          <path d="M200 150H334" stroke={trace} strokeWidth={4} />
          <path d={`M200 150L${200 + 120 * c} ${150 - 120 * s}`} stroke={hot} strokeWidth={4} />
          <Dot x={200} y={150} color={ink} />
          <Label x={200} y={175} text="棱的投影" />
          <Label x={340} y={171} text="u" color={trace} />
          <Label x={200 + 120 * c} y={138 - 120 * s} text="v" color={hot} />
        </>,
        [
          `θ = ${t}°`,
          `cos θ ≈ ${fmt(c)}`,
          t === 90 ? '两面垂直' : t > 90 ? '钝二面角' : '锐二面角',
        ],
      ]
    },
  },
  complex: {
    title: '复平面上的镜像',
    prompt: '将 z 沿虚轴方向移动。它和共轭复数之间的中点在哪里？乘以 i 后，点围绕原点转过多少度？',
    dial: { label: '虚部 b', min: -4, max: 4, step: 0.1, start: 3 },
    drag: { axis: 'y', value: (_, y) => (100 - y) / 19 },
    plot(b) {
      const y = 100 - 19 * b
      const other = 100 + 19 * b
      return [
        <>
          <Axes />
          <path
            d={`M200 100L257 ${y}V${other}Z`}
            stroke={trace}
            strokeWidth={1.7}
            fill={trace}
            fillOpacity={0.05}
          />
          <path d={`M200 100L${200 - 19 * b} 43`} stroke={ink} strokeDasharray="4 4" />
          <Dot x={257} y={other} color={trace} />
          <Dot x={257} y={y} />
          <Dot x={200 - 19 * b} y={43} color={ink} />
          <Label x={200 - 19 * b} y={27} text="iz" />
          <Label x={281} y={y + 4} text="z" color={hot} />
          <Label x={309} y={other + 4} text="z̄" color={trace} />
        </>,
        [
          `z = 3 ${b < 0 ? '−' : '+'} ${Math.abs(b)}i`,
          `|z| ≈ ${fmt(Math.hypot(3, b))}`,
          `zz̄ = ${fmt(9 + b * b)}`,
        ],
      ]
    },
  },
  solid: {
    title: '圆柱和圆锥里的平行截面',
    prompt: '两个立体底面半径为 3，高为 4。把截面移到一半高处，比较两块橘色截面的半径和面积。',
    dial: { label: '距顶部 t', min: 0, max: 4, step: 0.05, start: 2 },
    drag: { axis: 'y', value: (_, y) => (y - 28) / 33 },
    plot(t) {
      const y = 28 + t * 33
      return [
        <>
          {[100, 300].map(cx => (
            <ellipse key={cx} cx={cx} cy={160} rx={66} ry={15} stroke={trace} strokeWidth={1.8} />
          ))}
          <ellipse cx={100} cy={28} rx={66} ry={15} stroke={trace} strokeWidth={1.8} />
          <path d="M34 28V160M166 28V160M234 160L300 28L366 160" stroke={trace} strokeWidth={2} />
          <ellipse
            cx={100}
            cy={y}
            rx={66}
            ry={15}
            fill={hot}
            fillOpacity={0.27}
            stroke={hot}
            strokeWidth={2}
          />
          <ellipse
            cx={300}
            cy={y}
            rx={(66 * t) / 4}
            ry={(15 * t) / 4}
            fill={hot}
            fillOpacity={0.27}
            stroke={hot}
            strokeWidth={2}
          />
          <path d={`M100 ${y}h66M300 ${y}h${(66 * t) / 4}`} stroke={hot} strokeWidth={2} />
          <Label x={100} y={194} text="圆柱" />
          <Label x={300} y={194} text="圆锥" />
        </>,
        [
          '柱截面 9π',
          `锥截面 ≈ ${fmt(9 * Math.PI * (t / 4) ** 2)}`,
          `面积比 ≈ ${fmt((t / 4) ** 2)}`,
        ],
      ]
    },
  },
} satisfies Record<string, Experiment>
