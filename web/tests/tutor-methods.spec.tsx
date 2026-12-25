import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { WorkedMethods } from '@/components/learning/tutor/WorkedMethods'
import { MathText } from '@/components/learning/tutor/MathText'
import { findGuide, methodKey } from '@/components/learning/tutor/course'
import { checkMethod } from '@/components/learning/tutor/requests'

vi.mock('@/components/learning/tutor/requests', () => ({ checkMethod: vi.fn() }))

const slide = {
  title: '错位相减 · 求 k·2ᵏ 的和',
  cue: '遇到差比数列',
  formulas: ['$S_n=(n-1)2^{n+1}+2$'],
  problem: '求前四项和',
  steps: ['先抄一遍', '乘以公比', '同幂对齐'],
  trap: '保留尾项',
  prompt: '第六项为止呢？',
  aliases: ['错位相减', 'x2^x'],
  question_id: -501,
}
const other = {
  ...slide,
  title: '裂项相消 · 相邻分母',
  cue: '分母相乘',
  aliases: ['裂项'],
  question_id: -46,
}
const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))

it('recognizes a method inside a learning goal and prefers the most specific name', () => {
  const second = { ...slide, title: '二次错位相减 · 平方乘等比', aliases: ['x^2*2^x'] }
  const all = [other, slide, second]
  expect(findGuide(all, '我是高二的，想学错位相减')).toBe(1)
  expect(findGuide(all, '高二，x × 2^{x} 怎么求和？')).toBe(1)
  expect(findGuide(all, '高二，再学二次错位相减')).toBe(2)
  expect(findGuide(all, 'x²·2ˣ')).toBe(2)
  expect(findGuide(all, '想学数列')).toBe(-1)
})

it('opens by expression, checks against the server, and resets the draft when the method changes', async () => {
  const pick = vi.fn()
  render(
    <WorkedMethods topic="数列求和" guides={[other, slide]} query=" x × 2^{x} " practice={pick} />
  )
  expect(methodKey('X*2^X')).toEqual('x2x')
  expect(screen.getByText(slide.cue)).toBeTruthy()
  expect(screen.queryByText(slide.steps[1])).toBeNull()
  click('下一步 · 2 / 3')
  expect(screen.getByText(slide.steps[1])).toBeTruthy()
  click('展开全部步骤')
  expect(screen.getByText(slide.steps[2])).toBeTruthy()
  click('收起推导，自己重算')
  expect(screen.queryByText(slide.steps[0])).toBeNull()
  vi.mocked(checkMethod)
    .mockResolvedValueOnce({ correct: false, feedback: '核对指数' })
    .mockResolvedValueOnce({ correct: true, feedback: '代入即可' })
  const answer = screen.getByLabelText('自测答案')
  fireEvent.change(answer, { target: { value: ' 644 ' } })
  click('核对答案')
  expect(await screen.findByText('核对指数')).toBeTruthy()
  expect(checkMethod).toHaveBeenCalledWith('数列求和', slide.title, '644')
  fireEvent.change(answer, { target: { value: '642' } })
  click('核对答案')
  expect(await screen.findByText(/答对了/)).toBeTruthy()
  click('去题库练这个方法')
  expect(pick).toHaveBeenCalledWith(-501)
  click('裂项相消')
  expect((screen.getByLabelText('自测答案') as HTMLInputElement).value).toBe('')
  expect(screen.queryByText(/答对了/)).toBeNull()
  expect(screen.queryByLabelText('错位相减演示')).toBeNull()
})

it('aligns equal powers, keeps the tail and divides by the correct q−1', () => {
  render(<WorkedMethods topic="数列求和" guides={[slide]} query="" practice={vi.fn()} />)
  const table = within(screen.getByRole('table', { name: '相同幂的系数' }))
  click('乘 2，向右对齐')
  expect(table.getAllByRole('row')[2].textContent).toBe('2S—1234')
  click('逐列相减')
  expect(table.getAllByRole('row')[3].textContent).toBe('2S − S−1−1−1−1+4')
  expect(screen.getByText('S = (128 − 30) ÷ 1 = 98')).toBeTruthy()
  fireEvent.change(screen.getByLabelText(/公比 q/), { target: { value: '3' } })
  expect(screen.getByText('S = (972 − 120) ÷ 2 = 426')).toBeTruthy()
  for (let n = 2; n <= 7; n++) {
    fireEvent.change(screen.getByLabelText(/项数 n/), { target: { value: String(n) } })
    for (let q = 2; q <= 4; q++) {
      fireEvent.change(screen.getByLabelText(/公比 q/), { target: { value: String(q) } })
      const sum = Array.from({ length: n }, (_, i) => (i + 1) * q ** (i + 1)).reduce(
        (a, b) => a + b,
        0
      )
      expect(screen.getByText(new RegExp('÷ ' + (q - 1) + ' = ' + sum + '$'))).toBeTruthy()
    }
  }
})

it('renders local formulas without activating arbitrary markup, links or image commands', () => {
  const { container } = render(
    <MathText
      text={
        '<img src=x> $\\frac{3}{5}$ $\\href{https://example.invalid}{open}$ $\\includegraphics{https://example.invalid}$'
      }
    />
  )
  expect(container.querySelector('math')).toBeTruthy()
  expect(container.querySelector('a,img')).toBeNull()
  expect(container.textContent).toContain('<img src=x>')
})
