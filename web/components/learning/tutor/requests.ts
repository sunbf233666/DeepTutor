import { apiFetch, apiUrl } from '@/shared/api/client'
import type { Course, Snapshot } from './course'
import type { Assessment, CheckInput, Submission, TutorModelChoices } from './types'

const root = '/api/question-notebook/practice/tutor'

async function request(path: string, init?: RequestInit) {
  const response = await apiFetch(apiUrl(root + path), { cache: 'no-store', ...init })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const message =
      response.status === 404
        ? '当前服务没有启用数学家教，请从最新源码启动服务。'
        : '暂时无法完成，请稍后重试。'
    if (response.status === 409 && body?.detail?.code === 'tutor_model_changed') {
      throw modelConflict(typeof body.detail.message === 'string' ? body.detail.message : undefined)
    }
    const error = new Error(typeof body?.detail === 'string' ? body.detail : message)
    if (path === '/model' && response.status === 422) error.name = 'TutorModelUnavailable'
    throw error
  }
  return response
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await request(path, init)).json()
}

const post = (payload: unknown) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload),
})

export const getCourse = (topic = '', signal?: AbortSignal) =>
  json<Snapshot>(topic ? '?topic=' + encodeURIComponent(topic) : '', { signal })

export const checkCorrection = (payload: CheckInput) =>
  json<Assessment>('/correction', post(payload))

export const checkMethod = (topic: string, title: string, answer: string) =>
  json<{ correct: boolean; feedback: string }>('/method-check', post({ topic, title, answer }))

export const createCourse = (goal: string) => json<Course>('/profile', post({ goal }))

export const getTutorModel = (signal: AbortSignal) => json<TutorModelChoices>('/model', { signal })

export const saveTutorModel = (id: string) =>
  json<TutorModelChoices>('/model', { ...post({ id }), method: 'PUT' })

export const noteUpdate = (topic: string, text: string, previous: string) =>
  json('/note', { ...post({ topic, text, previous }), method: 'PUT' })

function modelConflict(message = '请先配置大模型 API，选择家教模型并确认是否使用 AI。') {
  const error = new Error(message)
  error.name = 'TutorModelChanged'
  return error
}

function requireRevision(revision?: string) {
  if (!revision) throw modelConflict()
  return revision
}

export async function tutorChat(
  topic: string,
  message: string,
  use_ai: boolean,
  request_id: string,
  revision?: string
) {
  return json<{ reply: string; topic: string; addition: string; source: 'local' | 'model' }>(
    '/chat',
    post({
      topic,
      message,
      use_ai,
      request_id,
      model_revision: use_ai ? requireRevision(revision) : undefined,
    })
  )
}

export async function submitAttempt(
  topic: string,
  id: number,
  answer: Submission,
  requestId: string
) {
  const body = new FormData()
  body.set('topic', topic)
  body.set('request_id', requestId)
  body.set('question_id', String(id))
  body.set('solution', answer.solution)
  body.set('use_ai', String(answer.use_ai))
  if (answer.use_ai) body.set('model_revision', requireRevision(answer.model_revision))
  if (answer.image && answer.use_ai) body.set('image', answer.image)
  return json<Assessment>('/attempt', { method: 'POST', body })
}

export const syncVault = (read = false) =>
  json<{ imported: number }>('/vault?read=' + read, { method: 'POST' })

export async function downloadVault() {
  const response = await request('/vault.zip')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = '数学学习库.zip'
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function textbookUrl(topic: string, page: number) {
  return apiUrl(root + '/textbook?topic=' + encodeURIComponent(topic)) + '#page=' + page
}
