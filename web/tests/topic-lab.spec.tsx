import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { TopicLab } from '@/components/learning/tutor/TopicLab'
import { curves } from '@/components/learning/tutor/TopicLabCurves'
import { geometry } from '@/components/learning/tutor/TopicLabGeometry'
import { investigations } from '@/components/learning/tutor/TopicLabInvestigations'
import { logic } from '@/components/learning/tutor/TopicLabLogic'
import { numbers } from '@/components/learning/tutor/TopicLabNumbers'
import { space } from '@/components/learning/tutor/TopicLabSpace'
import type { Experiment } from '@/components/learning/tutor/TopicLabPlots'
import { initI18n } from '@/i18n/init'

initI18n('en')
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function change(label: string, value: number) {
  fireEvent.change(screen.getByRole('slider', { name: label }), {
    target: { value: String(value) },
  })
}

it('keeps the two focal lengths adding to 10 and resets focus parameters', () => {
  render(<TopicLab topic="椭圆标准方程" lab="ellipse" />)
  expect(screen.getByText('e = 0.6')).toBeInTheDocument()
  change('半焦距 c', 4)
  change('参数角 t', 90)
  expect(screen.getByText('e = 0.8')).toBeInTheDocument()
  expect(screen.getByText('b ≈ 3')).toBeInTheDocument()
  expect(screen.getAllByText('5')).toHaveLength(2)
  expect(screen.getByText('距离和 = 10')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
  expect(screen.getByText('e = 0.6')).toBeInTheDocument()
  expect(screen.getByLabelText('参数角 t')).toHaveValue('55')
})

it('moves a focus by dragging on a scaled SVG without retargeting the gesture', () => {
  render(<TopicLab topic="离心率" lab="ellipse" />)
  const svg = screen.getByRole('img')
  vi.spyOn(svg, 'getBoundingClientRect').mockReturnValue(new DOMRect(10, 20, 200, 100))
  const capture = vi.fn()
  Object.defineProperty(svg, 'setPointerCapture', { value: capture })
  const primary = { pointerId: 9, isPrimary: true }
  fireEvent.pointerDown(svg, { ...primary, button: 0, clientX: 137, clientY: 70 })
  expect(capture).toHaveBeenCalledWith(9)
  fireEvent.pointerMove(svg, { ...primary, clientX: 146, clientY: 60 })
  expect(screen.getByText('e = 0.8')).toBeInTheDocument()
  fireEvent.pointerCancel(svg, primary)
  fireEvent.pointerMove(svg, { ...primary, clientX: 119, clientY: 70 })
  expect(screen.getByText('e = 0.8')).toBeInTheDocument()
  expect(screen.getByLabelText('参数角 t')).toHaveValue('55')
})

it('runs only on request and cancels playback when a student adjusts a parameter or leaves', () => {
  const queue = new Map<number, FrameRequestCallback>()
  let uid = 0
  vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
    queue.set(++uid, callback)
    return uid
  })
  vi.stubGlobal('cancelAnimationFrame', (id: number) => queue.delete(id))
  const { rerender, unmount } = render(<TopicLab topic="切线方程" lab="tangent" />)
  expect(queue.size).toBe(0)
  fireEvent.click(screen.getByRole('button', { name: 'Play' }))
  expect(queue.size).toBe(1)
  act(() => {
    const fn = queue.get(uid)!
    queue.delete(uid)
    fn(performance.now() + 100)
  })
  expect(screen.getByLabelText('切点 x')).not.toHaveValue('1.4')
  change('切点 x', -1)
  expect(screen.getByText('极大值点')).toBeInTheDocument()
  expect(queue.size).toBe(0)
  fireEvent.click(screen.getByRole('button', { name: 'Play' }))
  rerender(<TopicLab topic="导数运算" lab="tangent" />)
  expect(queue.size).toBe(0)
  expect(screen.getByLabelText('切点 x')).toHaveValue('1.4')
  fireEvent.click(screen.getByRole('button', { name: 'Play' }))
  unmount()
  expect(queue.size).toBe(0)
})

it('handles signed partial sums, radius equality, tied modes and singular angles', () => {
  const { rerender } = render(<TopicLab topic="前n项和" lab="arithmetic" />)
  expect(screen.getByText('前 6 项和 ≈ 93')).toBeInTheDocument()
  change('公差 d', -4)
  expect(screen.getByText('前 6 项和 ≈ -12')).toBeInTheDocument()
  rerender(<TopicLab topic="弦长" lab="chord" />)
  change('直线高度 h', -4)
  expect(screen.getByText('相切 · 一个交点')).toBeInTheDocument()
  change('直线高度 h', 4.1)
  expect(screen.getByText('相离 · 无交点')).toBeInTheDocument()
  rerender(<TopicLab topic="二项分布" lab="binomial" />)
  expect(screen.getByText('峰值 ≈ 37.5%')).toBeInTheDocument()
  change('次数 n', 3)
  expect(screen.getByText('最可能命中 1 或 2 次')).toBeInTheDocument()
  rerender(<TopicLab topic="直线斜率" lab="slope" />)
  change('倾斜角 α', 90)
  expect(screen.getByText('斜率不存在')).toBeInTheDocument()
})

it('shows six terms but only five additions and keeps the first term fixed', () => {
  render(<TopicLab topic="等差数列" lab="termGaps" />)
  const svg = screen.getByRole('img')
  expect(svg).toHaveAccessibleName('6 项 · 5 个间隔，加 5 次公差，a₆ = 5 + 5 × 3 = 20')
  expect(screen.getAllByText('+3')).toHaveLength(5)
  expect(screen.getByText('间隔数 = 6 − 1 = 5')).toBeInTheDocument()
  for (const value of ['5', '8', '11', '14', '17', '20']) {
    expect(svg).toContainElement(screen.getByText(value))
  }
  change('项数 n', 1)
  expect(screen.queryByText('+3')).not.toBeInTheDocument()
  expect(screen.getByText('首项是起点 · 0 个间隔')).toBeInTheDocument()
  expect(screen.getByText('a₁ = 5 + 0 × 3 = 5')).toBeInTheDocument()
  change('公差 d', -4)
  expect(screen.getByText('a₁ = 5 + 0 × (−4) = 5')).toBeInTheDocument()
  change('项数 n', 8)
  expect(screen.getAllByText('−4')).toHaveLength(7)
  expect(screen.getByText('a₈ = 5 + 7 × (−4) = −23')).toBeInTheDocument()
  change('公差 d', 0)
  expect(screen.getAllByText('+0')).toHaveLength(7)
  expect(screen.getAllByText('5')).toHaveLength(8)
  expect(screen.getByText('a₈ = 5 + 7 × 0 = 5')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
  expect(svg).toHaveAccessibleName('6 项 · 5 个间隔，加 5 次公差，a₆ = 5 + 5 × 3 = 20')
})

it('selects a term at narrow widths and pauses animation during a drag', () => {
  const cancel = vi.fn()
  vi.stubGlobal('cancelAnimationFrame', cancel)
  vi.stubGlobal('requestAnimationFrame', () => 31)
  render(<TopicLab topic="数列通项" lab="termGaps" />)
  const svg = screen.getByRole('img')
  vi.spyOn(svg, 'getBoundingClientRect').mockReturnValue(new DOMRect(10, 20, 250, 125))
  Object.defineProperty(svg, 'setPointerCapture', { value: vi.fn() })
  fireEvent.click(screen.getByRole('button', { name: 'Play' }))
  const pointer = { pointerId: 10, isPrimary: true, clientY: 86 }
  fireEvent.pointerDown(svg, { ...pointer, button: 0, clientX: 30 })
  expect(cancel).toHaveBeenCalledWith(31)
  expect(screen.getByLabelText('项数 n')).toHaveValue('1')
  fireEvent.pointerMove(svg, { ...pointer, clientX: 120 })
  expect(screen.getByText('a₄ = 5 + 3 × 3 = 14')).toBeInTheDocument()
  fireEvent.pointerMove(svg, { ...pointer, clientX: 240 })
  expect(screen.getByText('a₈ = 5 + 7 × 3 = 26')).toBeInTheDocument()
  fireEvent.pointerUp(svg, pointer)
  fireEvent.pointerMove(svg, { ...pointer, clientX: 30 })
  expect(screen.getByLabelText('项数 n')).toHaveValue('8')
})

it('adds exactly one difference per gap at every term and slider setting', () => {
  const { dial, second, plot } = numbers.termGaps
  for (let d = second.min; d <= second.max; d++) {
    let value = 5
    for (let n = dial.min; n <= dial.max; n++) {
      const [chart, facts] = plot(n, d)
      const svg = renderToStaticMarkup(<svg>{chart}</svg>)
      expect(svg.match(/<text[^>]*y="44"/g) ?? []).toHaveLength(n - 1)
      expect(svg.match(/<text[^>]*y="111"/g) ?? []).toHaveLength(n)
      expect(facts[2].endsWith(' = ' + String(value).replace('-', '−'))).toBe(true)
      value += d
    }
  }
})

it.each(['constructor', '__proto__', '<script>void 0</script>'])(
  'does not render unknown experiment %s',
  lab => {
    const { container } = render(<TopicLab topic="用户自定义" lab={lab} />)
    expect(container).toBeEmptyDOMElement()
  }
)

const labs: Record<string, Experiment> = {
  ...curves,
  ...geometry,
  ...numbers,
  ...investigations,
  ...logic,
  ...space,
}
it.each(Object.keys(labs))('renders %s with finite geometry at each end of both controls', name => {
  const { dial, second, plot } = labs[name]
  const card = renderToStaticMarkup(<TopicLab lab={name} topic="课程" />)
  expect(card).toContain('<svg')
  expect(card).toContain('type="range"')
  for (const value of [dial.min, dial.start, dial.max]) {
    for (const extra of second ? [second.min, second.start, second.max] : [0]) {
      const [graph, facts] = plot(value, extra)
      expect(renderToStaticMarkup(<svg>{graph}</svg>) + facts.join()).not.toMatch(
        /NaN|Infinity|undefined/
      )
    }
  }
})
