import { useEffect, useState } from 'react'
import { Activity, RefreshCw, Database, Server, Cpu } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { fetcher } from '@/service/http'

type Health = { checked_at: string; checks: Record<string, { status?: string; latency_ms?: number; cpu_percent?: number; memory_percent?: number }> }
export default function SystemHealthPage() {
  const { t } = useTranslation()
  const [data, setData] = useState<Health | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const refresh = async () => { setBusy(true); setError(''); try { setData(await fetcher<Health>('/api/system/health/detailed')) } catch (e: any) { setError(e?.data?.detail || e?.message || t('release080.failed')) } finally { setBusy(false) } }
  useEffect(() => { void refresh() }, [])
  const icons: Record<string, any> = { database: Database, process: Cpu, api: Server }
  return <div className="w-full space-y-4 p-4">
    <Card><CardHeader className="flex flex-row items-center justify-between gap-3"><div><CardTitle className="flex items-center gap-2"><Activity className="h-5 w-5"/>{t('release080.systemHealth')}</CardTitle><CardDescription>{t('release080.systemHealthDescription')}</CardDescription></div><Button variant="outline" onClick={refresh} disabled={busy}><RefreshCw className={`mr-2 h-4 w-4 ${busy ? 'animate-spin' : ''}`}/>{t('refresh')}</Button></CardHeader></Card>
    {error && <Card><CardContent className="p-4 text-sm text-destructive">{error}</CardContent></Card>}
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(data?.checks || {}).map(([key, value]) => { const Icon = icons[key] || Server; return <Card key={key}><CardContent className="flex items-center justify-between gap-3 p-4"><div className="flex items-center gap-3"><Icon className="h-5 w-5 text-muted-foreground"/><div><div className="font-medium">{t(`release080.checks.${key}`, { defaultValue: key })}</div><div className="text-xs text-muted-foreground">{value.latency_ms != null ? `${value.latency_ms} ms` : value.memory_percent != null ? `${value.memory_percent.toFixed(1)}% RAM` : ''}</div></div></div><Badge variant={value.status === 'ok' ? 'default' : 'destructive'}>{t(`release080.status.${value.status || 'unknown'}`)}</Badge></CardContent></Card> })}</div>
    {data?.checked_at && <p className="text-xs text-muted-foreground">{t('release080.lastChecked')}: {new Date(data.checked_at).toLocaleString()}</p>}
  </div>
}
