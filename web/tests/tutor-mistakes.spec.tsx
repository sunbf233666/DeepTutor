import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { Mistake } from '@/components/learning/tutor/course'
import { Mistakes } from '@/components/learning/tutor/Mistakes'

const pending: Mistake = {
  id: -4,
  title: '符号交替的数列',
  topic: '等比数列',
  feedback: '公比为负，奇数次幂应为负。',
  corrected: false,
  misses: 3,
}
const corrected: Mistake = {
  id: 98,
  title: '求双曲线的离心率',
  topic: '双曲线标准方程',
  feedback: '漏掉了平方根。',
  corrected: true,
  misses: 1,
}
const button = (name: RegExp) => screen.getByRole('button', { name })
const search = (value: string) =>
  fireEvent.change(screen.getByRole('searchbox', { name: '搜索错题' }), { target: { value } })

it('starts with pending items and keeps the exercise ID and topic when retrying either status', () => {
  const practice = vi.fn()
  render(<Mistakes items={[corrected, pending]} onPractice={practice} />)
  expect(screen.getByRole('article', { name: '错题回顾' })).toBeVisible()
  expect(button(/^待订正 1/)).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByText('错 3 次')).toBeVisible()
  expect(screen.queryByText(corrected.title)).not.toBeInTheDocument()
  fireEvent.click(button(/^去订正 · 符号交替的数列/))
  expect(practice).toHaveBeenLastCalledWith(pending.topic, pending.id)
  fireEvent.click(button(/^已订正 1/))
  expect(screen.getByText('错 1 次')).toBeVisible()
  expect(screen.getByText(/上次失分时的反馈/)).toBeVisible()
  expect(screen.queryByText(pending.title)).not.toBeInTheDocument()
  fireEvent.click(button(/^再练一次/))
  expect(practice).toHaveBeenLastCalledWith(corrected.topic, corrected.id)
})

it('searches by topic and title across both statuses without matching private feedback', () => {
  render(<Mistakes items={[pending, corrected]} onPractice={vi.fn()} />)
  search('等比 交替')
  expect(screen.getByText(pending.title)).toBeVisible()
  expect(button(/^已订正 0/)).toBeVisible()
  search('双曲线标准方程')
  expect(screen.getByRole('status')).toHaveTextContent('没有匹配')
  fireEvent.click(button(/^已订正 1/))
  expect(screen.getByText(corrected.title)).toBeVisible()
  search('平方根')
  expect(screen.getByRole('status')).toHaveTextContent('没有匹配')
  search('离心率')
  expect(screen.getByText(corrected.title)).toBeVisible()
})

it('expands just one long comment, collapses it again and skips controls for short comments', () => {
  const feedback = '先统一角度单位。'.repeat(12) + '最后检查象限。'
  render(
    <Mistakes
      items={[
        { ...pending, feedback },
        { ...corrected, corrected: false },
      ]}
      onPractice={vi.fn()}
    />
  )
  const [first, second] = screen.getAllByRole('listitem')
  expect(first).not.toHaveTextContent('最后检查象限。')
  expect(within(second).queryByRole('button', { name: /展开反馈/ })).not.toBeInTheDocument()
  const toggle = button(/^展开反馈/)
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  fireEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'true')
  expect(document.getElementById(toggle.getAttribute('aria-controls')!)).toHaveTextContent(feedback)
  fireEvent.click(button(/^收起反馈/))
  expect(first).not.toHaveTextContent('最后检查象限。')
})

it('shows more items in batches and resets the visible batch after search or switching status', () => {
  const items = Array.from({ length: 12 }, (_, i) => ({
    ...pending,
    id: -i - 1,
    title: '练习 ' + i,
  }))
  render(<Mistakes items={[...items, corrected]} onPractice={vi.fn()} />)
  expect(screen.getAllByRole('listitem')).toHaveLength(5)
  fireEvent.click(button(/^查看更多 · 还剩 7 题/))
  expect(screen.getAllByRole('listitem')).toHaveLength(10)
  search('练习')
  expect(screen.getAllByRole('listitem')).toHaveLength(5)
  fireEvent.click(button(/^查看更多/))
  fireEvent.click(button(/^查看更多/))
  expect(screen.getAllByRole('listitem')).toHaveLength(12)
  expect(screen.queryByRole('button', { name: /^查看更多/ })).not.toBeInTheDocument()
  fireEvent.click(button(/^已订正/))
  fireEvent.click(button(/^待订正/))
  expect(screen.getAllByRole('listitem')).toHaveLength(5)
})

it('distinguishes an empty history from the last mistake being corrected', () => {
  const { rerender } = render(<Mistakes items={[]} onPractice={vi.fn()} />)
  expect(screen.getByText('暂无错题')).toBeVisible()
  expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  rerender(<Mistakes items={[corrected]} onPractice={vi.fn()} />)
  expect(screen.getByRole('status')).toHaveTextContent('所有错题都已订正')
  fireEvent.click(button(/^已订正 1/))
  expect(screen.getByText(corrected.title)).toBeVisible()
})
