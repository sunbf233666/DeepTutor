'use client'

import { MathText } from './MathText'

import { type FormEvent, type Ref, useEffect, useImperativeHandle, useRef, useState } from 'react'
import {
  ArrowUp,
  BookMarked,
  Check,
  ChevronRight,
  CircleDashed,
  LoaderCircle,
  MessageCircle,
  NotebookPen,
  Pencil,
  Send,
  Sparkles,
} from 'lucide-react'
import type { Course } from './course'
import { modelButton, modelIdentity, syncWarning } from './course'
import { useTutorDrafts, type TutorDrafts } from './useTutorDrafts'
import s from './Tutor.module.css'

const labels = { history: '家教对话记录', message: '给数学家教发消息', note: '我的补充' }

type Props = {
  state: Course
  busy: boolean
  onSend: (message: string, ai: boolean) => Promise<boolean>
  onSave: (text: string, previous: string) => Promise<boolean>
  onPick: (topic: string) => void
  onVault: () => void
  onModel: () => void
  discuss?: Ref<() => void>
}

type NoteEdit = { draft: string; original: string }
type ChatDraft = { message: string; edit: NoteEdit | null }

export function Conversation(props: Props) {
  const drafts = useTutorDrafts<ChatDraft>()
  const { current, model } = props.state
  // Remount the editor (and clear AI consent) on topic/provider changes.
  const key = JSON.stringify([current.name, modelIdentity(model)])
  return <ConversationEditor key={key} {...props} drafts={drafts} />
}

function ConversationEditor({
  state,
  busy,
  onSend,
  onSave,
  onPick,
  onVault,
  onModel,
  discuss,
  drafts,
}: Props & { drafts: TutorDrafts<ChatDraft> }) {
  const { current, model, history, vault } = state
  const last = state.attempts[0]
  const missed = ['partial', 'incorrect'].includes(last?.review.verdict)
  const [message, setMessage] = useState(() => drafts.read(current.name)?.message ?? '')
  const [ai, setAi] = useState(false)
  const [edit, setEdit] = useState(() => drafts.read(current.name)?.edit ?? null)
  useEffect(() => {
    // Preserve the original note for the server's concurrent-edit check.
    drafts.save(current.name, message || edit ? { message, edit } : null)
  }, [drafts, current.name, message, edit])
  const feed = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const samples = ['这个知识点最容易错在哪？', '给我举一个例子', '记住刚才的结论']
  const example =
    current.name === '等差数列'
      ? '我发现等差数列从第一项到第 n 项只走了 n−1 步'
      : '我发现' + current.name + '的关键是'
  const warning = syncWarning(vault)
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight
  }, [history, busy])
  useImperativeHandle(
    discuss,
    () => () => {
      setMessage(draft => draft || (missed ? '我刚才哪一步错了？' : '请讲解一下上一题的解题思路'))
      // Wait until the panel is visible. Never submit on the learner's behalf.
      requestAnimationFrame(() => input.current?.focus())
    },
    [missed]
  )
  function fill(text: string) {
    setMessage(text)
    input.current?.focus()
  }
  async function send(event: FormEvent) {
    event.preventDefault()
    if (!message.trim() || busy) return
    if (await onSend(message.trim(), ai && model.configured)) setMessage('')
  }
  return (
    <div className={s.stack}>
      <section className={s.sheet}>
        <div className={s.row}>
          <h2 className={s.sectionTitle}>
            <MessageCircle size={17} />
            {'家教对话'}
          </h2>
          <div className={s.buttonRow}>
            <button type="button" className={s.textButton} disabled={busy} onClick={onModel}>
              {model.configured ? model.name + ' · ' : ''}
              {modelButton(model)}
            </button>
            <label className={s.toggle}>
              <input
                type="checkbox"
                checked={ai && model.configured}
                disabled={busy}
                onChange={event => {
                  if (!model.configured || !model.revision) onModel()
                  else setAi(event.currentTarget.checked)
                }}
              />
              <Sparkles size={14} />
              {'AI 答疑'}
            </label>
          </div>
        </div>
        <div ref={feed} className={s.feed} role="log" aria-label={labels.history}>
          <div className={s.reply}>
            <small>{'数学家教 · ' + current.name}</small>
            <p>
              {
                '哪里没想通？我们可以从一步算式开始。说“我发现……”或“记住刚才的结论”，我会把你的想法整理到对应的知识点。'
              }
            </p>
          </div>
          {history.map((turn, i) =>
            turn.role === 'user' ? (
              <p key={i} className={s.student}>
                {turn.content}
              </p>
            ) : (
              <div key={i} className={s.reply}>
                <small>{turn.source === 'model' ? 'AI 家教' : '本地学习卡'}</small>
                <p>
                  <MathText text={turn.content} />
                </p>
                {turn.saved && turn.topic && (
                  <button
                    className={s.textButton}
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      turn.topic === current.name
                        ? document
                            .getElementById('current-tutor-note')
                            ?.scrollIntoView({ block: 'nearest' })
                        : onPick(turn.topic!)
                    }
                  >
                    <BookMarked size={14} />
                    {'已归档 · ' + turn.topic}
                    <ChevronRight size={13} />
                  </button>
                )}
              </div>
            )
          )}
          {busy && (
            <span className={s.fine}>
              <LoaderCircle size={15} className="animate-spin" />
              {' 正在处理…'}
            </span>
          )}
        </div>
        <div className={s.chips}>
          {last && (
            <button
              className={s.pill}
              type="button"
              disabled={busy}
              onClick={() => fill(missed ? '我刚才哪一步错了？' : '请给刚才这道题一个提示')}
            >
              {missed ? '追问上一题' : '上一题提示'}
            </button>
          )}
          {missed && (
            <button
              className={s.pill}
              type="button"
              disabled={busy}
              onClick={() => fill('记住这道题的错因')}
            >
              {'记录错因'}
            </button>
          )}
          {samples.slice(0, history.length ? 3 : 2).map(text => (
            <button
              type="button"
              key={text}
              disabled={busy}
              className={s.pill}
              onClick={() => fill(text)}
            >
              {text}
            </button>
          ))}
          <button className={s.pill} disabled={busy} onClick={() => fill(example)}>
            <NotebookPen size={13} />
            {'我发现…'}
          </button>
        </div>
        <form onSubmit={send} className={s.chatBox}>
          <textarea
            ref={input}
            aria-label={labels.message}
            rows={3}
            value={message}
            maxLength={2000}
            disabled={busy}
            onChange={event => setMessage(event.currentTarget.value)}
            placeholder={'试试说“' + example + '”'}
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
          />
          <div className={s.row}>
            <span className={s.fine}>{message.length + ' / 2000'}</span>
            <button className={s.primary} disabled={busy || !message.trim()}>
              {ai ? '发送给 AI' : '发送'}
              {ai ? <Send size={15} /> : <ArrowUp size={16} />}
            </button>
          </div>
        </form>
        <p className={s.fine}>
          {ai
            ? '提问会将消息、学习卡和最近 6 条对话交给 ' +
              model.name +
              '。追问上次作答时会附上该题作答摘要，不含图片。请核对模型的结论。'
            : '本地模式使用学习卡和笔记规则，不调用模型。' +
              (model.configured
                ? '勾选 AI 答疑后再发送可向模型提问。'
                : '使用 AI 答疑前，请先配置大模型 API。')}
        </p>
      </section>
      <section className={s.sheet} id="current-tutor-note">
        <div className={s.row}>
          <h2 className={s.sectionTitle}>
            <NotebookPen size={17} />
            {'我的补充'}
          </h2>
          {!edit && (
            <button
              type="button"
              className={s.textButton}
              disabled={busy}
              onClick={() => setEdit({ draft: current.note, original: current.note })}
            >
              <Pencil size={14} />
              {'编辑笔记'}
            </button>
          )}
        </div>
        {edit ? (
          <>
            <textarea
              className={s.noteBox}
              rows={6}
              value={edit.draft}
              disabled={busy}
              maxLength={4000}
              aria-label={labels.note}
              onChange={event => setEdit({ ...edit, draft: event.currentTarget.value })}
            />
            <div className={s.buttonRow}>
              <button
                type="button"
                className={s.primary}
                disabled={busy}
                onClick={async () => {
                  if (await onSave(edit.draft, edit.original)) setEdit(null)
                }}
              >
                <Check size={15} />
                {'保存笔记'}
              </button>
              <button
                type="button"
                className={s.textButton}
                disabled={busy}
                onClick={() => setEdit(null)}
              >
                {'取消'}
              </button>
            </div>
          </>
        ) : (
          <p className={s.paragraph}>
            {current.note || '你的第一条结论会显示在这里，也可以直接编辑补充。'}
          </p>
        )}
        <button type="button" className={s.textButton} onClick={onVault}>
          {warning ? <CircleDashed size={14} /> : <Check size={14} />}
          {warning || '已同步到 Obsidian 学习库'}
          <ChevronRight size={13} />
        </button>
      </section>
    </div>
  )
}
