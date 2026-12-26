import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, FileArchive, Loader2, UploadCloud, XCircle } from 'lucide-react'
import { toast } from 'sonner'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { $fetch } from '@/service/http'
import { getAuthToken } from '@/utils/authStorage'
import { cn } from '@/lib/utils'

type Phase = 'idle' | 'uploading' | 'restoring' | 'done' | 'failed'
const R = 70
const C = 2 * Math.PI * R

const fmtSize = (n: number) => (n > 1024 ** 2 ? `${(n / 1024 ** 2).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)

export default function RestoreCard() {
  const { t } = useTranslation()
  const fileRef = useRef<HTMLInputElement>(null)
  const xhrRef = useRef<XMLHttpRequest | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [confirm, setConfirm] = useState('')
  const [phase, setPhase] = useState<Phase>('idle')
  const [pct, setPct] = useState(0)
  const [message, setMessage] = useState('')
  const [drag, setDrag] = useState(false)

  const busy = phase === 'uploading' || phase === 'restoring'
  const green = phase === 'restoring' || phase === 'done'

  // Poll server-side restore progress; the panel restarts at the end, so failed polls are expected.
  useEffect(() => {
    if (phase !== 'restoring') return
    const timer = setInterval(async () => {
      try {
        const st = await $fetch<{ state: string; message?: string }>('/api/backup/restore/status')
        if (st.message) setMessage(st.message)
        if (st.state === 'done') {
          setPhase('done')
          toast.success(t('release080.restoreDone'))
          setTimeout(() => window.location.reload(), 3000)
        } else if (st.state === 'failed') {
          setPhase('failed')
          toast.error(st.message || t('release080.restoreFailed'))
        }
      } catch {
        setMessage(t('release080.restoreRunning'))
      }
    }, 2500)
    return () => clearInterval(timer)
  }, [phase, t])

  const pick = (f?: File | null) => {
    if (!f || busy) return
    if (!f.name.toLowerCase().endsWith('.zip')) return toast.error(t('release080.restoreZipOnly', { defaultValue: 'فقط فایل ZIP قابل قبول است.' }))
    setFile(f)
    setPhase('idle')
    setPct(0)
    setMessage('')
  }

  const start = () => {
    if (!file) return
    const body = new FormData()
    body.append('file', file)
    body.append('confirm', confirm.trim())
    const xhr = new XMLHttpRequest()
    xhrRef.current = xhr
    const base = String(import.meta.env.VITE_BASE_API ?? '').replace(/\/$/, '')
    xhr.open('POST', `${base}/api/backup/restore`)
    const token = getAuthToken()
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    xhr.upload.onprogress = e => e.lengthComputable && setPct(Math.min(100, Math.round((e.loaded / e.total) * 100)))
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        setPct(100)
        setPhase('restoring')
        setMessage(t('release080.restoreStarted'))
      } else {
        let detail = ''
        try { const d = JSON.parse(xhr.responseText).detail; detail = typeof d === 'string' ? d : d ? JSON.stringify(d) : '' } catch { /* ignore */ }
        setPhase('failed')
        setMessage(typeof detail === 'string' && detail ? detail : t('release080.restoreFailed'))
        toast.error(typeof detail === 'string' && detail ? detail : t('release080.restoreFailed'))
      }
    }
    xhr.onerror = () => { setPhase('failed'); setMessage(t('release080.restoreFailed')) }
    setPhase('uploading')
    setPct(0)
    setMessage(t('release080.restoreUploading'))
    xhr.send(body)
  }

  const cancel = () => { xhrRef.current?.abort(); setPhase('idle'); setPct(0); setMessage('') }

  const stroke = phase === 'failed' ? '#ef4444' : green ? 'url(#rg-green)' : 'url(#rg-blue)'
  const steps = [
    { k: 'up', label: t('release080.restoreStepUpload', { defaultValue: 'آپلود' }), on: phase !== 'idle' && phase !== 'failed' || pct > 0, ok: pct >= 100 },
    { k: 'rs', label: t('release080.restoreStepRestore', { defaultValue: 'ریستور' }), on: phase === 'restoring' || phase === 'done', ok: phase === 'done' },
    { k: 'dn', label: t('release080.restoreStepDone', { defaultValue: 'پایان' }), on: phase === 'done', ok: phase === 'done' },
  ]

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UploadCloud className="h-5 w-5" />{t('release080.restoreTitle')}</CardTitle>
        <CardDescription>{t('release080.restoreDescription')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-destructive">{t('release080.restoreWarning')}</p>
        <input ref={fileRef} type="file" accept=".zip,application/zip" className="hidden" onChange={e => { pick(e.target.files?.[0]); e.target.value = '' }} />

        {phase === 'idle' || phase === 'failed' ? (
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            onDragOver={e => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={e => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]) }}
            className={cn(
              'group relative flex w-full flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition-all duration-300',
              'bg-gradient-to-br from-primary/10 via-transparent to-accent/20',
              drag ? 'scale-[1.02] border-primary shadow-[0_0_30px_-5px_hsl(var(--primary))]' : 'border-primary/40 hover:border-primary hover:shadow-[0_0_24px_-8px_hsl(var(--primary))]',
            )}
          >
            <span className="relative flex h-16 w-16 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-lg transition-transform duration-300 group-hover:-translate-y-1">
              {file ? <FileArchive className="h-8 w-8 text-primary-foreground" /> : <UploadCloud className="h-8 w-8 text-primary-foreground" />}
            </span>
            {file ? (
              <span className="space-y-1">
                <span className="block max-w-[16rem] truncate text-sm font-semibold" dir="ltr">{file.name}</span>
                <span className="block text-xs text-muted-foreground">{fmtSize(file.size)} · {t('release080.restoreChange', { defaultValue: 'برای تغییر فایل لمس کنید' })}</span>
              </span>
            ) : (
              <span className="space-y-1">
                <span className="block text-sm font-semibold">{t('release080.restoreDrop', { defaultValue: 'فایل بکاپ را اینجا رها کنید' })}</span>
                <span className="block text-xs text-muted-foreground">{t('release080.restoreDropHint', { defaultValue: 'یا برای انتخاب فایل لمس کنید (ZIP)' })}</span>
              </span>
            )}
          </button>
        ) : (
          <div className="flex flex-col items-center gap-4 py-2">
            <div className="relative h-44 w-44">
              <svg viewBox="0 0 180 180" className="h-full w-full -rotate-90 text-primary">
                <defs>
                  <linearGradient id="rg-blue" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="currentColor" /><stop offset="100%" stopColor="currentColor" stopOpacity=".6" /></linearGradient>
                  <linearGradient id="rg-green" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="#4ade80" /><stop offset="100%" stopColor="#10b981" /></linearGradient>
                </defs>
                <circle cx="90" cy="90" r={R} fill="none" stroke="currentColor" strokeOpacity=".12" strokeWidth="12" />
                <circle cx="90" cy="90" r={R} fill="none" stroke={stroke} strokeWidth="12" strokeLinecap="round"
                  strokeDasharray={C} strokeDashoffset={C * (1 - pct / 100)}
                  className={cn('transition-all duration-300', green && 'drop-shadow-[0_0_10px_rgba(16,185,129,.8)]')} />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                {phase === 'done' ? <CheckCircle2 className="h-12 w-12 text-emerald-400" />
                  : phase === 'restoring' ? <Loader2 className="h-10 w-10 animate-spin text-emerald-400" />
                  : <span className="text-3xl font-bold tabular-nums">{pct}%</span>}
                <span className={cn('mt-1 text-xs', green ? 'text-emerald-400' : 'text-muted-foreground')}>
                  {phase === 'uploading' ? t('release080.restoreStepUpload', { defaultValue: 'آپلود' }) : phase === 'restoring' ? t('release080.restoreRunning') : t('release080.restoreStepDone', { defaultValue: 'پایان' })}
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              {steps.map((s, i) => (
                <div key={s.k} className="flex items-center gap-2">
                  <span className={cn('rounded-full px-3 py-1 transition-colors', s.ok ? 'bg-emerald-500/20 text-emerald-400' : s.on ? 'bg-primary/20 text-primary' : 'bg-muted text-muted-foreground')}>{s.label}</span>
                  {i < steps.length - 1 && <span className="text-muted-foreground">›</span>}
                </div>
              ))}
            </div>
          </div>
        )}

        {(phase === 'idle' || phase === 'failed') && (
          <div className="space-y-2">
            <label className="block text-sm text-muted-foreground">{t('release080.restoreConfirmLabel')}</label>
            <Input dir="ltr" placeholder="RESTORE" value={confirm} onChange={e => setConfirm(e.target.value)} />
          </div>
        )}
        {message && <p className={cn('text-center text-sm', phase === 'failed' ? 'text-destructive' : 'text-muted-foreground')}>{phase === 'failed' && <XCircle className="mr-1 inline h-4 w-4" />}{message}</p>}

        {phase === 'uploading' ? (
          <Button variant="outline" className="w-full" onClick={cancel}>{t('cancel', { defaultValue: 'لغو' })}</Button>
        ) : phase === 'idle' || phase === 'failed' ? (
          <Button variant="destructive" className="w-full" onClick={start} disabled={!file || confirm.trim() !== 'RESTORE'}>
            <UploadCloud className="mr-2 h-4 w-4" />{t('release080.restoreButton')}
          </Button>
        ) : null}
      </CardContent>
    </Card>
  )
}
