'use client'

import { type PointerEvent, useEffect, useRef, useState } from 'react'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { Dial, Experiment } from './TopicLabPlots'
import { curves } from './TopicLabCurves'
import { geometry } from './TopicLabGeometry'
import { investigations } from './TopicLabInvestigations'
import { logic } from './TopicLabLogic'
import { numbers } from './TopicLabNumbers'
import { space } from './TopicLabSpace'

// The bank only supplies an identifier. Student notes and model output never run as HTML.
const experiments: Record<string, Experiment> = {
  ...curves,
  ...geometry,
  ...numbers,
  ...investigations,
  ...logic,
  ...space,
}

export function TopicLab({
  lab,
  topic,
  language,
}: {
  lab: string
  topic: string
  language?: string
}) {
  if (!Object.hasOwn(experiments, lab)) return null
  return (
    <Lab key={lab + '/' + topic} experiment={experiments[lab]} topic={topic} language={language} />
  )
}

function snap(value: number, dial: Dial) {
  const position = Math.round((value - dial.min) / dial.step)
  const rounded = Number((dial.min + position * dial.step).toFixed(6))
  return Math.max(dial.min, Math.min(dial.max, rounded))
}

function DialRow({
  dial,
  value,
  onChange,
}: {
  dial: Dial
  value: number
  onChange: (n: number) => void
}) {
  const display = value + (dial.unit || '')
  return (
    <label className="flex min-w-0 flex-1 items-center gap-2 text-xs">
      <span className="font-medium">{dial.label}</span>
      <input
        type="range"
        aria-label={dial.label}
        aria-valuetext={display}
        min={dial.min}
        max={dial.max}
        step={dial.step}
        value={value}
        onChange={event => onChange(event.currentTarget.valueAsNumber)}
        className="h-8 min-w-0 flex-1 cursor-pointer accent-teal-700 focus-visible:outline-teal-600 dark:accent-teal-300"
      />
      <span className="w-11 text-right font-mono font-medium tabular-nums">{display}</span>
    </label>
  )
}

function Lab({
  experiment,
  topic,
  language,
}: {
  experiment: Experiment
  topic: string
  language?: string
}) {
  const { t } = useTranslation(undefined, { lng: language })
  const { dial, second, title, prompt, plot, drag } = experiment
  const [value, setValue] = useState(dial.start)
  const [extra, setExtra] = useState(second?.start ?? 0)
  const [playFrom, setPlayFrom] = useState<number | null>(null)
  const playing = playFrom !== null
  const [art, facts] = plot(value, extra)
  const activeDrag = useRef<{ pointer: number; second: boolean } | null>(null)

  function handlePointer(event: PointerEvent<SVGSVGElement>) {
    if (!drag || event.isPrimary === false) return
    const start = event.type === 'pointerdown'
    if (start ? event.button !== 0 : activeDrag.current?.pointer !== event.pointerId) return
    const svg = event.currentTarget
    const rect = svg.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    const x = (400 * (event.clientX - rect.left)) / rect.width
    const y = (200 * (event.clientY - rect.top)) / rect.height
    if (start) {
      activeDrag.current = { pointer: event.pointerId, second: !!drag.second?.hit(x, y, extra) }
      svg.setPointerCapture(event.pointerId)
      setPlayFrom(null)
    }
    if (activeDrag.current?.second && drag.second && second) {
      setExtra(snap(drag.second.value(x), second))
    } else {
      setValue(snap(drag.value(x, y, extra), dial))
    }
  }

  function releasePointer(event: PointerEvent<SVGSVGElement>) {
    if (activeDrag.current?.pointer === event.pointerId) activeDrag.current = null
  }
  // Starting an animation is opt-in. Manual input always takes priority over playback.
  useEffect(() => {
    if (playFrom === null) return
    const span = dial.max - dial.min
    let prev = performance.now()
    let phase = (playFrom - dial.min) / span
    let frame: number
    function advance(now: number) {
      phase = (phase + Math.max(0, Math.min(now - prev, 100)) / 7200) % 2
      prev = now
      const progress = 1 - Math.abs(phase - 1)
      setValue(snap(dial.min + progress * span, dial))
      frame = requestAnimationFrame(advance)
    }
    frame = requestAnimationFrame(advance)
    return () => cancelAnimationFrame(frame)
  }, [playFrom, dial])

  return (
    <figure
      lang="zh-CN"
      aria-label={topic + ' · ' + title}
      className="min-w-0 text-teal-950 [--lab-ink:#123c39] [--lab-trace:#0f8174] [--lab-hot:#c55214] dark:text-teal-50 dark:[--lab-ink:#d6f5ee] dark:[--lab-trace:#56dcc2] dark:[--lab-hot:#ffac6a]"
    >
      <div className="flex items-center justify-between gap-3">
        <h4 className="text-sm font-semibold">{title}</h4>
        <button
          type="button"
          aria-label={t('Reset')}
          onClick={() => {
            setPlayFrom(null)
            setValue(dial.start)
            setExtra(second?.start ?? 0)
          }}
          className="inline-flex min-h-8 shrink-0 items-center gap-1 rounded-lg px-2 text-xs hover:bg-teal-900/10 dark:hover:bg-white/10"
        >
          <RotateCcw size={13} aria-hidden="true" />
          {t('Reset')}
        </button>
      </div>
      <div className="my-2 rounded-xl bg-[#edf5f1] px-1.5 pb-2 pt-1 dark:bg-teal-200/5">
        <svg
          role="img"
          aria-label={facts.join('，')}
          viewBox="0 0 400 200"
          className="mx-auto block w-full max-w-[500px] overflow-hidden"
          style={
            drag
              ? {
                  cursor:
                    drag.axis === 'x' ? 'ew-resize' : drag.axis === 'y' ? 'ns-resize' : 'grab',
                  touchAction: drag.axis === 'x' ? 'pan-y pinch-zoom' : 'pinch-zoom',
                  userSelect: 'none',
                }
              : undefined
          }
          onPointerDown={handlePointer}
          onPointerMove={handlePointer}
          onPointerUp={releasePointer}
          onPointerCancel={releasePointer}
          onLostPointerCapture={releasePointer}
          fill="none"
          strokeLinejoin="round"
          strokeLinecap="round"
        >
          <path d={grid} stroke="var(--lab-trace)" opacity={0.075} />
          {art}
        </svg>
        <div
          className="flex flex-wrap justify-center gap-1.5 text-[12px] font-medium tabular-nums"
          aria-live="off"
        >
          {facts.map(fact => (
            <span key={fact} className="rounded-md bg-white/80 px-2 py-1 dark:bg-white/10">
              {fact}
            </span>
          ))}
        </div>
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          aria-label={playing ? t('Pause') : t('Play')}
          onClick={() => setPlayFrom(playing ? null : value)}
          className="grid size-9 shrink-0 place-items-center rounded-full bg-teal-800 text-white hover:bg-teal-700 dark:bg-teal-300 dark:text-teal-950"
        >
          {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
        </button>
        <DialRow
          dial={dial}
          value={value}
          onChange={n => {
            setPlayFrom(null)
            setValue(n)
          }}
        />
      </div>
      {second && (
        <div className="flex items-center pl-11">
          <DialRow
            dial={second}
            value={extra}
            onChange={n => {
              setPlayFrom(null)
              setExtra(n)
            }}
          />
        </div>
      )}
      <figcaption className="mt-1.5 text-xs leading-relaxed text-teal-900/85 dark:text-teal-100/80">
        {prompt}
      </figcaption>
    </figure>
  )
}

const grid =
  Array.from({ length: 19 }, (_, i) => 'M' + (i + 1) * 20 + ' 0v200').join('') +
  Array.from({ length: 9 }, (_, i) => 'M0 ' + (i + 1) * 20 + 'h400').join('')
