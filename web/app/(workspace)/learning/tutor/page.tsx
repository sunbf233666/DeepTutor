import { Suspense } from 'react'
import { LearningSkeleton } from '@/components/learning/LearningShell'
import { TutorPage } from '@/components/learning/tutor/TutorPage'

export default function Page() {
  return (
    <Suspense fallback={<LearningSkeleton />}>
      <TutorPage />
    </Suspense>
  )
}
