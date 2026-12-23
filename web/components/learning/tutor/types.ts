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

export type Assessment = {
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
  assessment: Assessment | null
  submitting: boolean
  model: TutorModel
  onFollow: (recommendation: Recommendation) => void
  onUploadPaper: () => void
  onModel: () => void
  onDiscuss?: () => void
}
