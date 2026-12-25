import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { space } from '@/components/learning/tutor/TopicLabSpace'
import type { Experiment } from '@/components/learning/tutor/TopicLabPlots'

const labs: Record<string, Experiment> = space

function draw(lab: keyof typeof space, value: number, second = 0) {
  const [art, facts] = labs[lab].plot(value, second)
  const svg = renderToStaticMarkup(<svg>{art}</svg>)
  return { facts, svg }
}

function drag(lab: keyof typeof space, x: number, y: number, extra = 0) {
  return labs[lab].drag!.value(x, y, extra)
}

it('fits all six observations independently at each height and checks signed residuals', () => {
  for (let a = -4; a <= 9; a += 0.5) {
    const samples = [2, 3, 4, 5, 6, a]
    // Raw sums give a separate check of the plot's centered-sums implementation.
    const y = samples.reduce((s, v) => s + v, 0)
    const yy = samples.reduce((s, v) => s + v * v, 0)
    const xy = samples.reduce((s, v, i) => s + (i + 1) * v, 0)
    const cross = 6 * xy - 21 * y
    const slope = cross / (6 * 91 - 21 ** 2)
    const intercept = (y - 21 * slope) / 6
    const r = cross / Math.sqrt((6 * 91 - 21 ** 2) * (6 * yy - y * y))
    for (let x = 1; x <= 6; x++) {
      const [, facts] = space.regression.plot(a, x)
      const predicted = intercept + slope * x
      const lastNumber = (s: string) => Number(s.split(' ').at(-1))
      expect(Number(facts[0].split(' ')[3])).toBeCloseTo(r, 3)
      expect(lastNumber(facts[1])).toBeCloseTo(slope, 3)
      expect(lastNumber(facts[2])).toBeCloseTo(intercept, 3)
      expect(lastNumber(facts[3])).toBeCloseTo(predicted, 3)
      expect(lastNumber(facts[4])).toBeCloseTo(samples[x - 1] - predicted, 3)
      expect(space.regression.steps(a, x).join()).not.toMatch(/NaN|Infinity|undefined/)
    }
  }
  expect(draw('regression', 0, 6).facts[0]).toContain('零线性相关')
  expect(draw('regression', 7, 6).facts[0]).toContain('1 · 正相关')
  expect(draw('regression', -4, 6).facts[0]).toContain('负相关')
})

it('checks all tree leaves, marginal and posterior against 400 equally weighted tickets', () => {
  for (let a = 0; a <= 100; a += 5) {
    for (let blue = 0; blue <= 100; blue += 5) {
      const [chart, facts] = space.eventTree.plot(a, blue)
      const left = (a / 5) * (blue / 5)
      const right = (20 - a / 5) * 5
      const count = left + right
      const svg = renderToStaticMarkup(<svg>{chart}</svg>)
      const leaves = [...svg.matchAll(/x="343"[^>]*>([\d.]+)%<\/text>/g)].map(m => Number(m[1]) * 4)
      expect(leaves).toEqual([left, a * 4 - left, right, 400 - a * 4 - right])
      expect(facts[2]).toBe('P(蓝) = ' + count / 4 + '%')
      if (count === 0) expect(facts[3]).toContain('无定义')
      else
        // Compare hundredths of a percent as integers, including exact rounding ties.
        expect(Number(facts[3].split('≈ ')[1].replace('%', ''))).toBe(
          Math.round((10000 * left) / count) / 100
        )
      expect(space.eventTree.steps(a, blue).join()).not.toMatch(/NaN|Infinity|undefined/)
    }
  }
})

it.each(Object.keys(space))('keeps %s finite and interactive across both controls', name => {
  const { dial, second, plot, drag } = labs[name]
  expect(drag).toBeDefined()
  expect(dial.min).toBeLessThan(dial.max)
  for (const extra of second ? [second.min, second.start, second.max] : [0]) {
    for (const [x, y] of [
      [0, 0],
      [200, 100],
      [400, 200],
    ]) {
      expect(Number.isFinite(drag!.value(x, y, extra))).toBe(true)
    }
    for (let i = 0; i <= (dial.max - dial.min) / dial.step; i++) {
      const [art, facts] = plot(dial.min + i * dial.step, extra)
      const graph = renderToStaticMarkup(<svg>{art}</svg>)
      expect(graph + facts.join()).not.toMatch(/NaN|Infinity|undefined|(?:width|height|r)="-/)
      for (const [, axis, coordinate] of graph.matchAll(/\b(c?x|c?y)="([-\d.]+)"/g)) {
        expect(Number(coordinate)).toBeGreaterThanOrEqual(0)
        expect(Number(coordinate)).toBeLessThanOrEqual(axis.endsWith('x') ? 400 : 200)
      }
    }
  }
})

it('decomposes a target uniquely in the two fixed non-collinear directions', () => {
  for (const x of [-3, 0, 2, 5]) {
    for (const y of [-2, 0, 2]) {
      const lambda = drag('vectorBasis', 200 + 25 * x, 100 - 25 * y, y)
      expect(lambda).toBe(x - y)
      if (Math.abs(lambda) <= 3) {
        expect(draw('vectorBasis', lambda, y).facts).toContain('合向量 (' + x + ', ' + y + ')')
      }
    }
  }
  expect(draw('vectorBasis', 0, 0).svg).not.toContain('rotate(')
})

it('distinguishes a projected crossing from a shared spatial point', () => {
  expect(draw('spaceLines', 2, 90).facts).toContain('两线异面')
  expect(draw('spaceLines', 0, 90).facts).toContain('两线相交')
  expect(draw('spaceLines', 2, 0).facts).toContain('两线平行')
  expect(draw('spaceLines', 0, 0).facts).toContain('两线重合')
  expect(drag('spaceLines', 200, 58)).toBe(3)
})

it('checks line inclusion, parallelism, oblique crossings and perpendicularity', () => {
  expect(draw('linePlane', 0, 0).facts).toContain('直线在平面内')
  expect(draw('linePlane', 0, 1).facts).toContain('没有公共点')
  expect(draw('linePlane', 5, 2).facts).toContain('交点在图外')
  expect(draw('linePlane', 45, 1).facts).toContain('一个公共点')
  expect(draw('linePlane', 90, 0).facts).toContain('垂直')
  expect(draw('linePlane', 90, 2).facts).toContain('同时垂直于两条绿线')
  expect(drag('linePlane', 260, 48, 1)).toBeCloseTo(45)
  expect(drag('linePlane', 140, 168, 1)).toBeCloseTo(45)
})

it('fits every corner of the diagonal section on the circumsphere', () => {
  for (const height of [1, 3.25, 6, 7]) {
    const { svg, facts } = draw('sphereBox', height)
    const radius = Number(svg.match(/<circle[^>]+ r="([\d.]+)"/)?.[1])
    expect(radius ** 2).toBeCloseTo(50 ** 2 + (10 * height) ** 2)
    const diameter = Math.sqrt(3 ** 2 + 4 ** 2 + height ** 2)
    expect(Number(facts[2].split('≈ ')[1])).toBeCloseTo(diameter / 2, 3)
    expect(drag('sphereBox', 164, 100 - 10 * height)).toBe(height)
  }
})

it('reproduces the minimum stack count in the two-view puzzle without assuming a unique shape', () => {
  const matches = []
  for (let a = 1; a <= 4; a++) {
    for (let b = 1; b <= 4; b++) {
      const { facts } = draw('threeViews', a, b)
      expect(facts[2]).toBe('共 ' + (a + 2 + 3 + b) + ' 块')
      if (facts[0] === '正面 3、2' && facts[1] === '侧面 2、3') matches.push(facts[2])
    }
  }
  expect(matches).toEqual(['共 7 块', '共 8 块', '共 8 块', '共 9 块'])
  expect(drag('threeViews', 350, 100)).toBe(4)
})

it('clips the objective to the feasible polygon and detects both supporting vertices', () => {
  expect(draw('linearRegion', 0).facts).toContain('最小值 · (0, 0)')
  expect(draw('linearRegion', 31).facts).toContain('最大值 · (4, 3)')
  expect(draw('linearRegion', 31.5).facts).toContain('无可行点')
  expect(drag('linearRegion', 116, 110)).toBe(31)
  for (let z = 0; z <= 40; z += 0.5) {
    const { svg } = draw('linearRegion', z)
    const points = [...svg.matchAll(/<circle cx="([\d.]+)" cy="([\d.]+)" r="4.5"/g)]
    expect(points).toHaveLength(z > 31 ? 0 : z === 0 || z === 31 ? 1 : 2)
    for (const [, px, py] of points) {
      const x = (Number(px) - 36) / 20
      const y = (170 - Number(py)) / 20
      expect(4 * x + 5 * y).toBeCloseTo(z)
      expect(x + 2 * y).toBeLessThanOrEqual(10 + 1e-9)
      expect(2 * x + y).toBeLessThanOrEqual(11 + 1e-9)
      expect(Math.min(x, y)).toBeGreaterThanOrEqual(0)
    }
  }
})

it('uses area, not height, for the histogram frequency with unequal bin widths', () => {
  for (const middle of [0, 11, 40, 61, 80]) {
    const { svg, facts } = draw('histogram', middle)
    const rectangles = [...svg.matchAll(/<rect[^>]*width="([\d.]+)" height="([\d.]+)"/g)]
    expect(rectangles).toHaveLength(3)
    const area = rectangles.map(([, w, h]) => (Number(w) / 32) * (Number(h) / 680))
    expect(area[1]).toBeCloseTo(middle / 100)
    expect(area.reduce((a, b) => a + b)).toBeCloseTo(1)
    expect(facts[1]).toBe('高度 ' + middle / 400)
    expect(drag('histogram', 190, 164 - middle * 1.7)).toBeCloseTo(middle)
  }
})

it('averages the neighbors only when the textbook percentile position is integral', () => {
  for (const [p, expected] of [
    [1, 2],
    [20, 3],
    [59, 7],
    [60, 7.5],
    [61, 8],
    [80, 9.5],
    [99, 11],
  ]) {
    expect(draw('percentile', p).facts[2]).toBe('第 ' + p + ' 百分位数 = ' + expected)
    expect(drag('percentile', 20 + p * 3.6, 136)).toBeCloseTo(p)
  }
})

it('replays identical coin tosses and preserves cumulative counts when changing the sample size', () => {
  const first = draw('trialFrequency', 40)
  let previous = 0
  let movedAway = false
  for (let n = 1; n <= 100; n++) {
    const { facts } = draw('trialFrequency', n)
    const heads = Number(facts[0].split(' ')[1])
    expect([0, 1]).toContain(heads - previous)
    expect(Number(facts[1].split('≈ ')[1])).toBeCloseTo(heads / n, 3)
    if (n > 1 && Math.abs(heads / n - 0.5) > Math.abs(previous / (n - 1) - 0.5)) movedAway = true
    previous = heads
  }
  expect(movedAway).toBe(true)
  expect(draw('trialFrequency', 40)).toEqual(first)
  expect(drag('trialFrequency', 372, 96)).toBeCloseTo(100)
})
