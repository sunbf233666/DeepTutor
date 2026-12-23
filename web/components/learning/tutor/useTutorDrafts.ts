import { useState } from 'react'

// One cache per mounted panel. A workspace change unmounts the entire tutor,
// and a page refresh drops everything. Only the active editor owns live state.
export function useTutorDrafts<T>() {
  return useState(() => {
    const drafts = new Map<string, T>()
    return {
      read: (key: string) => drafts.get(key),
      save(key: string, value: T | null) {
        if (value === null) drafts.delete(key)
        else drafts.set(key, value)
      },
      updateAll(update: (value: T) => T) {
        drafts.forEach((value, key) => drafts.set(key, update(value)))
      },
    }
  })[0]
}

export type TutorDrafts<T> = ReturnType<typeof useTutorDrafts<T>>
