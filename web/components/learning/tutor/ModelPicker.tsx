'use client'

import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { Check, ExternalLink, Image as ImageIcon, Monitor, RefreshCw, Type } from 'lucide-react'
import { StudyModal } from './StudyTools'
import { localModel } from './course'
import { getTutorModel, saveTutorModel } from './requests'
import type { TutorModel, TutorModelChoices } from './types'
import s from './Tutor.module.css'

type Props = {
  onUpdate: (model: TutorModel) => void
  onClose: () => void
  warning?: string
}

const settings = [
  ['/settings/quick-setup', '快速配置'],
  ['/settings#connections', '自定义连接'],
  ['/settings#llm', '管理模型'],
]

export function ModelPicker({ onUpdate, onClose, warning }: Props) {
  const group = useId()
  const [choices, setChoices] = useState<TutorModelChoices | null>(null)
  const [pending, setPending] = useState<string | null>(null)
  const selected = pending ?? choices?.selected ?? ''
  const changed = choices?.selected !== selected
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const savingRef = useRef(false)
  const reload = useCallback(() => {
    if (savingRef.current) return
    setError('')
    setLoading(true)
    setRefresh(n => n + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function load() {
      try {
        const data = await getTutorModel(signal)
        if (signal.aborted) return
        setChoices(data)
        setPending(draft =>
          draft && !data.options.some(option => option.id === draft) ? null : draft
        )
        // The user may have removed or replaced the previous model in Settings.
        // Never silently select the first available option.
        onUpdate(data.model)
      } catch {
        if (!signal.aborted) {
          setChoices(null)
          setError('无法读取可用模型。请刷新列表，或关闭后继续本地学习。')
        }
      } finally {
        if (!signal.aborted) setLoading(false)
      }
    }
    void load()
    window.addEventListener('focus', reload)
    return () => {
      controller.abort()
      window.removeEventListener('focus', reload)
    }
  }, [refresh, onUpdate, reload])

  async function apply() {
    if (!choices || savingRef.current || loading || error || !changed) return
    savingRef.current = true
    setSaving(true)
    setError('')
    try {
      const result = await saveTutorModel(selected)
      onUpdate(result.model)
      if (result.selected !== selected) {
        setChoices(result)
        setPending(null)
        setError('所选模型已不可用，请刷新列表后重新选择。')
        return
      }
      onClose()
    } catch (reason) {
      setPending(null)
      if (reason instanceof Error && reason.name === 'TutorModelUnavailable') {
        setError(
          choices.admin
            ? '请到设置中检查大模型 API、密钥和模型名称，测试通过后刷新列表。'
            : '模型连接不可用，请联系管理员，或刷新列表后选择其他模型。'
        )
      } else {
        // The server may already have applied the choice. Require a fresh read
        // and fresh consent before sending anything else.
        onUpdate(localModel)
        setError(
          reason instanceof Error && reason.name === 'TutorModelChanged'
            ? '所选模型已不可用，请刷新列表后重新选择。'
            : '未能确认模型选择，请刷新列表后重试。'
        )
      }
    } finally {
      savingRef.current = false
      setSaving(false)
    }
  }

  return (
    <StudyModal title={'家教模型'} busy={saving} onClose={onClose}>
      <div className={s.stack}>
        {warning && (
          <p role="alert" className={s.warning}>
            {warning}
          </p>
        )}
        <div className={s.row}>
          <strong>{'选择答疑与诊断使用的模型'}</strong>
          <button
            type="button"
            className={s.textButton}
            disabled={loading || saving}
            onClick={reload}
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} aria-hidden />
            {loading ? '读取中…' : '刷新列表'}
          </button>
        </div>
        {error && (
          <p role="alert" className={s.warning}>
            {error}
          </p>
        )}
        {choices && (
          <>
            <fieldset className={s.modelList} disabled={saving || loading || !!error}>
              <legend className="sr-only">{'可用模型'}</legend>
              {[{ id: '', name: '仅本地', vision: false }, ...choices.options].map(option => {
                const Icon = !option.id ? Monitor : option.vision ? ImageIcon : Type
                return (
                  <label
                    key={option.id}
                    className={s.modelChoice}
                    data-selected={selected === option.id}
                  >
                    <Icon size={18} aria-hidden />
                    <span>
                      <strong>{option.name}</strong>
                      <small>
                        {!option.id
                          ? '本地核对和学习卡答疑，不调用模型'
                          : option.vision
                            ? '文字答疑、题图与拍照诊断'
                            : '文字答疑和文字步骤诊断'}
                      </small>
                    </span>
                    <input
                      type="radio"
                      name={group}
                      checked={selected === option.id}
                      onChange={() => setPending(option.id)}
                    />
                  </label>
                )
              })}
            </fieldset>
            {choices.admin ? (
              <div className={s.modelSetup}>
                <strong>{'配置大模型 API'}</strong>
                <p>
                  {
                    '在「快速配置」选择服务商并填写自己的 API Key。使用自定义服务时，先添加连接，再到「管理模型」添加模型。保存后返回这里选择。'
                  }
                </p>
                <div className={s.buttonRow}>
                  {settings.map(([href, text]) => (
                    <a
                      key={href}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={s.textButton}
                    >
                      {text}
                      <ExternalLink size={13} aria-hidden />
                    </a>
                  ))}
                </div>
              </div>
            ) : (
              <p className={s.fine}>
                {'这里只展示你的账号可用的模型。如需添加服务或开通图片诊断，请联系管理员。'}
              </p>
            )}
            <p className={s.fine}>
              {
                '切换模型会保留文字草稿并移除解答图。只有主动选择 AI 诊断或 AI 答疑并提交，内容才会发送给模型。'
              }
            </p>
            <div className={s.row}>
              <button type="button" disabled={saving} className={s.secondary} onClick={onClose}>
                {'取消'}
              </button>
              <button
                type="button"
                className={s.primary}
                disabled={loading || saving || !!error || (!changed && !warning)}
                onClick={changed ? apply : onClose}
              >
                <Check size={15} aria-hidden />
                {saving
                  ? '保存中…'
                  : !changed && warning
                    ? selected
                      ? '确认当前模型'
                      : '继续本地学习'
                    : '应用选择'}
              </button>
            </div>
          </>
        )}
      </div>
    </StudyModal>
  )
}
