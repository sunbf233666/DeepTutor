'use client'

import 'katex/dist/katex.min.css'
import katex from 'katex'
import { useEffect, useRef } from 'react'
import s from './WorkedMethods.module.css'

/** Render only delimited inline maths. Plain text never becomes HTML or a link. */
function Expression({ value }: { value: string }) {
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    if (!ref.current) return
    try {
      katex.render(value, ref.current, {
        trust: false,
        strict: 'ignore',
        throwOnError: true,
        maxSize: 10,
        maxExpand: 500,
      })
    } catch {
      ref.current.textContent = value
    }
  }, [value])
  return (
    <span ref={ref} className={s.expression}>
      {value}
    </span>
  )
}

export function MathText({ text }: { text: string }) {
  return (
    <>
      {text
        .split(/\$([^$\n]{1,1000})\$/g)
        .map((value, i) => (i % 2 ? <Expression key={i} value={value} /> : value))}
    </>
  )
}
