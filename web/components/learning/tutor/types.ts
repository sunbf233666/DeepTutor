export type TutorModel = {
  configured: boolean
  vision: boolean
  name: string
  revision: string
}

export type TutorModelChoices = {
  model: TutorModel
  options: { id: string; name: string; vision: boolean }[]
  selected: string
  admin: boolean
}

export type TutorQuestion = {
  id: number
  kind: string
  title: string
  text: string
  tags: string[]
  options: string[]
  source: 'drill' | 'curated' | 'paper'
  paper: string
  number: number
  year: number | null
  verified: boolean
  personal_key?: boolean
  gaokao?: boolean
  tried: boolean
}

export type Recommendation = {
  topic: string
  id: number
  title: string
  reason: string
}

export type CheckStage = 'repair' | 'transfer' | 'reteach' | 'review' | 'passed'

export type CheckSummary = {
  method: string
  stage: CheckStage
  origin: 'reviewed' | 'model' | 'topic' | 'template'
  repair_errors: number
  transfer_errors: number
}

export type Correction = CheckSummary & {
  id: string
  revision: number
  topic: string
  quote: string
  quote_source: string
  prompt: string
  work_label: string
  feedback: string
  reteach: string
  history: {
    stage: CheckStage
    prompt: string
    answer: string
    working: string
    work_label: string
    correct: boolean
    method_ok: boolean | null
    answer_ok: boolean
  }[]
  change: { name: string; before: number | null; after: number } | null
}

export type CheckInput = {
  id: string
  revision: number
  action: 'submit' | 'next'
  answer: string
  working: string
}

export type Assessment = {
  correction?: Correction
  question_id: number
  verdict: 'correct' | 'partial' | 'incorrect' | 'ungraded'
  feedback: string
  steps: string[]
  next_hint: string
  source: 'model' | 'verified' | 'ungraded'
  changes: { name: string; before: number | null; after: number }[]
  recommendation: Recommendation | null
}

export type Submission = {
  solution: string
  image: File | null
  use_ai: boolean
  model_revision?: string
}

export type PracticePanelProps = {
  topic: string
  questions: TutorQuestion[]
  activeId: number | null
  onSelect: (id: number) => void
  onSubmit: (input: Submission) => Promise<void>
  onCheck?: (input: CheckInput) => Promise<void>
  onStudy?: () => void
  savedSolution?: string
  assessment: Assessment | null
  submitting: boolean
  model: TutorModel
  onFollow: (recommendation: Recommendation) => void
  onUploadPaper: () => void
  onModel: () => void
  onDiscuss?: () => void
}
