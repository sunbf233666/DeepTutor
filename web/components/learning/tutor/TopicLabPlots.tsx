import type { ReactElement } from 'react'

export type Dial = {
  label: string
  start: number
  min: number
  max: number
  step: number
  unit?: string
}

export type Experiment = {
  title: string
  prompt: string
  dial: Dial
  second?: Dial
  // Convert a point in the SVG viewBox to a parameter. A single gesture adjusts
  // one control so that dragging across a different handle won't retarget it.
  drag?: {
    axis: 'x' | 'y' | 'xy'
    value: (x: number, y: number, extra: number) => number
    second?: { hit: (x: number, y: number, extra: number) => boolean; value: (x: number) => number }
  }
  plot: (value: number, extra: number) => [ReactElement, string[]]
  steps?: (value: number, extra: number) => string[]
}

export const ink = 'var(--lab-ink)'
export const trace = 'var(--lab-trace)'
export const hot = 'var(--lab-hot)'
export const fmt = (n: number, digits = 2) => String(Number(n.toFixed(digits)))
export const angle = (degrees: number) => (degrees * Math.PI) / 180

// Render in the same 400×200 viewBox in every lab. The readout underneath remains
// full-sized text when the SVG scales down in a narrow study pane.
export function Label({
  x,
  y,
  text,
  color = ink,
  anchor = 'middle',
}: {
  x: number
  y: number
  text: string | number
  color?: string
  anchor?: 'start' | 'end' | 'middle'
}) {
  return (
    <text x={x} y={y} textAnchor={anchor} fill={color} fontSize={14} fontWeight={550}>
      {text}
    </text>
  )
}

export function Dot({ x, y, color = hot }: { x: number; y: number; color?: string }) {
  return (
    <g fill={color}>
      <circle cx={x} cy={y} r={9} fillOpacity={0.13} />
      <circle cx={x} cy={y} r={4.5} />
    </g>
  )
}

export function Axes({ x = 200, y = 100 }: { x?: number; y?: number }) {
  return (
    <path
      d={'M14 ' + y + 'H386m-5 -4l5 4 -5 4 M' + x + ' 188V12m-4 5l4 -5 4 5'}
      stroke={ink}
      opacity={0.42}
      strokeWidth={1.25}
    />
  )
}

export function curve(start: number, end: number, f: (n: number) => [number, number]) {
  return Array.from({ length: 121 }, (_, i) =>
    f(start + ((end - start) * i) / 120)
      .map(v => fmt(v))
      .join(',')
  ).join(' ')
}
