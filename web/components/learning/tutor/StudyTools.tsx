'use client'

import { type ReactNode, useEffect, useRef, useState } from 'react'
import { BookOpen, Copy, Download, ExternalLink, FileUp, RefreshCw, X } from 'lucide-react'
import { MathPapers } from '@/components/learning/practice/MathPapers'
import type { Course } from './course'
import { syncWarning } from './course'
import s from './Tutor.module.css'

const labels = { close: '关闭' }

export function StudyModal({
  title,
  children,
  wide,
  onClose,
  busy = false,
}: {
  title: string
  children: ReactNode
  wide?: boolean
  busy?: boolean
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = dialog.current
    el?.showModal()
    return () => el?.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      className={s.dialog}
      data-wide={wide}
      aria-label={title}
      onCancel={event => {
        event.preventDefault()
        if (!busy) onClose()
      }}
      onClick={event => {
        if (event.target === dialog.current && !busy) onClose()
      }}
    >
      <div className={s.modalBody}>
        <div className={s.modalHead}>
          <h2>{title}</h2>
          <button
            type="button"
            className={s.iconButton}
            disabled={busy}
            aria-label={labels.close}
            onClick={onClose}
          >
            <X size={18} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

export function PaperLibrary({
  state,
  onPractice,
  onSaved,
}: {
  state: Course
  onPractice: (tags: string[], id: number) => void
  onSaved: () => void
}) {
  return (
    <>
      <p className={s.info}>
        <FileUp size={18} />
        {'上传可选中文字的 PDF，先预览拆题与知识点，再确认入库。当前题库共有 ' +
          (state.bank.curated + state.bank.paper) +
          ' 道原卷题，含 ' +
          state.bank.curated +
          ' 道已核对的精选题。'}
      </p>
      <MathPapers onSaved={onSaved} onPractice={onPractice} />
    </>
  )
}

export function VaultTools({
  state,
  busy,
  onSync,
  onDownload,
}: {
  state: Course
  busy: boolean
  onSync: (read: boolean) => void
  onDownload: () => void
}) {
  const { vault } = state
  const [copied, setCopied] = useState('')
  const warning = syncWarning(vault)
  const conflicts = [...(vault.conflicts ?? []), ...(vault.skipped ?? [])]
  const entry =
    vault.path && vault.entry
      ? vault.path + (vault.path.includes('\\') ? '\\' : '/') + vault.entry
      : null
  return (
    <div className={s.stack}>
      <div className={s.info}>
        <BookOpen size={18} />
        <div>
          <strong>{warning || '学习地图已生成'}</strong>
          <p>
            {vault.knowledge_base
              ? '已连接 DeepTutor 知识库「' + vault.knowledge_base + '」。'
              : '使用独立的本地学习库。'}
            {'包含学习地图、Canvas 画布、知识点和你的补充。'}
          </p>
        </div>
      </div>
      {vault.path && (
        <>
          <p>
            {
              '首次使用时，打开 Obsidian 的仓库管理器，选择「打开本地仓库」，再粘贴下面的文件夹路径。'
            }
          </p>
          <div className={s.pathBox}>
            <code>{vault.path}</code>
            <button
              type="button"
              className={s.textButton}
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(vault.path!)
                  setCopied('已复制')
                } catch {
                  setCopied('请手动复制上方路径')
                }
              }}
            >
              <Copy size={14} />
              {copied || '复制路径'}
            </button>
          </div>
          <div className={s.buttonRow}>
            <a className={s.secondary} href="obsidian://choose-vault">
              <ExternalLink size={15} />
              {'管理仓库'}
            </a>
            {entry && (
              <a className={s.primary} href={'obsidian://open?path=' + encodeURIComponent(entry)}>
                {'已添加，打开学习地图'}
                <ExternalLink size={15} />
              </a>
            )}
          </div>
        </>
      )}
      <p>
        {
          '网页建库、记录结论和批改后会自动更新文件。在 Obsidian 中，直接写在知识点页末的「我的补充」下方，再回到这里读取。'
        }
      </p>
      {conflicts.length > 0 && (
        <div className={s.warning}>
          {vault.conflicts?.length
            ? '网页与本地版本不同。请保留新内容，手动合并后再同步。'
            : '以下页面有本地补充，请先读取。'}
          {conflicts.map(file => (
            <div key={file}>{file}</div>
          ))}
        </div>
      )}
      <div className={s.buttonRow}>
        <button className={s.primary} disabled={busy} onClick={() => onSync(true)}>
          <RefreshCw size={15} />
          {'读取我的补充'}
        </button>
        <button className={s.secondary} disabled={busy} onClick={() => onSync(false)}>
          {'更新学习库'}
        </button>
        <button className={s.secondary} disabled={busy} onClick={onDownload}>
          <Download size={15} />
          {'下载 ZIP'}
        </button>
      </div>
      <p className={s.fine}>
        {'下载仅包含本次课程生成的页面和个人补充。解压后的副本与网页不会自动同步。'}
      </p>
    </div>
  )
}
