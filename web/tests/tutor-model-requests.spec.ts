import { beforeEach, expect, it, vi } from 'vitest'
import { apiFetch } from '@/shared/api/client'
import {
  getTutorModel,
  saveTutorModel,
  submitAttempt,
  tutorChat,
} from '@/components/learning/tutor/requests'

vi.mock('@/shared/api/client', () => ({
  apiFetch: vi.fn(),
  apiUrl: (path: string) => path + '?dt_workspace=class',
}))

const fetch = vi.mocked(apiFetch)
const revision = 'opaque-revision'
const topic = '等差数列'
const image = new File(['test'], '解题过程.jpg', { type: 'image/jpeg' })
const answer = { solution: '解题步骤', image, model_revision: revision }

beforeEach(() => {
  fetch.mockImplementation(async () => Response.json({}))
})

it('reads and changes the model in the current workspace using only the opaque id', async () => {
  const { signal } = new AbortController()
  await getTutorModel(signal)
  await saveTutorModel('opaque-id')
  await saveTutorModel('')
  const target = '/api/question-notebook/practice/tutor/model?dt_workspace=class'
  expect(fetch).toHaveBeenNthCalledWith(1, target, { cache: 'no-store', signal })
  for (const [index, id] of ['opaque-id', ''].entries()) {
    expect(fetch).toHaveBeenNthCalledWith(index + 2, target, {
      cache: 'no-store',
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    })
  }
})

it('sends a model revision only with explicitly opted-in messages and submissions', async () => {
  for (const use of [false, true]) {
    await tutorChat(topic, '为什么？', use, 'message-id', revision)
    await submitAttempt(topic, -1, { ...answer, use_ai: use }, 'attempt-id')
    const [[chatPath, chat], [attemptPath, attempt]] = fetch.mock.calls.slice(-2)
    expect(chatPath).toContain('/chat?dt_workspace=class')
    expect(chat?.method).toBe('POST')
    expect(JSON.parse(chat?.body as string)).toEqual({
      topic,
      message: '为什么？',
      request_id: 'message-id',
      use_ai: use,
      ...(use ? { model_revision: revision } : {}),
    })
    expect(attemptPath).toContain('/attempt?dt_workspace=class')
    expect(attempt?.method).toBe('POST')
    const form = attempt?.body as FormData
    expect(form.get('model_revision')).toBe(use ? revision : null)
    expect(form.get('image')).toBe(use ? image : null)
    expect(form.get('use_ai')).toBe(String(use))
  }
})

it('rejects an AI call without a model revision before transmitting any content', async () => {
  await expect(tutorChat(topic, '为什么？', true, 'id')).rejects.toMatchObject({
    name: 'TutorModelChanged',
  })
  await expect(
    submitAttempt(topic, -1, { ...answer, use_ai: true, model_revision: '' }, 'id')
  ).rejects.toMatchObject({ name: 'TutorModelChanged' })
  expect(fetch).not.toHaveBeenCalled()
})

it('identifies only the explicit model conflict and never retries a submission automatically', async () => {
  const message = '家教模型已变更或不可用。'
  fetch
    .mockResolvedValueOnce(
      Response.json({ detail: { code: 'tutor_model_changed', message } }, { status: 409 })
    )
    .mockResolvedValueOnce(Response.json({ detail: '该提交编号已用于其他内容。' }, { status: 409 }))
    .mockResolvedValueOnce(Response.json({ detail: '模型连接不完整。' }, { status: 422 }))
  await expect(submitAttempt(topic, -1, { ...answer, use_ai: true }, 'id')).rejects.toMatchObject({
    name: 'TutorModelChanged',
    message,
  })
  expect(fetch).toHaveBeenCalledOnce()
  await expect(tutorChat(topic, '为什么？', true, 'id', revision)).rejects.toMatchObject({
    name: 'Error',
    message: '该提交编号已用于其他内容。',
  })
  await expect(saveTutorModel('id')).rejects.toMatchObject({ name: 'TutorModelUnavailable' })
  expect(fetch).toHaveBeenCalledTimes(3)
})
