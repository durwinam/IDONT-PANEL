import { Input } from '@/components/ui/input'
import { $fetch } from '@/service/http'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

const PRESETS = [0.5, 1, 1.5, 2, 3]
const GB = 1024 ** 3

type Settings = { usage_coefficient: number; data_limit: number; used_bytes: number; limit_reached: boolean }
type Pending = { tag: string; value: number; limit: number; reset?: boolean }

export function InboundCoefficientField({ tag }: { tag: string }) {
  const { i18n } = useTranslation()
  const fa = i18n.language.startsWith('fa')
  const [value, setValue] = useState('1')
  const [limit, setLimit] = useState('0')
  const [usage, setUsage] = useState({ used: 0, reached: false })
  const [status, setStatus] = useState<'loading' | 'idle' | 'saving' | 'saved' | 'error'>('loading')
  const pending = useRef<Pending | null>(null)
  const timer = useRef<number | undefined>(undefined)

  const flush = async () => {
    window.clearTimeout(timer.current)
    const next = pending.current
    if (!next) return
    pending.current = null
    setStatus('saving')
    try {
      const r = await $fetch<Settings>('/api/inbound-coefficient', {
        method: 'PUT',
        body: { inbound_tag: next.tag, usage_coefficient: next.value, data_limit: next.limit, reset_usage: !!next.reset },
      })
      setUsage({ used: r.used_bytes, reached: r.limit_reached })
      setStatus('saved')
    } catch {
      setStatus('error')
      toast.error(fa ? 'ضریب ذخیره نشد' : 'Multiplier was not saved')
    }
  }

  useEffect(() => {
    if (!tag) return
    let alive = true
    setStatus('loading')
    // Wait for the tag to stop changing while it is being typed.
    const id = window.setTimeout(() => {
      $fetch<Settings>('/api/inbound-coefficient', { query: { inbound_tag: tag } })
        .then(r => {
          if (!alive) return
          setValue(String(r.usage_coefficient))
          setLimit(String(Number((r.data_limit / GB).toFixed(3))))
          setUsage({ used: r.used_bytes, reached: r.limit_reached })
          setStatus('idle')
        })
        .catch(() => alive && setStatus('error'))
    }, 400)
    return () => {
      alive = false
      window.clearTimeout(id)
      void flush()
    }
  }, [tag])

  const schedule = (raw: string, rawLimit: string, delay = 700, reset = false) => {
    setValue(raw)
    setLimit(rawLimit)
    window.clearTimeout(timer.current)
    const n = Number(raw)
    const gb = Number(rawLimit)
    if (raw.trim() === '' || rawLimit.trim() === '' || !Number.isFinite(n) || n < 0 || n > 1000 || !Number.isFinite(gb) || gb < 0) {
      pending.current = null
      return
    }
    pending.current = { tag, value: n, limit: Math.round(gb * GB), reset }
    timer.current = window.setTimeout(() => void flush(), delay)
  }
  const change = (raw: string, delay?: number) => schedule(raw, limit, delay)

  const disabled = !tag || status === 'loading'
  const note = {
    loading: '…',
    idle: '',
    saving: fa ? 'در حال ذخیره…' : 'Saving…',
    saved: fa ? 'ذخیره شد' : 'Saved',
    error: fa ? 'خطا در ارتباط' : 'Request failed',
  }[status]

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm font-medium">
        <span>{fa ? 'ضریب مصرف' : 'Traffic multiplier'}</span>
        <span className="text-muted-foreground text-xs" aria-live="polite">{note}</span>
      </div>
      <Input type="number" inputMode="decimal" min={0} max={1000} step="any" dir="ltr" disabled={disabled} value={value} onChange={e => change(e.target.value)} onBlur={() => void flush()} />
      <div className="flex gap-1.5" dir="ltr">
        {PRESETS.map(p => (
          <button
            key={p}
            type="button"
            disabled={disabled}
            aria-pressed={Number(value) === p}
            onClick={() => change(String(p), 0)}
            className="border-border/60 aria-pressed:border-primary aria-pressed:bg-primary/15 flex-1 rounded-lg border py-1.5 text-xs disabled:opacity-50"
          >
            {p}×
          </button>
        ))}
      </div>
      <p className="text-muted-foreground text-xs">
        {fa ? 'خودکار ذخیره می‌شود. ۲ یعنی هر ۱ گیگ، ۲ گیگ از کاربر کم شود. ضریب جداگانهٔ نود اولویت دارد.' : 'Saves automatically. 2 means 1 GB of traffic bills as 2 GB. A per-node override wins.'}
      </p>
      <div className="pt-1 text-sm font-medium">{fa ? 'سقف حجم اینباند (گیگابایت)' : 'Inbound data cap (GB)'}</div>
      <Input type="number" inputMode="decimal" min={0} step="any" dir="ltr" disabled={disabled} value={limit} onChange={e => schedule(value, e.target.value)} onBlur={() => void flush()} />
      <div className="text-muted-foreground flex items-center justify-between gap-2 text-xs">
        <span className={usage.reached ? 'text-destructive' : undefined}>
          {fa ? 'مصرف‌شده: ' : 'Used: '}
          <bdi dir="ltr">{(usage.used / GB).toFixed(2)} GB</bdi>
          {usage.reached && (fa ? ' — اینباند قطع شده' : ' — inbound stopped')}
        </span>
        {usage.used > 0 && (
          <button type="button" disabled={disabled} className="text-primary" onClick={() => schedule(value, limit, 0, true)}>
            {fa ? 'صفر کردن مصرف' : 'Reset usage'}
          </button>
        )}
      </div>
      <p className="text-muted-foreground text-xs">{fa ? '۰ یعنی نامحدود. هر ۱ ترا = ۱۰۲۴ گیگ. مجموع ترافیک واقعی همهٔ نودها (بدون ضریب).' : '0 = unlimited. 1 TB = 1024 GB. Real traffic across all nodes (multiplier not applied).'}</p>
    </div>
  )
}
