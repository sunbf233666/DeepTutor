import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { MathPapers } from '@/components/learning/practice/MathPapers'
import { initI18n } from '@/i18n/init'
import * as api from '@/lib/practice-api'

vi.mock('@/lib/practice-api', () => ({
  getMathPapers: vi.fn(),
  getMathQuestions: vi.fn(),
  previewMathPaper: vi.fn(),
  saveMathPaper: vi.fn(),
  mathImageUrl: (id: number) => '/images/' + id,
}))
initI18n('en')

const topics = ['集合', '函数']
const paper = { id: 7, name: '北京卷', year: 2026, total: 2 }
const first = { number: 1, kind: '单选题', title: '集合题', tags: ['集合'] }
const second = { number: 2, kind: '解答题', title: '函数题', tags: ['函数', '集合'] }
const file = new File(['pdf'], '2026年高考数学（北京卷）.pdf', { type: 'application/pdf' })

beforeEach(() => {
  vi.resetAllMocks()
  vi.mocked(api.getMathPapers).mockResolvedValue({ papers: [paper], topics })
  vi.mocked(api.getMathQuestions).mockResolvedValue([
    { id: 10, ...first },
    { id: 11, ...second },
  ])
})

async function upload() {
  render(<MathPapers />)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Add paper' })).toBeEnabled())
  fireEvent.change(screen.getByLabelText('Choose a math PDF'), { target: { files: [file] } })
  await waitFor(() => expect(api.previewMathPaper).toHaveBeenCalledWith(file))
}

it('filters known originals separately from personal papers, even with the same displayed name', async () => {
  vi.mocked(api.getMathPapers).mockResolvedValue({
    papers: [
      { ...paper, gaokao: true },
      { ...paper, id: 8, gaokao: false },
    ],
    topics,
  })
  vi.mocked(api.getMathQuestions).mockImplementation(async id =>
    id === 7 ? [{ id: 10, ...first }] : [{ id: 11, ...second }]
  )
  const select = vi.fn()
  render(<MathPapers onPractice={select} />)
  await screen.findByAltText('集合题')
  fireEvent.click(screen.getByRole('button', { name: '个人上传 · 1 套' }))
  expect(await screen.findByAltText('函数题')).toBeVisible()
  expect(screen.queryByAltText('集合题')).not.toBeInTheDocument()
  expect(screen.queryByRole('option', { name: /高考 · 2026/ })).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '练这道题' }))
  expect(select).toHaveBeenCalledWith(second.tags, 11)
  fireEvent.click(screen.getByRole('button', { name: '高考原卷 · 1 套' }))
  expect(await screen.findByAltText('集合题')).toBeVisible()
  expect(screen.queryByRole('option', { name: /个人 · 2026/ })).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '全部 · 2 套' }))
  expect(screen.getAllByRole('option', { name: /北京卷/ })).toHaveLength(2)
  expect(screen.getByAltText('集合题')).toBeVisible()
})

it('requires a topic on each question and sends the reviewed primary tag first', async () => {
  vi.mocked(api.getMathPapers).mockResolvedValueOnce({ papers: [], topics })
  vi.mocked(api.previewMathPaper).mockResolvedValue({
    existing: null,
    questions: [
      { ...first, image: 'AQ==' },
      { ...second, image: 'Ag==', tags: [] },
    ],
  })
  vi.mocked(api.saveMathPaper).mockResolvedValue({ id: paper.id, created: 2 })
  await upload()
  const save = await screen.findByRole('button', { name: 'Import 2 questions' })
  expect(save).toBeDisabled()
  expect(screen.getByLabelText('Exam year')).toHaveValue(2026)
  expect(screen.getByLabelText('Paper name')).toHaveValue('北京卷')
  const select = screen.getByLabelText('Add topic to question 2')
  fireEvent.change(select, { target: { value: '集合' } })
  expect(save).toBeEnabled()
  fireEvent.change(select, { target: { value: '函数' } })
  fireEvent.click(screen.getByRole('button', { name: '函数' }))
  expect(screen.getByRole('button', { name: 'Primary · 函数' })).toBeInTheDocument()
  fireEvent.click(save)
  expect(api.saveMathPaper).toHaveBeenCalledWith(file, 2026, paper.name, [first.tags, second.tags])
  await screen.findByText('Added 2 questions.')
  await waitFor(() => expect(screen.getByAltText('函数题')).toHaveAttribute('src', '/images/11'))
  fireEvent.change(screen.getByLabelText('All topics'), { target: { value: '函数' } })
  expect(screen.queryByAltText('集合题')).not.toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('All topics'), { target: { value: '集合' } })
  expect(screen.getAllByRole('article')).toHaveLength(2)
})

it('submits optional local keys in question order and leaves written proofs blank', async () => {
  vi.mocked(api.previewMathPaper).mockResolvedValue({
    existing: null,
    questions: [
      { ...first, image: 'AQ==' },
      { ...second, image: 'Ag==' },
    ],
  })
  vi.mocked(api.saveMathPaper).mockResolvedValue({ id: paper.id, created: 2 })
  await upload()
  const key = await screen.findByLabelText('第 1 题个人参考答案')
  expect(screen.queryByLabelText('第 2 题个人参考答案')).not.toBeInTheDocument()
  fireEvent.change(key, { target: { value: ' B ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Import 2 questions' }))
  await screen.findByText('Added 2 questions.')
  expect(api.saveMathPaper).toHaveBeenCalledWith(
    file,
    2026,
    paper.name,
    [first.tags, second.tags],
    ['B', '']
  )
})

it('opens the existing paper on duplicate upload without submitting a new record', async () => {
  vi.mocked(api.getMathPapers).mockResolvedValueOnce({ papers: [], topics })
  vi.mocked(api.previewMathPaper).mockResolvedValue({ existing: paper.id, questions: [] })
  await upload()
  await screen.findByText('This paper is already in the bank.')
  expect(await screen.findByAltText('集合题')).toHaveAttribute('src', '/images/10')
  expect(api.saveMathPaper).not.toHaveBeenCalled()
})
