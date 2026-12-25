import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { logic } from '@/components/learning/tutor/TopicLabLogic'
import type { Dial, Experiment } from '@/components/learning/tutor/TopicLabPlots'

const labs: Record<string, Experiment> = logic
const facts = (key: keyof typeof logic, x: number, y = 0) => labs[key].plot(x, y)[1]

it('reverses power comparisons across one without evaluating the reciprocal at zero', () => {
  for (let i = 10; i <= 40; i++) {
    const x = i / 20
    const [order, ...values] = facts('powerOrder', x)
    expect(order).toBe(
      i < 20 ? 'x² < √x < 1 < 1/x' : i > 20 ? '1/x < 1 < √x < x²' : 'x² = √x = 1/x = 1'
    )
    values.forEach((s, index) => {
      const actual = Number(s.split('≈ ')[1])
      expect(Math.abs(actual - x ** [2, 0.5, -1][index])).toBeLessThanOrEqual(0.0005000001)
    })
    expect(logic.powerOrder.drag.value(30 + 150 * x)).toBeCloseTo(x)
    expect(logic.powerOrder.steps(x).join()).not.toMatch(/NaN|Infinity|undefined/)
  }
})
const positions = (dial: Dial) =>
  Array.from({ length: 1 + Math.round((dial.max - dial.min) / dial.step) }, (_, i) =>
    Number((dial.min + i * dial.step).toFixed(6))
  )

it.each(Object.keys(labs))('renders finite SVG for every setting of %s', key => {
  const { dial, second, plot, drag } = labs[key]
  const drawings = new Set<string>()
  expect(positions(dial)).toContain(dial.start)
  if (second) expect(positions(second)).toContain(second.start)
  for (const extra of second ? positions(second) : [0]) {
    for (const x of positions(dial)) {
      const [chart, readings] = plot(x, extra)
      const svg = renderToStaticMarkup(<svg viewBox="0 0 400 200">{chart}</svg>)
      expect(svg + readings.join()).not.toMatch(/NaN|Infinity|undefined|--\d/)
      expect(svg).not.toMatch(/(?:width|height|r)="-\d/)
      expect(new Set(readings).size).toBe(readings.length)
      if (drawings.size < 2) drawings.add(svg)
    }
    if (drag) {
      for (const [x, y] of [
        [0, 0],
        [200, 100],
        [400, 200],
      ]) {
        expect(Number.isFinite(drag.value(x, y, extra))).toBe(true)
        if (drag.second) expect(Number.isFinite(drag.second.value(x))).toBe(true)
      }
    }
  }
  expect(drawings.size).toBeGreaterThan(1)
})

it('counts overlap once in the union and excludes it completely from exclusive participation', () => {
  for (let shared = 0; shared <= 6; shared++) {
    const a = new Set(Array.from({ length: 8 }, (_, i) => i))
    const b = new Set(Array.from({ length: 6 }, (_, i) => 8 - shared + i))
    const union = [...new Set([...a, ...b])]
    const one = union.filter(i => a.has(i) !== b.has(i))
    expect(facts('overlapCount', shared)).toEqual([
      '重复计入 ' + shared + ' 人',
      '至少一组 8 + 6 − ' + shared + ' = ' + union.length + ' 人',
      '恰好一组 ' + one.length + ' 人',
    ])
    expect(logic.overlapCount.drag.value(66 + (8 - shared) * 23)).toBe(shared)
  }
})

it('reverses implication when the thresholds cross, including equal and negative bounds', () => {
  expect(facts('implication', 2, 0)).toEqual([
    'p ⇒ q 为真',
    'q ⇒ p 为假',
    'p 是 q 的充分不必要条件',
  ])
  expect(facts('implication', -3, -1)).toEqual([
    'p ⇒ q 为假',
    'q ⇒ p 为真',
    'p 是 q 的必要不充分条件',
  ])
  expect(facts('implication', -2, -2)).toEqual(['p ⇒ q 为真', 'q ⇒ p 为真', 'p 是 q 的充要条件'])
  const [graph] = logic.implication.plot(2, 0)
  expect(renderToStaticMarkup(<svg>{graph}</svg>)).toContain('x = 1 只满足 q')
  expect(logic.implication.drag.second.hit(144, 134)).toBe(true)
  expect(logic.implication.drag.second.value(144)).toBe(-2)
})

it('uses strict negation and distinguishes universal, mixed and empty truth sets', () => {
  expect(facts('quantifiers', 0)).toEqual([
    '7/7 满足',
    '∀x，x² ≥ 0 为真',
    '原命题的否定 ∃x，x² < 0 为假',
    '∃x，x² ≥ 0 为真',
  ])
  expect(facts('quantifiers', 1)[0]).toBe('6/7 满足')
  expect(facts('quantifiers', 9)[0]).toBe('2/7 满足')
  expect(facts('quantifiers', 10)).toEqual([
    '0/7 满足',
    '∀x，x² ≥ 10 为假',
    '原命题的否定 ∃x，x² < 10 为真',
    '∃x，x² ≥ 10 为假',
  ])
})

it('distinguishes multiplication by positive, negative and zero values', () => {
  expect(facts('orderScale', 2)[1]).toBe('ac = -4 < 6 = bc')
  expect(facts('orderScale', -2)[1]).toBe('ac = 4 > -6 = bc')
  expect(facts('orderScale', 0)[1]).toBe('ac = 0 = 0 = bc')
})

it('shows no negative distances and keeps the center only for a nonstrict zero bound', () => {
  expect(facts('absoluteBand', 3, 2)).toEqual([
    '中心 a = 2',
    '严格不等式 (-1, 5)',
    '含等号 [-1, 5]',
  ])
  expect(facts('absoluteBand', 0, -2).slice(1)).toEqual(['严格不等式 ∅', '含等号 {-2}'])
  expect(facts('absoluteBand', -1, 2).slice(1)).toEqual(['严格不等式 ∅', '含等号 ∅'])
  expect(logic.absoluteBand.drag.value(172, 65, 2)).toBe(3)
  expect(logic.absoluteBand.drag.value(340, 65, 2)).toBe(3)
})

it('selects the correct piece at zero and respects the order of taking square roots', () => {
  expect(facts('piecewiseChain', -2)).toEqual([
    'f(x) = 2',
    'f(f(x)) = 5',
    'g(f(x)) ≈ 1.414',
    'f(g(x)) 无实数值',
  ])
  expect(facts('piecewiseChain', 0)).toEqual([
    'f(x) = 1',
    'f(f(x)) = 2',
    'g(f(x)) ≈ 1',
    'f(g(x)) = 1',
  ])
  expect(facts('piecewiseChain', 3)).toEqual([
    'f(x) = 10',
    'f(f(x)) = 101',
    'g(f(x)) ≈ 3.162',
    'f(g(x)) = 4',
  ])
})

it('checks additivity for positive and negative integer arguments without assuming real linearity', () => {
  for (let n = -4; n <= 4; n++) {
    expect(facts('additiveSteps', n, -n)).toContain('f(x) + f(−x) = f(0) = 0')
    expect(facts('additiveSteps', n, 3)).toContain('f(x + y) = ' + (n * 2 + 6))
  }
})

it('compares the sine of twice the angle to the squared sine over a full revolution', () => {
  for (let degree = 0; degree <= 360; degree++) {
    const values = facts('doubleAngle', degree)
      .slice(1)
      .map(line => Number(line.split('≈ ')[1]))
    const rad = (degree * Math.PI) / 180
    expect(values[0]).toBeCloseTo(Math.sin(2 * rad), 3)
    expect(values[1]).toBeCloseTo(Math.cos(2 * rad), 3)
    expect(values[2]).toBeCloseTo(Math.sin(rad) ** 2, 3)
  }
  expect(logic.doubleAngle.drag.value(103, 24)).toBe(90)
})

it('tracks the same crest through phase changes in both directions', () => {
  for (const phase of [-180, -60, 0, 60, 180]) {
    const x = Number(facts('phaseShift', phase)[2].replace(/[^0-9-]/g, ''))
    expect(2 * x + phase).toBe(90)
    expect(logic.phaseShift.drag.value(200 + 0.95 * x)).toBeCloseTo(phase)
  }
})

it('leaves exactly a square of the difference whichever side is longer', () => {
  for (let a = 1; a <= 8; a++) {
    for (let b = 1; b <= 8; b++) {
      const [graph, readings] = logic.squareGap.plot(a, b)
      expect(readings[2]).toBe('差 = (a − b)² = ' + (a * a + b * b - 2 * a * b))
      expect(readings[3]).toBe('2(a² + b²) − (a + b)² = ' + (2 * (a * a + b * b) - (a + b) ** 2))
      expect(renderToStaticMarkup(<svg>{graph}</svg>).match(/<rect/g)).toHaveLength(a === b ? 2 : 3)
    }
  }
})

it('recomputes the product by convolution including the constant term and vanished cubic', () => {
  for (let b = -4; b <= 4; b++) {
    const terms = [0, 0, 0, 0]
    for (const [j, a] of [1, 2, 3].entries()) {
      for (const [i, v] of [4, b].entries()) terms[i + j] += a * v
    }
    terms.forEach((value, k) => {
      expect(facts('coefficientPairs', k, b)).toEqual([
        k + ' 次项系数 = ' + value,
        '偶次项系数和 = ' + (terms[0] + terms[2]),
        '奇次项系数和 = ' + (terms[1] + terms[3]),
      ])
    })
  }
})

it('marks all multiples including zero and divides the product by six exactly', () => {
  for (let n = -12; n <= 12; n++) {
    const [chart, readings] = logic.factorTriple.plot(n)
    const value = n ** 3 - n
    expect(readings).toContain('除以 6 得 ' + value / 6)
    expect(Number.isInteger(value / 6)).toBe(true)
    const checks = renderToStaticMarkup(<svg>{chart}</svg>).match(/stroke-width="3"/g)
    expect(checks).toHaveLength(n % 2 === 0 ? 2 : 3)
  }
})
