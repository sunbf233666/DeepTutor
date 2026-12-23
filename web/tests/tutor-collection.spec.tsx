import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { Collection } from '@/components/learning/tutor/Collection'
import type { Topic } from '@/components/learning/tutor/course'
import type { TutorQuestion } from '@/components/learning/tutor/types'

const first: Topic = {
  name: '等差数列',
  chapter: '数列',
  book: '选择性必修第二册',
  count: 2,
  attempts: 1,
  mastery: 65,
  has_note: false,
}
const topics: Topic[] = [
  first,
  { ...first, name: '数列通项', mastery: 38 },
  { ...first, name: '前n项和', mastery: 0 },
  { ...first, name: '切线方程', chapter: '导数', mastery: null, attempts: 0 },
]
const drill: TutorQuestion = {
  id: -1,
  source: 'drill',
  kind: '填空题',
  title: '由两项求公差',
  text: '求第六项',
  tags: ['等差数列'],
  number: 1,
  paper: '原创练习',
  year: null,
  options: [],
  verified: true,
  tried: false,
}
const curated: TutorQuestion = {
  ...drill,
  id: 8,
  source: 'curated',
  title: '灯塔分组问题',
  text: '',
  tags: ['等差数列', '数列通项', '前n项和'],
  year: 2026,
  paper: '全国一卷',
  number: 7,
  tried: true,
}
const items: TutorQuestion[] = [
  drill,
  curated,
  { ...drill, id: -2, tags: ['对数函数', '切线方程'], title: '曲线上的切线', text: '求切线斜率' },
  { ...drill, id: -3, tags: ['对数函数'], title: '其他年级' },
  { ...curated, id: 9, source: 'paper', title: '私人练习卷' },
]
function setup(busy = false, rows = items) {
  const onPractice = vi.fn()
  render(<Collection items={rows} topics={topics} onPractice={onPractice} busy={busy} />)
  return onPractice
}
const button = (name: RegExp) => screen.getByRole('button', { name })
const search = (value: string) =>
  fireEvent.change(screen.getByRole('searchbox'), { target: { value } })

it('shows only eligible original and curated items and opens the first in-grade topic without preloading images', () => {
  const practice = setup()
  expect(screen.getByRole('status')).toHaveTextContent('共 3 题')
  expect(screen.queryByText('私人练习卷')).not.toBeInTheDocument()
  expect(screen.queryByText('其他年级')).not.toBeInTheDocument()
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
  expect(button(/^原创训练/)).toHaveTextContent('2')
  expect(button(/^精选真题/)).toHaveTextContent('1')
  fireEvent.click(button(/^曲线上的切线/))
  expect(practice).toHaveBeenCalledWith('切线方程', -2)
  fireEvent.click(button(/^精选真题/))
  expect(screen.getAllByRole('listitem')).toHaveLength(1)
  expect(screen.getByText('2026 · 全国一卷 · 第 7 题')).toBeVisible()
  fireEvent.click(button(/^灯塔分组问题/))
  expect(practice).toHaveBeenLastCalledWith('等差数列', 8)
  fireEvent.click(button(/^按数列通项/))
  expect(practice).toHaveBeenLastCalledWith('数列通项', 8)
})

it('intersects untried and weak filters, excluding unmeasured topics and the 65% boundary', () => {
  const practice = setup()
  fireEvent.click(button(/^薄弱 1/))
  expect(screen.getAllByRole('listitem')).toHaveLength(1)
  fireEvent.click(button(/^灯塔分组问题/))
  expect(practice).toHaveBeenCalledWith('前n项和', 8)
  fireEvent.click(button(/^未练 2/))
  expect(screen.getByRole('status')).toHaveTextContent('共 0 题')
  fireEvent.click(button(/^清除筛选/))
  fireEvent.click(button(/^未练 2/))
  expect(screen.queryByText('灯塔分组问题')).not.toBeInTheDocument()
  expect(screen.getAllByRole('listitem')).toHaveLength(2)
})

it('searches by source, year, question text and secondary topic, and filters by textbook chapter', () => {
  const practice = setup()
  search('2026 全国一卷 数列通项')
  fireEvent.click(button(/^灯塔分组问题/))
  expect(practice).toHaveBeenCalledWith('数列通项', 8)
  search('第六项')
  expect(screen.getAllByRole('listitem')).toHaveLength(1)
  expect(screen.getByText('由两项求公差')).toBeVisible()
  search('')
  fireEvent.change(screen.getByRole('combobox'), { target: { value: '选择性必修第二册 · 导数' } })
  expect(screen.getAllByRole('listitem')).toHaveLength(1)
  expect(screen.getByText('曲线上的切线')).toBeVisible()
})

it('disables all practice actions while busy', () => {
  const practice = setup(true, [curated])
  for (const action of within(screen.getByRole('listitem')).getAllByRole('button')) {
    expect(action).toBeDisabled()
    fireEvent.click(action)
  }
  expect(practice).not.toHaveBeenCalled()
})

it('distinguishes an empty grade from a topic without measured weaknesses', () => {
  const { rerender } = render(
    <Collection items={[]} topics={topics} onPractice={vi.fn()} busy={false} />
  )
  expect(screen.getByText(/本年级暂无精选题目/)).toBeVisible()
  rerender(<Collection items={[drill]} topics={topics} onPractice={vi.fn()} busy={false} />)
  fireEvent.click(button(/^薄弱 0/))
  expect(screen.getByText(/没有掌握度低于 65%/)).toBeVisible()
})

it('keeps large collections compact and restarts the result window on search', () => {
  setup(
    false,
    Array.from({ length: 13 }, (_, i) => ({ ...drill, id: -i - 1 }))
  )
  expect(screen.getAllByRole('listitem')).toHaveLength(10)
  fireEvent.click(button(/^再看 3 题/))
  expect(screen.getAllByRole('listitem')).toHaveLength(13)
  search('等差')
  expect(screen.getAllByRole('listitem')).toHaveLength(10)
})
