import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { TutorPage } from '@/components/learning/tutor/TutorPage'
import type { Course, Snapshot } from '@/components/learning/tutor/course'
import { initI18n } from '@/i18n/init'
import * as api from '@/components/learning/tutor/requests'

vi.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(window.location.search),
}))
vi.mock('@/components/learning/tutor/requests', () => ({
  getCourse: vi.fn(),
  getTutorModel: vi.fn(),
  saveTutorModel: vi.fn(),
  createCourse: vi.fn(),
  tutorChat: vi.fn(),
  noteUpdate: vi.fn(),
  submitAttempt: vi.fn(),
  downloadVault: vi.fn(),
  syncVault: vi.fn(),
  textbookUrl: (topic: string, page: number) => '/textbook/' + topic + '#page=' + page,
}))
vi.mock('@/lib/practice-api', () => ({
  getMathPapers: async () => ({
    papers: [{ id: 1, name: '小测', year: 2026, total: 1 }],
    topics: ['等差数列'],
  }),
  getMathQuestions: async () => [
    { id: 9, number: 1, title: '新试题', kind: '单选题', tags: ['等差数列'] },
  ],
  mathImageUrl: (id: number) => '/images/' + id,
  previewMathPaper: vi.fn(),
  saveMathPaper: vi.fn(),
}))

initI18n('en')
const model = { configured: true, vision: true, revision: 'private-revision', name: 'tutor-test' }
const local = { configured: false, name: '', revision: '', vision: false }
const options = [{ id: 'private-id', name: 'tutor-test', vision: true }]
const available = { model: local, options, selected: '', admin: false }
const enabled = { ...available, model, selected: options[0].id }
const bank = { drill: 2, paper: 1, curated: 0 }
const first = {
  name: '等差数列',
  chapter: '数列',
  book: '选择性必修第二册',
  count: 2,
  has_note: false,
  attempts: 0,
  mastery: null,
}
const second = { ...first, name: '等比数列', count: 1 }
const lesson = {
  summary: '相邻两项的差相等',
  formula: 'aₙ=a₁+(n−1)d',
  example: '1, 3, 5',
  pitfall: '注意间隔数',
  lab: 'arithmetic',
}
const q = {
  id: -1,
  kind: '单选题',
  tags: ['等差数列'],
  title: '算间隔',
  text: '模拟题干',
  options: ['选项甲', '选项乙'],
  source: 'drill',
  paper: '原创',
  number: 1,
  year: null,
  verified: true,
  tried: false,
} as const
function example(): Course {
  return {
    bank,
    model,
    profile: { grade: '高二', goal: '我读高二' },
    topics: [first, second],
    current: { ...first, lesson, page: 17, note: '' },
    questions: [
      { ...q, tags: [...q.tags], options: [...q.options] },
      {
        ...q,
        id: 9,
        source: 'paper',
        tags: [...q.tags],
        options: [],
        verified: false,
        year: 2026,
        paper: '小测',
        text: '',
      },
    ],
    collection: [{ ...q, tags: [...q.tags], options: [...q.options] }],
    history: [],
    recommendation: null,
    mistakes: [],
    attempts: [],
    recent: [],
    vault: { entry: '00 数学学习地图.md', path: 'C:/test', knowledge_base: '数学学习库' },
  }
}
let state: Snapshot
const btn = (name: string) => screen.getByRole('button', { name })
const click = (name: string) => fireEvent.click(btn(name))
beforeEach(() => {
  vi.resetAllMocks()
  window.history.replaceState(null, '', '/learning/tutor?dt_workspace=class')
  state = example()
  vi.mocked(api.getCourse).mockImplementation(async () => state)
  vi.mocked(api.createCourse).mockImplementation(async () => example())
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute('open')
  }
})
it('builds a course from a sentence, links the right page and preserves workspace scope', async () => {
  state = { bank, model, profile: null }
  render(<TutorPage />)
  await screen.findByText('生成学习地图')
  const input = screen.getByLabelText('说说你的年级和学习目标')
  expect(input).toHaveAttribute('placeholder', '我读高二，想用掷骰子理解条件概率')
  fireEvent.click(screen.getByRole('button', { name: /立体几何\s*空间距离/ }))
  expect(input).toHaveValue('高二，想用点到平面的例子理解空间距离')
  fireEvent.change(input, { target: { value: '高二复习等差数列' } })
  click('生成学习地图')
  await screen.findByText('相邻两项的差相等')
  expect(api.createCourse).toHaveBeenCalledWith('高二复习等差数列')
  expect(screen.getByRole('link', { name: '教材原页 · PDF 17' })).toHaveAttribute(
    'href',
    '/textbook/等差数列#page=17'
  )
  expect(screen.getByRole('button', { name: '重置' })).toBeVisible()
  expect(new URLSearchParams(location.search).get('dt_workspace')).toBe('class')
  expect(screen.getByLabelText('公差 d')).toHaveValue('3')
})
it('offers three chapters per grade and submits the selected topic by default', async () => {
  state = { bank, model, profile: null }
  render(<TutorPage />)
  const input = await screen.findByLabelText<HTMLInputElement>('说说你的年级和学习目标')
  for (const [grade, examples] of [
    ['高一', ['三角函数图象', '向量夹角', '分段函数']],
    ['高三', ['百分位数', '椭圆标准方程', '导数与最值']],
    ['高二', ['条件概率', '空间距离', '导数与单调性']],
  ] as const) {
    click(grade)
    expect(btn(grade)).toHaveAttribute('aria-pressed', 'true')
    const chapters = new Set<string>()
    for (const title of examples) {
      const card = screen.getByRole('button', { name: new RegExp(title) })
      chapters.add(card.querySelector('small')!.textContent!)
      fireEvent.click(card)
      expect(card).toHaveAttribute('aria-pressed', 'true')
      expect(input.value).toContain(grade)
      expect(input.value).toContain(title)
    }
    expect(chapters.size).toBe(3)
  }
  fireEvent.change(input, { target: { value: '' } })
  click('生成学习地图')
  await screen.findByText('知识卡')
  expect(api.createCourse).toHaveBeenCalledExactlyOnceWith('高二，想弄懂导数与单调性的关系')
})
it('accepts the existing grade-two arithmetic sequence demonstration verbatim', async () => {
  state = { bank, model, profile: null }
  render(<TutorPage />)
  const input = await screen.findByLabelText('说说你的年级和学习目标')
  click('高一')
  const goal = '我是高二学生，想学等差数列'
  fireEvent.change(input, { target: { value: goal } })
  expect(btn('高二')).toHaveAttribute('aria-pressed', 'true')
  click('生成学习地图')
  await screen.findByText('知识卡')
  expect(api.createCourse).toHaveBeenCalledExactlyOnceWith(goal)
})
it('shows the active provider and keeps every starter example within the chosen grade', async () => {
  state = { bank, model, profile: null }
  render(<TutorPage />)
  expect(await screen.findByText(/已配置 tutor-test · 支持解答图/)).toBeVisible()
  expect(document.body.innerHTML).not.toContain(model.revision)
  click('高一')
  expect(screen.queryByText('等差数列')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: /函数\s*分段函数/ }))
  const input = screen.getByLabelText('说说你的年级和学习目标')
  expect(input).toHaveValue('我上高一，想搞懂分段函数的边界')
  click('高三')
  fireEvent.click(screen.getByRole('button', { name: /圆锥曲线\s*椭圆标准方程/ }))
  expect(input).toHaveValue('高三总复习，想练椭圆标准方程')
  fireEvent.change(input, { target: { value: '' } })
  click('生成学习地图')
  await screen.findByText('知识卡')
  expect(api.createCourse).toHaveBeenCalledWith('高三总复习，想练椭圆标准方程')
})
it('honours an explicitly chosen grade when the goal is replaced by a topic', async () => {
  state = { bank, model, profile: null }
  render(<TutorPage />)
  await screen.findByText('生成学习地图')
  click('高一')
  fireEvent.change(screen.getByLabelText('说说你的年级和学习目标'), {
    target: { value: '分段函数' },
  })
  click('生成学习地图')
  await screen.findByText('知识卡')
  expect(api.createCourse).toHaveBeenCalledWith('高一，分段函数')
})
it('explains local use when no model is configured', async () => {
  state = { bank, model: local, profile: null }
  render(<TutorPage />)
  expect(await screen.findByText(/本地模式 · 可学习/)).toBeVisible()
  expect(screen.queryByText(/支持解答图/)).not.toBeInTheDocument()
})
it('keeps the starter goal while configuring a new model and never auto-selects it', async () => {
  state = { bank, model: local, profile: null }
  vi.mocked(api.getTutorModel)
    .mockResolvedValueOnce({ ...available, admin: true, options: [] })
    .mockResolvedValue({ ...available, admin: true })
  vi.mocked(api.saveTutorModel).mockResolvedValue({ ...enabled, admin: true })
  render(<TutorPage />)
  const goal = await screen.findByLabelText('说说你的年级和学习目标')
  fireEvent.change(goal, { target: { value: '高二复习数列' } })
  click('配置大模型 API')
  const dialog = within(await screen.findByRole('dialog', { name: '家教模型' }))
  expect(await dialog.findByRole('radio', { name: /仅本地/ })).toBeChecked()
  expect(dialog.getAllByRole('radio')).toHaveLength(1)
  for (const [name, path] of [
    ['快速配置', '/settings/quick-setup'],
    ['自定义连接', '/settings#connections'],
    ['管理模型', '/settings#llm'],
  ]) {
    const link = dialog.getByRole('link', { name })
    expect(link).toHaveAttribute('href', path)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  }
  fireEvent.focus(window)
  const choice = await dialog.findByRole('radio', { name: /tutor-test.*拍照诊断/ })
  expect(choice).not.toBeChecked()
  expect(btn('应用选择')).toBeDisabled()
  expect(api.saveTutorModel).not.toHaveBeenCalled()
  expect(document.body.innerHTML).not.toContain(options[0].id)
  fireEvent.click(choice)
  click('应用选择')
  expect(await screen.findByText(/已配置 tutor-test · 支持解答图/)).toBeVisible()
  expect(api.saveTutorModel).toHaveBeenCalledWith(options[0].id)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(goal).toHaveValue('高二复习数列')
  expect(api.createCourse).not.toHaveBeenCalled()
  expect(document.body.innerHTML).not.toContain(model.revision)
})
it('only offers permitted models to students and still asks for AI consent in practice', async () => {
  state = { ...example(), model: local }
  vi.mocked(api.getTutorModel).mockResolvedValue(available)
  vi.mocked(api.saveTutorModel).mockResolvedValue(enabled)
  vi.mocked(api.submitAttempt).mockRejectedValueOnce(new Error('暂时离线'))
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  fireEvent.change(screen.getByLabelText('解题步骤'), { target: { value: '先数间隔' } })
  click('AI 诊断')
  const dialog = within(await screen.findByRole('dialog'))
  expect(await dialog.findByText(/请联系管理员/)).toBeVisible()
  expect(dialog.queryByRole('link')).not.toBeInTheDocument()
  fireEvent.click(dialog.getByRole('radio', { name: /tutor-test/ }))
  click('应用选择')
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(btn('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByLabelText('解题步骤')).toHaveValue('先数间隔')
  expect(api.submitAttempt).not.toHaveBeenCalled()
  click('AI 诊断')
  click('发送并诊断')
  await waitFor(() =>
    expect(api.submitAttempt).toHaveBeenCalledWith(
      first.name,
      -1,
      { solution: '先数间隔', image: null, use_ai: true, model_revision: model.revision },
      expect.any(String)
    )
  )
})
it('keeps unsent questions and note edits when AI setup changes or expires', async () => {
  state = { ...example(), model: local }
  vi.mocked(api.getTutorModel)
    .mockResolvedValueOnce(available)
    .mockResolvedValue({
      ...enabled,
      model: { ...model, revision: 'replacement' },
    })
  vi.mocked(api.saveTutorModel).mockResolvedValue(enabled)
  vi.mocked(api.tutorChat).mockRejectedValueOnce(
    Object.assign(new Error('模型已变更，请重新确认。'), { name: 'TutorModelChanged' })
  )
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('问家教')
  click('编辑笔记')
  fireEvent.change(screen.getByLabelText('我的补充'), { target: { value: '这是一条草稿' } })
  fireEvent.change(screen.getByLabelText('给数学家教发消息'), {
    target: { value: '公差可以为负吗？' },
  })
  fireEvent.click(screen.getByLabelText('AI 答疑'))
  fireEvent.click(await screen.findByRole('radio', { name: /tutor-test/ }))
  click('应用选择')
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(screen.getByLabelText('AI 答疑')).not.toBeChecked()
  expect(api.tutorChat).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText('AI 答疑'))
  click('发送给 AI')
  expect(await screen.findByText('模型已变更，请重新确认。')).toBeVisible()
  expect(api.tutorChat).toHaveBeenCalledWith(
    first.name,
    '公差可以为负吗？',
    true,
    expect.any(String),
    model.revision
  )
  expect(await screen.findByRole('radio', { name: /tutor-test/ })).toBeChecked()
  click('确认当前模型')
  expect(api.saveTutorModel).toHaveBeenCalledOnce()
  expect(screen.getByLabelText('AI 答疑')).not.toBeChecked()
  expect(screen.getByLabelText('我的补充')).toHaveValue('这是一条草稿')
  expect(screen.getByLabelText('给数学家教发消息')).toHaveValue('公差可以为负吗？')
  expect(api.tutorChat).toHaveBeenCalledOnce()
  expect(api.noteUpdate).not.toHaveBeenCalled()
})
it('does not retry AI grading or discard text after a revoked model falls back to local mode', async () => {
  vi.mocked(api.getTutorModel).mockResolvedValue({ ...available, options: [] })
  vi.mocked(api.submitAttempt).mockRejectedValueOnce(
    Object.assign(new Error('模型已不可用。'), { name: 'TutorModelChanged' })
  )
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  fireEvent.change(screen.getByLabelText('解题步骤'), { target: { value: '第一项算起' } })
  fireEvent.click(screen.getByRole('radio', { name: /A\s*选项甲/ }))
  click('AI 诊断')
  click('发送并诊断')
  const dialog = within(await screen.findByRole('dialog'))
  expect(await dialog.findByText('模型已不可用。')).toBeVisible()
  expect(await dialog.findByRole('radio', { name: /仅本地/ })).toBeChecked()
  click('继续本地学习')
  expect(btn('本地核对')).toHaveAttribute('aria-pressed', 'true')
  expect(screen.getByLabelText('解题步骤')).toHaveValue('第一项算起')
  expect(screen.getByRole('radio', { name: /A\s*选项甲/ })).toBeChecked()
  expect(api.submitAttempt).toHaveBeenCalledOnce()
  expect(api.saveTutorModel).not.toHaveBeenCalled()
})
it('resets a pending choice if that option disappears while in Settings', async () => {
  state = { bank, model: local, profile: null }
  vi.mocked(api.getTutorModel)
    .mockResolvedValueOnce(available)
    .mockResolvedValue({
      ...available,
      options: [{ ...options[0], id: 'different-id' }],
    })
  render(<TutorPage />)
  await screen.findByText('生成学习地图')
  click('配置大模型 API')
  fireEvent.click(await screen.findByRole('radio', { name: /tutor-test/ }))
  expect(btn('应用选择')).toBeEnabled()
  fireEvent.focus(window)
  await waitFor(() => expect(btn('刷新列表')).toBeEnabled())
  expect(screen.getByRole('radio', { name: /tutor-test/ })).not.toBeChecked()
  expect(screen.getByRole('radio', { name: /仅本地/ })).toBeChecked()
  expect(btn('应用选择')).toBeDisabled()
  expect(api.saveTutorModel).not.toHaveBeenCalled()
})
it('blocks duplicate model saves, dialog dismissal, and focus refresh until the choice is confirmed', async () => {
  state = { bank, model: local, profile: null }
  vi.mocked(api.getTutorModel).mockResolvedValue(available)
  let finish!: () => void
  vi.mocked(api.saveTutorModel).mockImplementationOnce(
    () =>
      new Promise(resolve => {
        finish = () => resolve(enabled)
      })
  )
  render(<TutorPage />)
  await screen.findByText('生成学习地图')
  click('配置大模型 API')
  fireEvent.click(await screen.findByRole('radio', { name: /tutor-test/ }))
  click('应用选择')
  expect(btn('保存中…')).toBeDisabled()
  expect(btn('刷新列表')).toBeDisabled()
  expect(btn('关闭')).toBeDisabled()
  expect(btn('取消')).toBeDisabled()
  fireEvent.click(btn('保存中…'))
  fireEvent.focus(window)
  fireEvent.click(screen.getByRole('dialog'))
  expect(screen.getByRole('dialog')).toBeVisible()
  expect(api.getTutorModel).toHaveBeenCalledOnce()
  expect(api.saveTutorModel).toHaveBeenCalledOnce()
  await act(async () => {
    finish()
  })
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(btn('切换模型')).toBeVisible()
})
it.each([true, false])(
  'shows safe setup guidance for an incomplete connection, administrator = %s',
  async admin => {
    state = { bank, model: local, profile: null }
    vi.mocked(api.getTutorModel).mockResolvedValue({ ...available, admin })
    vi.mocked(api.saveTutorModel).mockRejectedValueOnce(
      Object.assign(new Error('sensitive-details'), { name: 'TutorModelUnavailable' })
    )
    render(<TutorPage />)
    await screen.findByText('生成学习地图')
    click('配置大模型 API')
    fireEvent.click(await screen.findByRole('radio', { name: /tutor-test/ }))
    click('应用选择')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      admin ? '检查大模型 API、密钥和模型名称' : '联系管理员'
    )
    expect(document.body.innerHTML).not.toContain('sensitive-details')
    expect(btn('应用选择')).toBeDisabled()
    expect(api.saveTutorModel).toHaveBeenCalledOnce()
  }
)
it('hides configuration errors and reconciles an uncertain save before enabling another change', async () => {
  vi.mocked(api.getTutorModel)
    .mockRejectedValueOnce(new Error('sensitive-details'))
    .mockResolvedValueOnce(enabled)
    .mockResolvedValue(available)
  vi.mocked(api.saveTutorModel).mockRejectedValueOnce(new Error('sensitive-details'))
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('家教模型')
  expect(await screen.findByText(/无法读取可用模型/)).toBeVisible()
  expect(document.body.innerHTML).not.toContain('sensitive-details')
  click('刷新列表')
  fireEvent.click(await screen.findByRole('radio', { name: /仅本地/ }))
  click('应用选择')
  expect(await screen.findByText(/未能确认模型选择/)).toBeVisible()
  expect(document.body.innerHTML).not.toContain('sensitive-details')
  expect(api.saveTutorModel).toHaveBeenCalledWith('')
  expect(btn('应用选择')).toBeDisabled()
  click('刷新列表')
  await waitFor(() => expect(btn('刷新列表')).toBeEnabled())
  expect(screen.getByRole('radio', { name: /仅本地/ })).toBeChecked()
  click('取消')
  expect(btn('配置大模型 API')).toBeVisible()
})
it('follows the Obsidian practice link and shows a local assessment with a new recommendation', async () => {
  window.history.replaceState(
    null,
    '',
    '/learning/tutor?dt_workspace=class&topic=等差数列&practice=1'
  )
  vi.mocked(api.submitAttempt).mockResolvedValue({
    question_id: -1,
    source: 'verified',
    verdict: 'correct',
    feedback: '答题结果无误',
    steps: ['核对公式'],
    changes: [{ name: '等差数列', before: null, after: 67 }],
    next_hint: '推导一次',
    recommendation: { topic: '等差数列', id: 9, reason: '试试新题', title: '小测' },
  })
  render(<TutorPage />)
  await screen.findByText('模拟题干')
  expect(api.getCourse).toHaveBeenCalledWith('等差数列', expect.any(AbortSignal))
  fireEvent.click(screen.getByRole('radio', { name: /B\s*选项乙/ }))
  click('提交作答')
  await screen.findByText('答题结果无误')
  expect(api.submitAttempt).toHaveBeenCalledWith(
    '等差数列',
    -1,
    { solution: '答案：B', use_ai: false, image: null },
    expect.any(String)
  )
  click('练推荐题')
  await waitFor(() =>
    expect(screen.getByRole('img', { name: '算间隔' })).toHaveAttribute('src', '/images/9')
  )
})
it('moves from grading to a draft question without sending, losing a draft or grading twice', async () => {
  const review = {
    question_id: -1,
    source: 'verified' as const,
    verdict: 'incorrect' as const,
    feedback: '结果有误',
    steps: [],
    changes: [],
    next_hint: '检查间隔',
    recommendation: null,
  }
  vi.mocked(api.submitAttempt).mockImplementation(async () => {
    state = {
      ...example(),
      attempts: [
        {
          topic: first.name,
          title: q.title,
          solution: '答案：A',
          created: '',
          has_image: false,
          review,
        },
      ],
    }
    return review
  })
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  fireEvent.click(screen.getByRole('radio', { name: /A\s*选项甲/ }))
  click('提交作答')
  await screen.findByText('追问这道题')
  click('追问这道题')
  const input = screen.getByLabelText('给数学家教发消息')
  expect(input).toHaveValue('我刚才哪一步错了？')
  fireEvent.change(input, { target: { value: '我草稿里的疑问' } })
  click('练一练')
  click('追问这道题')
  expect(input).toHaveValue('我草稿里的疑问')
  expect(api.tutorChat).not.toHaveBeenCalled()
  expect(api.submitAttempt).toHaveBeenCalledTimes(1)
})
it('keeps unsent text on failure and reuses the same id for a retry, with local mode as default', async () => {
  vi.mocked(api.tutorChat)
    .mockRejectedValueOnce(new Error('暂时离线'))
    .mockResolvedValueOnce({ reply: '成功', topic: '等差数列', addition: '笔记', source: 'local' })
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('问家教')
  const input = screen.getByLabelText('给数学家教发消息')
  fireEvent.change(input, { target: { value: '我发现公差可以小于零' } })
  click('发送')
  await screen.findByRole('alert')
  expect(input).toHaveValue('我发现公差可以小于零')
  const id = vi.mocked(api.tutorChat).mock.calls[0][3]
  state = { ...example(), current: { ...example().current, note: '这是保存后的结论' } }
  click('发送')
  await screen.findByText('这是保存后的结论')
  expect(api.tutorChat).toHaveBeenNthCalledWith(
    2,
    '等差数列',
    '我发现公差可以小于零',
    false,
    id,
    undefined
  )
  expect(input).toHaveValue('')
  fireEvent.click(screen.getByLabelText('AI 答疑'))
  expect(screen.getByText(/交给 tutor-test/)).toBeVisible()
  expect(document.body.innerHTML).not.toContain(model.revision)
})
it('lets students edit notes and read external updates without overwriting another edit', async () => {
  vi.mocked(api.noteUpdate).mockRejectedValueOnce(new Error('请先合并'))
  vi.mocked(api.syncVault).mockResolvedValue({ imported: 1 })
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('问家教')
  click('编辑笔记')
  const editor = screen.getByLabelText('我的补充')
  fireEvent.change(editor, { target: { value: '我的方法' } })
  click('保存笔记')
  await screen.findByText('请先合并')
  expect(api.noteUpdate).toHaveBeenCalledWith('等差数列', '我的方法', '')
  expect(editor).toHaveValue('我的方法')
  click('Obsidian')
  const dialog = screen.getByRole('dialog')
  expect(within(dialog).getByText('C:/test')).toBeVisible()
  click('读取我的补充')
  await screen.findByText('已读取 1 个知识点的补充。')
  expect(api.syncVault).toHaveBeenCalledWith(true)
})
it('marks a rehearsal before and after building the map', async () => {
  state = { bank, model, profile: null, rehearsal: true }
  vi.mocked(api.createCourse).mockResolvedValue({ ...example(), rehearsal: true })
  render(<TutorPage />)
  await screen.findByText('DeepTutor · 高中数学 · 彩排模式')
  click('生成学习地图')
  expect(await screen.findByText('彩排模式')).toBeVisible()
})
it('opens a selected practice question from the reviewed collection', async () => {
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('精选题库')
  const dialog = screen.getByRole('dialog')
  expect(within(dialog).queryByText('小测')).not.toBeInTheDocument()
  fireEvent.click(within(dialog).getByRole('button', { name: /算间隔 · 原创训练/ }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(screen.getByText('模拟题干')).toBeVisible()
  expect(api.getCourse).toHaveBeenLastCalledWith('等差数列')
})
it('opens the chosen challenge in its own practice group and restores it from the URL', async () => {
  const challenge = {
    ...q,
    id: -641,
    title: '多步求和',
    text: '请写出求和过程。',
    kind: '填空题',
    tags: [...q.tags],
    options: [],
  }
  const course = example()
  state = {
    ...course,
    questions: [...course.questions, challenge],
    collection: [...course.collection, challenge],
  }
  const view = render(<TutorPage />)
  await screen.findByText('知识卡')
  click('精选题库')
  const dialog = within(screen.getByRole('dialog'))
  fireEvent.click(dialog.getByRole('button', { name: /^进阶训练/ }))
  fireEvent.click(dialog.getByRole('button', { name: /多步求和 · 进阶训练/ }))
  expect(await screen.findByText(challenge.text)).toBeVisible()
  expect(screen.getByRole('combobox', { name: '切换练习题' })).toHaveValue('-641')
  expect(new URLSearchParams(location.search).get('question')).toBe('-641')
  view.unmount()
  render(<TutorPage />)
  expect(await screen.findByText(challenge.text)).toBeVisible()
  expect(screen.getByRole('button', { name: /进阶训练/ })).toHaveAttribute('aria-pressed', 'true')
})
it('searches a chapter and routes from a paper to the matching question', async () => {
  render(<TutorPage />)
  await screen.findByText('知识卡')
  fireEvent.change(screen.getByLabelText('查找知识点'), { target: { value: '等比' } })
  const nav = screen.getByRole('navigation', { name: '学习地图' })
  expect(within(nav).queryByText('等差数列')).not.toBeInTheDocument()
  expect(within(nav).getByText('等比数列')).toBeInTheDocument()
  click('我的试卷')
  await screen.findByText('练这道题')
  expect(within(screen.getByRole('dialog')).getByText('添加试卷')).toBeVisible()
  click('练这道题')
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(screen.getByRole('img', { name: '算间隔' })).toHaveAttribute('src', '/images/9')
})

function freshman(): Course {
  const other = { ...first, name: '函数单调性' }
  return {
    ...example(),
    profile: { grade: '高一', goal: '高一' },
    topics: [other],
    current: { ...other, lesson, note: '', page: null },
    questions: [],
  }
}

it('waits for confirmation to switch grade and opens the requested paper question', async () => {
  state = freshman()
  const review = { ...example(), profile: { grade: '高三', goal: '高三总复习，先练等差数列' } }
  vi.mocked(api.createCourse).mockResolvedValue(review)
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('我的试卷')
  await screen.findByText('练这道题')
  click('练这道题')
  expect(screen.getByText(/「等差数列」不在高一的学习地图中/)).toBeVisible()
  click('留在当前课程')
  expect(screen.getByText('练这道题')).toBeVisible()
  expect(api.createCourse).not.toHaveBeenCalled()
  click('练这道题')
  click('切换到高三总复习并练这道题')
  expect(await screen.findByRole('img', { name: '算间隔' })).toHaveAttribute('src', '/images/9')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(api.createCourse).toHaveBeenCalledExactlyOnceWith(review.profile.goal)
  const params = new URLSearchParams(location.search)
  expect(params.get('topic')).toBe('等差数列')
  expect(params.get('question')).toBe('9')
  expect(params.get('dt_workspace')).toBe('class')
})

it('keeps the selected paper open when the course switch fails', async () => {
  state = freshman()
  vi.mocked(api.createCourse).mockRejectedValue(new Error('课程暂时无法切换'))
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('我的试卷')
  await screen.findByText('练这道题')
  click('练这道题')
  click('切换到高三总复习并练这道题')
  expect(await screen.findByText('课程暂时无法切换')).toBeVisible()
  click('留在当前课程')
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(screen.getByText('练这道题')).toBeVisible()
  expect(new URLSearchParams(location.search).has('question')).toBe(false)
})

it('opens the exact exercise named by an Obsidian mistake link and clears it on navigation', async () => {
  window.history.replaceState(
    null,
    '',
    '/learning/tutor?dt_workspace=class&topic=等差数列&practice=1&question=9'
  )
  render(<TutorPage />)
  await screen.findByRole('img', { name: '算间隔' })
  expect(screen.getByRole('img', { name: '算间隔' })).toHaveAttribute('src', '/images/9')
  click('学一学')
  expect(new URLSearchParams(location.search).has('question')).toBe(false)
  click('练一练')
  expect(new URLSearchParams(location.search).get('question')).toBe('9')
  fireEvent.click(screen.getByRole('button', { name: /原创练习/ }))
  expect(new URLSearchParams(location.search).get('question')).toBe('-1')
  expect(new URLSearchParams(location.search).get('dt_workspace')).toBe('class')
})

it('does not silently substitute a different question for a stale link', async () => {
  window.history.replaceState(
    null,
    '',
    '/learning/tutor?dt_workspace=class&topic=等差数列&practice=1&question=999'
  )
  render(<TutorPage />)
  expect(await screen.findByRole('alert')).toHaveTextContent('重新选题')
  expect(screen.getByText('知识卡')).toBeVisible()
  expect(new URLSearchParams(location.search).has('practice')).toBe(false)
})

it('starts a correction in the active workspace from the review screen', async () => {
  state = {
    ...example(),
    mistakes: [
      {
        id: 9,
        topic: first.name,
        title: '小测第一题',
        feedback: '漏选',
        corrected: false,
        misses: 2,
      },
    ],
  }
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('学习记录')
  click('去订正 · 小测第一题')
  await waitFor(() => expect(new URLSearchParams(location.search).get('question')).toBe('9'))
  expect(new URLSearchParams(location.search).get('dt_workspace')).toBe('class')
  expect(screen.getByRole('img', { name: '算间隔' })).toHaveAttribute('src', '/images/9')
})

it('retries an unacknowledged grade after chatting and switching questions without double-counting', async () => {
  const review = {
    question_id: -1,
    source: 'verified' as const,
    verdict: 'correct' as const,
    feedback: '正确作答',
    steps: [],
    changes: [],
    next_hint: '',
    recommendation: null,
  }
  vi.mocked(api.submitAttempt)
    .mockRejectedValueOnce(new Error('批改响应超时'))
    .mockResolvedValue(review)
  vi.mocked(api.tutorChat).mockResolvedValue({
    topic: first.name,
    source: 'local',
    addition: '',
    reply: '从首项数起',
  })
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  fireEvent.click(screen.getByRole('radio', { name: /B\s*选项乙/ }))
  click('提交作答')
  await waitFor(() => expect(btn('提交作答')).toBeEnabled())
  const request = vi.mocked(api.submitAttempt).mock.calls[0][3]
  click('问家教')
  const input = screen.getByLabelText('给数学家教发消息')
  fireEvent.change(input, { target: { value: '间隔怎么算？' } })
  click('发送')
  await waitFor(() => expect(input).toHaveValue(''))
  expect(vi.mocked(api.tutorChat).mock.calls[0][3]).not.toBe(request)
  click('练一练')
  fireEvent.click(screen.getByRole('button', { name: /我的试卷\s*1/ }))
  fireEvent.click(screen.getByRole('button', { name: /原创练习\s*1/ }))
  expect(screen.getByRole('radio', { name: /B\s*选项乙/ })).toBeChecked()
  click('提交作答')
  await screen.findByText('正确作答')
  expect(vi.mocked(api.submitAttempt).mock.calls[1][3]).toBe(request)
  click('重新作答')
  fireEvent.click(screen.getByRole('radio', { name: /B\s*选项乙/ }))
  click('提交作答')
  await screen.findByText('正确作答')
  expect(vi.mocked(api.submitAttempt).mock.calls[2][3]).not.toBe(request)
})

it('restores topic drafts and their edit baseline without carrying model consent across topics', async () => {
  let latest = '原有笔记'
  vi.mocked(api.getCourse).mockImplementation(async name => {
    const fresh = example()
    const topic = name === second.name ? second : first
    return {
      ...fresh,
      current: { ...fresh.current, ...topic, note: topic === first ? latest : '' },
    }
  })
  vi.mocked(api.noteUpdate).mockRejectedValueOnce(new Error('请先合并'))
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('问家教')
  fireEvent.click(screen.getByLabelText('AI 答疑'))
  fireEvent.change(screen.getByLabelText('给数学家教发消息'), { target: { value: '我的公差疑问' } })
  click('编辑笔记')
  fireEvent.change(screen.getByLabelText('我的补充'), { target: { value: '我的公差草稿' } })
  async function pick(name: string) {
    fireEvent.click(within(screen.getByRole('navigation', { name: '学习地图' })).getByText(name))
    await screen.findByRole('heading', { name })
    click('问家教')
  }
  await pick(second.name)
  expect(screen.getByLabelText('给数学家教发消息')).toHaveValue('')
  expect(screen.queryByLabelText('我的补充')).not.toBeInTheDocument()
  expect(screen.getByLabelText('AI 答疑')).not.toBeChecked()
  fireEvent.change(screen.getByLabelText('给数学家教发消息'), {
    target: { value: '公比可以为负吗' },
  })
  latest = 'Obsidian 来的新笔记'
  await pick(first.name)
  expect(screen.getByLabelText('给数学家教发消息')).toHaveValue('我的公差疑问')
  expect(screen.getByLabelText('我的补充')).toHaveValue('我的公差草稿')
  expect(screen.getByLabelText('AI 答疑')).not.toBeChecked()
  expect(api.tutorChat).not.toHaveBeenCalled()
  click('保存笔记')
  await screen.findByText('请先合并')
  expect(api.noteUpdate).toHaveBeenCalledWith(first.name, '我的公差草稿', '原有笔记')
  expect(screen.getByLabelText('我的补充')).toHaveValue('我的公差草稿')
  await pick(second.name)
  expect(screen.getByLabelText('给数学家教发消息')).toHaveValue('公比可以为负吗')
})

it('locks both the note and cancel controls until save completes', async () => {
  let finish!: () => void
  vi.mocked(api.noteUpdate).mockImplementation(
    () =>
      new Promise<void>(resolve => {
        finish = resolve
      })
  )
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('问家教')
  click('编辑笔记')
  const editor = screen.getByLabelText('我的补充')
  fireEvent.change(editor, { target: { value: '保留这一步' } })
  click('保存笔记')
  expect(editor).toBeDisabled()
  expect(btn('取消')).toBeDisabled()
  expect(btn('保存笔记')).toBeDisabled()
  await act(async () => {
    finish()
  })
  expect(screen.queryByLabelText('我的补充')).not.toBeInTheDocument()
})

it('keeps the assessment id until the saved grade has been refreshed successfully', async () => {
  vi.mocked(api.submitAttempt).mockResolvedValue({
    question_id: -1,
    source: 'verified',
    verdict: 'incorrect',
    feedback: '需要再核对一次',
    steps: [],
    changes: [],
    next_hint: '',
    recommendation: null,
  })
  render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  vi.mocked(api.getCourse).mockRejectedValueOnce(new Error('刷新失败'))
  const submitSame = () => {
    fireEvent.click(screen.getByRole('radio', { name: /A\s*选项甲/ }))
    click('提交作答')
  }
  submitSame()
  await screen.findByText('刷新失败')
  const request = vi.mocked(api.submitAttempt).mock.calls[0][3]
  click('重新作答')
  submitSame()
  await screen.findByText('需要再核对一次')
  expect(vi.mocked(api.submitAttempt).mock.calls[1][3]).toBe(request)
  click('重新作答')
  submitSame()
  await screen.findByText('需要再核对一次')
  expect(vi.mocked(api.submitAttempt).mock.calls[2][3]).not.toBe(request)
})

it('discards practice, conversation and note drafts when leaving this workspace', async () => {
  const { rerender } = render(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  fireEvent.change(screen.getByLabelText('解题步骤'), { target: { value: '我的解法' } })
  click('问家教')
  fireEvent.change(screen.getByLabelText('给数学家教发消息'), { target: { value: '我的想法' } })
  click('编辑笔记')
  fireEvent.change(screen.getByLabelText('我的补充'), { target: { value: '我的笔记' } })
  window.history.replaceState(null, '', '/learning/tutor?dt_workspace=other')
  rerender(<TutorPage />)
  await screen.findByText('知识卡')
  click('练一练')
  expect(screen.getByLabelText('解题步骤')).toHaveValue('')
  click('问家教')
  expect(screen.getByLabelText('给数学家教发消息')).toHaveValue('')
  expect(screen.queryByLabelText('我的补充')).not.toBeInTheDocument()
  expect(api.submitAttempt).not.toHaveBeenCalled()
  expect(api.tutorChat).not.toHaveBeenCalled()
  expect(api.noteUpdate).not.toHaveBeenCalled()
})
