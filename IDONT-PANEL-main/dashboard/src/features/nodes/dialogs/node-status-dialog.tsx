import { useEffect, useMemo, useRef, useState } from 'react'
import { Activity, CheckCircle2, Clock3, Cpu, MemoryStick, Network, RefreshCw, Server, XCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useRealtimeNodeStats } from '@/service/api'
import type { NodeResponse } from '@/service/api'

function formatBytes(value?: number) {
  if (!value || value < 0) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let amount = value
  let unit = 0
  while (amount >= 1024 && unit < units.length - 1) { amount /= 1024; unit += 1 }
  return `${amount.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`
}
function formatDuration(seconds?: number) {
  if (seconds == null || seconds < 0) return '—'
  const days = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  return [days ? `${days}d` : '', hours ? `${hours}h` : '', `${minutes}m`].filter(Boolean).join(' ')
}

export default function NodeStatusDialog({ node, open, onOpenChange }: { node: NodeResponse; open: boolean; onOpenChange: (open: boolean) => void }) {
  const { t } = useTranslation()
  const [lastSuccessAt, setLastSuccessAt] = useState<number | null>(null)
  const [latencyMs, setLatencyMs] = useState<number | null>(null)
  const requestStartedAt = useRef<number | null>(null)
  const stats = useRealtimeNodeStats(node.id, { query: { enabled: open, refetchInterval: open ? 10000 : false, retry: 1 } })
  useEffect(() => {
    if (stats.isFetching && requestStartedAt.current == null) requestStartedAt.current = Date.now()
    if (!stats.isFetching && stats.data && stats.dataUpdatedAt) {
      setLastSuccessAt(stats.dataUpdatedAt)
      if (requestStartedAt.current != null) setLatencyMs(Math.max(0, stats.dataUpdatedAt - requestStartedAt.current))
      requestStartedAt.current = null
    }
  }, [stats.isFetching, stats.dataUpdatedAt, stats.data])
  const data = stats.data
  const checks = useMemo(() => [
    { label: 'Panel ↔ Node API', ok: Boolean(data), detail: data ? 'Realtime RPC responded' : stats.isError ? 'No response from Node API' : 'Checking…' },
    { label: 'System metrics', ok: Boolean(data && data.mem_total > 0 && data.cpu_cores > 0), detail: data ? `${data.cpu_cores} CPU cores · ${formatBytes(data.mem_total)} RAM` : 'Waiting for metrics' },
    { label: 'Core process', ok: node.status === 'connected', detail: node.status === 'connected' ? 'Panel reports connected' : `Panel status: ${node.status}` },
  ], [data, node.status, stats.isError])
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><Activity className="h-5 w-5" />{t('nodeStatus.title', { defaultValue: 'Node status & diagnostics' })}</DialogTitle>
          <DialogDescription>{node.name} · {node.address}:{node.port}</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="flex items-center justify-between rounded-lg border p-3">
            <div className="flex items-center gap-2"><Server className="h-4 w-4 text-muted-foreground"/><span className="text-sm font-medium">{t('nodeStatus.connection', { defaultValue: 'Connection' })}</span></div>
            <Badge variant={data ? 'default' : 'destructive'}>{data ? 'Online' : stats.isLoading ? 'Checking' : 'Unavailable'}</Badge>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Clock3 className="h-3.5 w-3.5"/>Last successful check</div><div className="text-sm font-semibold">{data?.last_seen_at ? new Date(data.last_seen_at).toLocaleString() : (lastSuccessAt ? new Date(lastSuccessAt).toLocaleTimeString() : '—')}</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Activity className="h-3.5 w-3.5"/>Connected for</div><div className="text-sm font-semibold">{formatDuration(data?.connection_duration_seconds ?? undefined)}</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Clock3 className="h-3.5 w-3.5"/>Node uptime</div><div className="text-sm font-semibold">{formatDuration(data?.uptime)}</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Network className="h-3.5 w-3.5"/>Panel ↔ Node latency</div><div className="text-sm font-semibold">{data?.last_latency_ms != null ? `${data.last_latency_ms} ms` : latencyMs == null ? '—' : `${latencyMs} ms`}</div></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Cpu className="h-3.5 w-3.5"/>CPU</div><div className="text-xl font-semibold">{data ? `${data.cpu_usage.toFixed(1)}%` : '—'}</div><div className="text-xs text-muted-foreground">{data?.cpu_cores ?? '—'} cores</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><MemoryStick className="h-3.5 w-3.5"/>RAM</div><div className="text-xl font-semibold">{data ? `${(data.mem_used / Math.max(data.mem_total, 1) * 100).toFixed(1)}%` : '—'}</div><div className="text-xs text-muted-foreground">{formatBytes(data?.mem_used)} / {formatBytes(data?.mem_total)}</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Network className="h-3.5 w-3.5"/>Inbound rate</div><div className="text-sm font-semibold">{formatBytes(data?.incoming_bandwidth_speed)}/s</div></div>
            <div className="rounded-lg border p-3"><div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground"><Network className="h-3.5 w-3.5"/>Outbound rate</div><div className="text-sm font-semibold">{formatBytes(data?.outgoing_bandwidth_speed)}/s</div></div>
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between"><h3 className="text-sm font-semibold">Diagnostics</h3><Button size="sm" variant="outline" onClick={() => stats.refetch()} disabled={stats.isFetching}><RefreshCw className={`mr-2 h-3.5 w-3.5 ${stats.isFetching ? 'animate-spin' : ''}`}/>Refresh</Button></div>
            {checks.map(check => <div key={check.label} className="flex items-center gap-2 rounded-md border p-2.5"><span>{check.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-500"/> : stats.isLoading ? <Skeleton className="h-4 w-4 rounded-full"/> : <XCircle className="h-4 w-4 text-destructive"/>}</span><div className="min-w-0 flex-1"><div className="text-sm font-medium">{check.label}</div><div className="truncate text-xs text-muted-foreground">{check.detail}</div></div></div>)}
            <p className="text-xs text-muted-foreground">Disk, DNS, WireGuard, MTProto and NATS checks are not yet exposed by this Node API; they are not reported as passing here.</p>
          </div>
          {node.message && <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-xs">{node.message}</div>}
        </div>
      </DialogContent>
    </Dialog>
  )
}
