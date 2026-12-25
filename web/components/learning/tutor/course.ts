import type { Assessment, CheckSummary, Recommendation, TutorModel, TutorQuestion } from './types'

export function methodKey(value: string) {
  return value
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[\s*·×^{}()]/g, '')
}

export type MethodGuide = {
  title: string
  cue: string
  formulas: string[]
  problem: string
  steps: string[]
  trap: string
  prompt: string
  aliases: string[]
  question_id?: number
}

export type Topic = {
  methods?: string[]
  name: string
  book: string
  chapter: string
  count: number
  attempts: number
  mastery: number | null
  has_note: boolean
}

export type ActiveTopic = Omit<Topic, 'has_note'> & {
  lesson: {
    guides?: MethodGuide[]
    summary: string
    example: string
    formula: string
    pitfall: string
    lab: string | null
  }
  page: number | null
  note: string
}

export type Vault = {
  error?: string
  conflicts?: string[]
  skipped?: string[]
  entry?: string
  canvas?: string
  path?: string
  knowledge_base: string | null
}

export type Attempt = {
  topic: string
  title: string
  solution: string
  has_image: boolean
  created: string
  review: Assessment
}

export type Mistake = {
  verification?: CheckSummary
  id: number
  title: string
  topic: string
  feedback: string
  corrected: boolean
  misses: number
}

export type TutorTurn = {
  role: 'user' | 'assistant'
  content: string
  source?: 'model' | 'local'
  topic?: string
  saved?: boolean
}

type Base = {
  rehearsal?: boolean
  model: TutorModel
  bank: { drill: number; curated: number; paper: number; personal_keys?: number }
}

export type Course = Base & {
  profile: { grade: string; goal: string }
  current: ActiveTopic
  topics: Topic[]
  vault: Vault
  questions: TutorQuestion[]
  collection: TutorQuestion[]
  history: TutorTurn[]
  recommendation: Recommendation | null
  mistakes: Mistake[]
  attempts: Attempt[]
  checks?: Assessment[]
  recent: Attempt[]
}

export type Snapshot = Course | (Base & { profile: null })
export type View = 'learn' | 'practice' | 'chat' | 'review'
export type Tool = 'collection' | 'papers' | 'map' | 'vault' | 'profile'

export const localModel: TutorModel = { configured: false, name: '', revision: '', vision: false }

export const modelButton = (model: TutorModel) => (model.configured ? '切换模型' : '配置大模型 API')

export const modelIdentity = ({ configured, revision, name, vision }: TutorModel) =>
  JSON.stringify([configured, revision, name, vision])

export function syncWarning(vault: Vault) {
  if (vault.error) return vault.error
  if (vault.conflicts?.length) return '两端都有修改，请合并笔记'
  if (vault.skipped?.length) return '有 Obsidian 补充待同步'
  return ''
}

export function percent(score: number | null) {
  return score === null ? '待测' : score + '%'
}
