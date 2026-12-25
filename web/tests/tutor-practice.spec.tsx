import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { PracticePanel } from '@/components/learning/tutor/PracticePanel'
import type {
  Assessment,
  Correction,
  PracticePanelProps,
  TutorQuestion,
} from '@/components/learning/tutor/types'

vi.mock('@/lib/practice-api', () => ({
  mathImageUrl: (id: number) => '/images/' + id + '?dt_workspace=class',
}))

const question: TutorQuestion = {
  id: -1,
  title: '数列里的间隔',
  kind: '单选题',
  text: '从首项到第六项有几个间隔？',
  options: ['4', '5', '6', '7'],
  tags: ['等差数列', '数列通项'],
  source: 'drill',
  paper: '原创练习',
  number: 1,
  year: null,
  verified: true,
  tried: false,
}
const fill: TutorQuestion = {
  ...question,
  id: -2,
  title: '反推公差',
  text: '求公差。',
  number: 2,
  options: [],
  kind: '填空题',
}
const exam: TutorQuestion = {
  ...question,
  id: 25,
  title: '真题题图',
  source: 'curated',
  paper: '全国一卷',
  year: 2026,
  number: 3,
  text: '',
  options: [],
}
const own: TutorQuestion = {
  ...exam,
  id: 48,
  title: '月考题图',
  source: 'paper',
  paper: '月考',
  kind: '多选题',
  verified: false,
}
const result: Assessment = {
  question_id: -1,
  verdict: 'partial',
  feedback: '公差正确，注意间隔数。',
  source: 'model',
  steps: ['你正确计算了公差。', '从第 1 项到第 6 项只有五个间隔。'],
  next_hint: '写出前六项再数间隔。',
  changes: [
    { name: '等差数列', before: null, after: 67 },
    { name: '数列通项', before: 67, after: 50 },
  ],
  recommendation: { id: -2, topic: '等差数列', title: '反推公差', reason: '再练相邻项的关系。' },
}
type PanelProps = PracticePanelProps & { visible?: boolean }
function setup(overrides: Partial<PanelProps> = {}) {
  const props: PracticePanelProps = {
    questions: [question, fill, exam, own],
    topic: '等差数列',
    activeId: -1,
    submitting: false,
    onSelect: vi.fn(),
    onUploadPaper: vi.fn(),
    onModel: vi.fn(),
    onSubmit: vi.fn(async () => {}),
    onFollow: vi.fn(),
    model: { configured: true, vision: true, name: 'math-model', revision: 'model-revision' },
    assessment: null,
    ...overrides,
  }
  const view = render(<PracticePanel {...props} />)
  return {
    props,
    update: (delta: Partial<PanelProps>) => {
      Object.assign(props, delta)
      view.rerender(<PracticePanel {...props} />)
    },
    unmount: view.unmount,
  }
}

const button = (name: string | RegExp) => screen.getByRole('button', { name })
const steps = () => screen.getByRole('textbox', { name: '解题步骤' })
const change = (field: HTMLElement, value: string) => fireEvent.change(field, { target: { value } })
const submit = async (name = '提交作答') => {
  await act(async () => {
    fireEvent.click(button(name))
  })
}
const choose = (file: File) =>
  fireEvent.change(screen.getByLabelText('拍照或上传'), { target: { files: [file] } })
const photo = new File(['photo'], '解题过程.jpg', { type: 'image/jpeg' })
let revoke: (url: string) => void
beforeEach(() => {
  revoke = vi.fn()
  class PreviewURL extends URL {
    static createObjectURL() {
      return 'blob:preview'
    }
    static revokeObjectURL(url: string) {
      revoke(url)
    }
  }
  vi.stubGlobal('URL', PreviewURL)
})
afterEach(() => vi.unstubAllGlobals())

it('selects a default, navigates the current source and sends uploads to the paper workflow', () => {
  const { props, update } = setup({ activeId: null })
  expect(props.onSelect).toHaveBeenCalledWith(question.id)
  expect(screen.getByText(question.text)).toBeInTheDocument()
  update({ activeId: question.id })
  fireEvent.click(button('下一题'))
  expect(props.onSelect).toHaveBeenLastCalledWith(fill.id)
  update({ activeId: fill.id })
  expect(button('下一题')).toBeDisabled()
  change(screen.getByRole('combobox', { name: '切换练习题' }), '-1')
  expect(props.onSelect).toHaveBeenLastCalledWith(question.id)
  fireEvent.click(button(/精选真题/))
  expect(props.onSelect).toHaveBeenLastCalledWith(exam.id)
  update({ activeId: exam.id })
  expect(screen.getByRole('img', { name: exam.title })).toHaveAttribute(
    'src',
    '/images/25?dt_workspace=class'
  )
  expect(screen.getByRole('option', { name: /全国一卷/ })).toBeInTheDocument()
  expect(screen.getAllByRole('radio')).toHaveLength(4)
  fireEvent.click(button('添加试卷'))
  expect(props.onUploadPaper).toHaveBeenCalledOnce()
})

it('separates original exam items, checked items and personal uploads without double counting', () => {
  const archive = { ...own, id: 55, title: '高考题', gaokao: true }
  const { props, update } = setup({
    questions: [question, { ...exam, gaokao: true }, archive, own],
  })
  fireEvent.click(button(/高考原卷\s*1/))
  expect(props.onSelect).toHaveBeenLastCalledWith(55)
  update({ activeId: 55 })
  expect(screen.getAllByRole('option')).toHaveLength(1)
  expect(screen.getByRole('img', { name: '高考题' })).toBeVisible()
  fireEvent.click(button(/精选真题\s*1/))
  expect(props.onSelect).toHaveBeenLastCalledWith(25)
  fireEvent.click(button(/我的试卷\s*1/))
  expect(props.onSelect).toHaveBeenLastCalledWith(48)
})

it('has a usable empty state with an import action', () => {
  const { props } = setup({ activeId: null, questions: [] })
  expect(screen.getByText(/暂无练习/)).toBeInTheDocument()
  expect(props.onSelect).not.toHaveBeenCalled()
  fireEvent.click(button('添加试卷'))
  expect(props.onUploadPaper).toHaveBeenCalledOnce()
})

it('navigates challenges separately and keeps the original exercise draft', () => {
  const tried = { ...fill, id: -641, title: '已练进阶题', text: '进阶题甲', tried: true }
  const fresh = { ...fill, id: -652, title: '未练进阶题', text: '进阶题乙' }
  const archive = { ...own, id: 55, gaokao: true }
  const { props, update } = setup({ questions: [question, tried, fresh, exam, archive, own] })
  change(steps(), '先算公差')
  expect(button(/原创练习\s*1/)).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByText('进阶')).not.toBeInTheDocument()
  fireEvent.click(button(/进阶训练\s*2/))
  expect(props.onSelect).toHaveBeenLastCalledWith(fresh.id)
  update({ activeId: fresh.id })
  expect(button(/进阶训练/)).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByText('进阶')).toBeVisible()
  expect(screen.getByText(fresh.text)).toBeVisible()
  expect(screen.getAllByRole('option')).toHaveLength(2)
  expect(button('下一题')).toBeDisabled()
  expect(steps()).toHaveValue('')
  fireEvent.click(button('上一题'))
  expect(props.onSelect).toHaveBeenLastCalledWith(tried.id)
  update({ activeId: tried.id })
  expect(button('上一题')).toBeDisabled()
  fireEvent.click(button(/原创练习/))
  expect(props.onSelect).toHaveBeenLastCalledWith(question.id)
  update({ activeId: question.id })
  expect(steps()).toHaveValue('先算公差')
  expect(screen.getAllByRole('option')).toHaveLength(1)
  update({ submitting: true })
  expect(button(/进阶训练/)).toBeDisabled()
})

it('falls back to the question text and explains a failed crop', () => {
  setup({ activeId: exam.id, questions: [{ ...exam, text: '数列满足首项等于 5。' }] })
  fireEvent.error(screen.getByRole('img', { name: exam.title }))
  expect(screen.getByText('数列满足首项等于 5。')).toBeInTheDocument()
  expect(screen.getByRole('alert')).toHaveTextContent('题图加载失败')
  expect(screen.queryByRole('link')).not.toBeInTheDocument()
})

it('submits selected option plus steps locally without silently switching to a model', async () => {
  const { props } = setup()
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(button('提交作答')).toBeDisabled()
  expect(screen.queryByLabelText('拍照或上传')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('radio', { name: /B\s*5/ }))
  change(steps(), '  因为第六项减第一项。\n ')
  await submit()
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '因为第六项减第一项。\n答案：B',
    image: null,
    use_ai: false,
  })
})

it('offers rear-camera capture and keeps the photo available in the current review', async () => {
  const { props, update } = setup()
  expect(screen.queryByLabelText('拍摄解答图')).not.toBeInTheDocument()
  fireEvent.click(button('AI 诊断'))
  const camera = screen.getByLabelText('拍摄解答图')
  expect(camera).toHaveAttribute('capture', 'environment')
  expect(camera).toHaveAttribute('accept', 'image/*')
  fireEvent.change(camera, { target: { files: [photo] } })
  await submit('发送并诊断')
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '',
    image: photo,
    use_ai: true,
    model_revision: props.model.revision,
  })
  update({ assessment: result })
  fireEvent.click(screen.getByText('查看我的作答'))
  expect(screen.getByAltText('解答图预览')).toHaveAttribute('src', 'blob:preview')
  fireEvent.click(button('重新作答'))
  update({ assessment: null })
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
})

it('never carries a previous attachment into a newly selected AI service', async () => {
  const { props, update } = setup()
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  update({ model: { ...props.model, revision: 'new-revision' } })
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(button('提交作答')).toBeDisabled()
  fireEvent.click(button('AI 诊断'))
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  expect(button('发送并诊断')).toBeDisabled()
  change(steps(), '答案：B')
  await submit('发送并诊断')
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '答案：B',
    image: null,
    use_ai: true,
    model_revision: 'new-revision',
  })
})

it('blocks a duplicate submission while the first one is pending', async () => {
  let finish!: () => void
  const pending = new Promise<void>(resolve => {
    finish = resolve
  })
  const { props } = setup({ onSubmit: vi.fn(() => pending) })
  change(steps(), '答案：B')
  await submit()
  expect(steps()).toBeDisabled()
  expect(button('批改中…')).toBeDisabled()
  fireEvent.click(button('批改中…'))
  expect(props.onSubmit).toHaveBeenCalledOnce()
  await act(async () => {
    finish()
    await pending
  })
  expect(button('提交作答')).toBeEnabled()
})

it('keeps the final answer unambiguous for fill-ins and preserves pasted work', async () => {
  const { props } = setup({ activeId: fill.id })
  const answer = screen.getByRole('textbox', { name: '最终答案' })
  change(answer, '−3')
  change(steps(), 'd=−3\n答案：−3')
  expect(button('提交作答')).toBeDisabled()
  expect(screen.getByRole('alert')).toHaveTextContent('最终答案')
  change(answer, '')
  await submit()
  expect(props.onSubmit).toHaveBeenLastCalledWith({
    solution: 'd=−3\n答案：−3',
    image: null,
    use_ai: false,
  })
  change(answer, '-3')
  change(steps(), 'x'.repeat(5999))
  expect(button('提交作答')).toBeDisabled()
  expect(screen.getByRole('alert')).toHaveTextContent('6000')
})

it('allows multiple answer letters on unkeyed papers without promising local grades', async () => {
  const { props } = setup({ activeId: own.id })
  expect(screen.getByText(/不改变掌握度/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('checkbox', { name: 'C' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'A' }))
  await submit()
  expect(props.onSubmit).toHaveBeenCalledWith({ solution: '答案：AC', image: null, use_ai: false })
})

it('requires opt-in for each new question and only identifies the model by name', async () => {
  const { props, update } = setup()
  fireEvent.click(button('AI 诊断'))
  expect(screen.getByText('math-model')).toBeInTheDocument()
  expect(document.body.innerHTML).not.toContain(props.model.revision)
  choose(photo)
  expect(screen.getByAltText('解答图预览')).toHaveAttribute('src', 'blob:preview')
  await submit('发送并诊断')
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '',
    image: photo,
    use_ai: true,
    model_revision: props.model.revision,
  })
  update({ activeId: fill.id })
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(button('提交作答')).toBeDisabled()
})

it('does not send a photo when switching back to local review', async () => {
  const { props } = setup()
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  fireEvent.click(button('本地核对'))
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(button('提交作答')).toBeDisabled()
  change(steps(), '答案：B')
  await submit()
  expect(props.onSubmit).toHaveBeenCalledWith({ solution: '答案：B', image: null, use_ai: false })
})

it('rejects unsupported and oversized photos, clears stale files, and removes previews', () => {
  setup()
  fireEvent.click(button('AI 诊断'))
  choose(new File(['not-photo'], 'notes.pdf', { type: 'application/pdf' }))
  expect(screen.getByRole('alert')).toHaveTextContent('8 MB')
  expect(button('发送并诊断')).toBeDisabled()
  choose(photo)
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  fireEvent.click(button('移除解答图'))
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  choose(new File([new Uint8Array(8 * 1024 * 1024 + 1)], 'large.jpg', { type: 'image/jpeg' }))
  expect(screen.getByRole('alert')).toHaveTextContent('8 MB')
  expect(button('发送并诊断')).toBeDisabled()
})

it('stays local without a model or if an exam crop needs vision, and resets consent on a model change', () => {
  const { props, update } = setup()
  fireEvent.click(button('AI 诊断'))
  update({ model: { ...props.model, revision: 'new-revision' } })
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  update({ model: { ...props.model, vision: false } })
  fireEvent.click(button('AI 诊断'))
  expect(screen.queryByLabelText('拍照或上传')).not.toBeInTheDocument()
  update({ activeId: exam.id })
  expect(screen.getByText(/请切换到支持图片的模型/)).toBeVisible()
  fireEvent.click(button('AI 诊断'))
  expect(props.onModel).toHaveBeenCalledOnce()
  update({
    activeId: question.id,
    model: { configured: false, vision: false, name: '', revision: '' },
  })
  expect(screen.getByText(/请先配置大模型 API/)).toBeVisible()
  fireEvent.click(button('配置大模型 API'))
  fireEvent.click(button('AI 诊断'))
  expect(props.onModel).toHaveBeenCalledTimes(3)
  expect(props.onSubmit).not.toHaveBeenCalled()
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
})

it('preserves work and offers a retry on transport errors; ignores stale feedback', async () => {
  const { props, update } = setup({
    onSubmit: vi.fn().mockRejectedValueOnce(new Error('已断开连接')),
  })
  change(steps(), '答案：B')
  await submit()
  expect(screen.getByRole('alert')).toHaveTextContent('已断开连接')
  expect(steps()).toHaveValue('答案：B')
  update({ assessment: { ...result, question_id: fill.id }, submitting: true })
  expect(screen.queryByText(result.feedback)).not.toBeInTheDocument()
  expect(button('批改中…')).toBeDisabled()
  expect(button('下一题')).toBeDisabled()
  update({ submitting: false })
  await submit()
  expect(props.onSubmit).toHaveBeenCalledTimes(2)
})

it('displays step feedback, every mastery change, the next recommendation and a clean retry', () => {
  const { props, update } = setup()
  change(steps(), 'd=3')
  update({ assessment: result })
  expect(screen.getByText('部分正确')).toHaveFocus()
  expect(screen.getAllByRole('listitem')).toHaveLength(2)
  expect(screen.getByText(result.steps[1])).toBeInTheDocument()
  expect(screen.getByText(result.next_hint)).toBeInTheDocument()
  const progress = within(screen.getByRole('group', { name: '掌握度变化' }))
  expect(progress.getByText('待测')).toBeInTheDocument()
  expect(progress.getByText('50%')).toBeInTheDocument()
  expect(progress.getAllByText('67%')).toHaveLength(2)
  fireEvent.click(button('练推荐题'))
  expect(props.onFollow).toHaveBeenCalledWith(result.recommendation)
  fireEvent.click(button('重新作答'))
  expect(props.onSelect).toHaveBeenCalledWith(question.id)
  update({ assessment: null })
  expect(steps()).toHaveValue('')
  expect(button('提交作答')).toBeDisabled()
})

it('lets students complete ungraded work without inventing mastery changes', () => {
  const { update } = setup()
  change(steps(), '先找相邻两项之差')
  update({
    assessment: {
      ...result,
      verdict: 'ungraded',
      source: 'ungraded',
      changes: [],
      recommendation: null,
      steps: [],
    },
  })
  expect(screen.queryByRole('group', { name: '掌握度变化' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: '练推荐题' })).not.toBeInTheDocument()
  fireEvent.click(button('补充作答'))
  update({ assessment: null })
  expect(steps()).toHaveValue('先找相邻两项之差')
})

it('keeps only unfinished answers in memory, separately for each question and skill', () => {
  const { update } = setup()
  fireEvent.click(screen.getByRole('radio', { name: /B\s*5/ }))
  change(steps(), '从第一项开始数')
  update({ activeId: fill.id })
  expect(steps()).toHaveValue('')
  change(screen.getByRole('textbox', { name: '最终答案' }), '2/3')
  change(steps(), '两项作差')
  update({ activeId: question.id, topic: '数列通项' })
  expect(steps()).toHaveValue('')
  expect(screen.getByRole('radio', { name: /B\s*5/ })).not.toBeChecked()
  change(steps(), '写递推关系')
  update({ topic: '等差数列' })
  expect(steps()).toHaveValue('从第一项开始数')
  expect(screen.getByRole('radio', { name: /B\s*5/ })).toBeChecked()
  update({ assessment: result })
  update({ activeId: fill.id, assessment: null })
  expect(screen.getByRole('textbox', { name: '最终答案' })).toHaveValue('2/3')
  expect(steps()).toHaveValue('两项作差')
  update({ activeId: question.id })
  expect(steps()).toHaveValue('')
  expect(button('提交作答')).toBeDisabled()
  update({ topic: '数列通项' })
  expect(steps()).toHaveValue('写递推关系')
})

it('releases photo previews on leaving and requires fresh consent on returning to a draft', async () => {
  const { props, update, unmount } = setup()
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  update({ activeId: fill.id })
  expect(revoke).toHaveBeenCalledOnce()
  fireEvent.click(button('AI 诊断'))
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  update({ activeId: question.id })
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByText(/未提交的照片/)).toBeVisible()
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  expect(button('提交作答')).toBeDisabled()
  expect(props.onSubmit).not.toHaveBeenCalled()
  fireEvent.click(button('AI 诊断'))
  expect(screen.getByAltText('解答图预览')).toHaveAttribute('src', 'blob:preview')
  await submit('发送并诊断')
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '',
    image: photo,
    use_ai: true,
    model_revision: props.model.revision,
  })
  unmount()
  expect(revoke).toHaveBeenCalledTimes(2)
})

it('does not attach a restored photo on local submission or revive it for a different model', async () => {
  const { props, update } = setup()
  change(steps(), 'd=1')
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  update({ activeId: fill.id })
  update({ activeId: question.id })
  await submit()
  expect(props.onSubmit).toHaveBeenCalledWith({ solution: 'd=1', image: null, use_ai: false })
  update({ activeId: fill.id, model: { ...props.model, name: 'another-model' } })
  update({ activeId: question.id })
  expect(steps()).toHaveValue('d=1')
  fireEvent.click(button('AI 诊断'))
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
})

it('forgets photos on inactive questions after switching away and back to the same model', () => {
  const { props, update } = setup()
  const original = props.model
  change(steps(), '先数间隔')
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  update({ activeId: fill.id })
  update({ model: { ...original, revision: 'new-revision' } })
  update({ model: original })
  update({ activeId: question.id })
  expect(steps()).toHaveValue('先数间隔')
  expect(button('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(screen.queryByText(/未提交的照片/)).not.toBeInTheDocument()
  fireEvent.click(button('AI 诊断'))
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
})

it('drops the blob URL while another panel is visible and only submits after an explicit click', async () => {
  const { props, update } = setup()
  fireEvent.click(button('AI 诊断'))
  choose(photo)
  update({ visible: false })
  expect(revoke).toHaveBeenCalledWith('blob:preview')
  expect(screen.queryByAltText('解答图预览')).not.toBeInTheDocument()
  expect(button('发送并诊断')).toBeDisabled()
  update({ visible: true })
  expect(screen.getByAltText('解答图预览')).toBeVisible()
  expect(props.onSubmit).not.toHaveBeenCalled()
  await submit('发送并诊断')
  expect(props.onSubmit).toHaveBeenCalledWith({
    solution: '',
    image: photo,
    use_ai: true,
    model_revision: props.model.revision,
  })
})

const fix: Correction = {
  id: 'check-1',
  revision: 0,
  stage: 'repair',
  topic: '等差数列',
  method: '数清间隔',
  origin: 'reviewed',
  prompt: '首项之后增加了几次？',
  quote: '用了六次',
  quote_source: 'image',
  repair_errors: 0,
  transfer_errors: 0,
  feedback: '请先订正这一行',
  reteach: '',
  work_label: '',
  history: [],
  change: null,
}
function reviewFor(correction: Correction): Assessment {
  return { ...result, verdict: 'incorrect', steps: [], correction }
}

it('gates choices behind an exact repair and completely new transfer with a separate working field', async () => {
  const onCheck = vi.fn().mockResolvedValue(undefined)
  const { update, props } = setup({
    assessment: reviewFor(fix),
    onCheck,
    savedSolution: '先前的作答',
  })
  expect(screen.getByText('先前的作答')).toBeInTheDocument()
  expect(screen.getByText('用了六次')).toBeInTheDocument()
  expect(screen.queryByText(/练推荐题|重新作答/)).toBeNull()
  expect(button('检查这一步')).toBeDisabled()
  change(screen.getByLabelText('这一步的答案'), '5')
  await submit('检查这一步')
  expect(onCheck).toHaveBeenCalledWith({
    id: fix.id,
    revision: 0,
    action: 'submit',
    answer: '5',
    working: '',
  })
  const transfer: Correction = {
    ...fix,
    stage: 'transfer',
    prompt: '从第 3 站到第 9 站用了多久？',
    revision: 1,
    work_label: '经历几个间隔',
  }
  update({ assessment: reviewFor(transfer) })
  expect(screen.queryByText('用了六次')).toBeNull()
  change(screen.getByLabelText('换题答案'), '42')
  expect(button('检验新题')).toBeDisabled()
  change(screen.getByLabelText('经历几个间隔'), '9')
  await submit('检验新题')
  expect(onCheck).toHaveBeenLastCalledWith({
    id: fix.id,
    revision: 1,
    action: 'submit',
    answer: '42',
    working: '9',
  })
  update({
    assessment: reviewFor({
      ...transfer,
      stage: 'reteach',
      revision: 2,
      transfer_errors: 1,
      prompt: '',
      reteach: '先减起点编号',
      feedback: '结果对了，但间隔还没对',
    }),
  })
  expect(screen.getByText('先减起点编号')).toBeInTheDocument()
  expect(screen.queryByLabelText('换题答案')).toBeNull()
  await submit('换一道新题再测')
  expect(onCheck).toHaveBeenLastCalledWith({
    id: fix.id,
    revision: 2,
    action: 'next',
    answer: '',
    working: '',
  })
  update({ assessment: reviewFor({ ...transfer, revision: 3, prompt: '新题面' }) })
  expect(screen.getByLabelText('经历几个间隔')).toHaveValue('')
  expect(screen.getByLabelText('换题答案')).toHaveValue('')
  update({
    assessment: reviewFor({
      ...transfer,
      stage: 'passed',
      revision: 4,
      change: { name: '等差数列', before: 33, after: 50 },
    }),
  })
  expect(screen.getByText(/换题通过.*33% → 50%/)).toBeInTheDocument()
  await submit('回原题独立订正')
  expect(props.onSelect).toHaveBeenCalledWith(-1)
})

it('retains an invalid input for correction and does not call a provider when practising', async () => {
  const onCheck = vi.fn().mockRejectedValue(new Error('只填准确数值'))
  const onStudy = vi.fn()
  const { props, update } = setup({ assessment: reviewFor(fix), onCheck, onStudy })
  change(screen.getByLabelText('这一步的答案'), '1/0')
  await submit('检查这一步')
  expect(screen.getByRole('alert')).toHaveTextContent('只填准确数值')
  expect(screen.getByLabelText('这一步的答案')).toHaveValue('1/0')
  expect(props.onSubmit).not.toHaveBeenCalled()
  update({ assessment: reviewFor({ ...fix, stage: 'review', revision: 6, transfer_errors: 2 }) })
  expect(screen.getByText('这一步还需要巩固')).toBeInTheDocument()
  await submit('回知识卡补学')
  expect(onStudy).toHaveBeenCalledOnce()
})
