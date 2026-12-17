import { useState } from 'react'
import { Activity, RefreshCw, Wifi, ShieldCheck, Clock3 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { fetcher } from '@/service/http'

type Probe = { status?: string; error?: string; latency_ms?: number | null; packet_loss_percent?: number | null; sent?: number; received?: number }
const errText = (v: unknown): string => {
  if (!v) return ''
  if (typeof v === 'string') return v
  if (Array.isArray(v)) return v.map(errText).filter(Boolean).join(' · ')
  if (typeof v === 'object') {
    const o = v as Record<string, unknown>
    if (typeof o.msg === 'string') return o.msg
    return Object.entries(o).map(([k, x]) => `${k}: ${errText(x)}`).join(' · ')
  }
  return String(v)
}
type HostResult = { id: number; remark?: string; address?: string; port?: number; status?: string; icmp?: Probe; tcp?: Probe; tls?: Probe; error?: string }

export default function HostsHealthPage() {
  const { t } = useTranslation()
  const [results, setResults] = useState<HostResult[]>([])
  const [checkedAt, setCheckedAt] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async () => {
    setBusy(true); setError('')
    try {
      const data = await fetcher<{ results: HostResult[]; checked_at: string }>('/api/host/health')
      setResults(data.results || []); setCheckedAt(data.checked_at || '')
    } catch (e: any) { setError(errText(e?.data?.detail) || errText(e?.message) || t('release080.failed')) }
    finally { setBusy(false) }
  }
  const cell = (p?: Probe) => p?.status === 'ok' ? `${p.latency_ms ?? '—'} ms` : t(`release080.status.${p?.status || 'unknown'}`)
  return <div className="w-full space-y-4 p-4">
    <Card><CardHeader className="flex flex-row items-center justify-between gap-3">
      <div><CardTitle className="flex items-center gap-2"><Activity className="h-5 w-5"/>{t('release080.hostHealth')}</CardTitle>
      <CardDescription>{t('release080.hostHealthDescription')}</CardDescription></div>
      <Button onClick={run} disabled={busy}><RefreshCw className={`mr-2 h-4 w-4 ${busy ? 'animate-spin' : ''}`}/>{busy ? t('release080.checking') : t('release080.checkAll')}</Button>
    </CardHeader></Card>
    {error && <Card><CardContent className="p-4 text-sm text-destructive">{error}</CardContent></Card>}
    {checkedAt && <p className="text-xs text-muted-foreground"><Clock3 className="mr-1 inline h-3 w-3"/>{t('release080.lastChecked')}: {new Date(checkedAt).toLocaleString()}</p>}
    {results.length === 0 && !busy ? <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('release080.pressCheck')}</CardContent></Card> :
    <div className="grid gap-3 xl:grid-cols-2">{results.map(h => <Card key={h.id}><CardHeader className="pb-2">
      <div className="flex items-center justify-between gap-2"><CardTitle className="text-base">{h.remark || h.address || `Host #${h.id}`}</CardTitle><Badge variant={h.icmp?.status === 'ok' || h.tcp?.status === 'ok' ? 'default' : 'destructive'}>{t(`release080.status.${h.status || 'checked'}`)}</Badge></div>
      <CardDescription>{h.address}:{h.port}{h.error ? ` — ${h.error}` : ''}</CardDescription>
    </CardHeader><CardContent className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
      <div><div className="text-muted-foreground"><Wifi className="mr-1 inline h-3.5 w-3.5"/>ICMP</div><b>{cell(h.icmp)}</b></div>
      <div><div className="text-muted-foreground">TCP</div><b>{cell(h.tcp)}</b>{h.tcp?.error && <div className="truncate text-[10px] text-destructive" title={h.tcp.error}>{h.tcp.error}</div>}</div>
      <div><div className="text-muted-foreground"><ShieldCheck className="mr-1 inline h-3.5 w-3.5"/>TLS</div><b>{cell(h.tls)}</b></div>
      <div><div className="text-muted-foreground">{t('release080.packetLoss')}</div><b>{h.icmp?.packet_loss_percent ?? '—'}{h.icmp?.packet_loss_percent == null ? '' : '%'}</b></div>
    </CardContent></Card>)}</div>}
  </div>
}
