import { useEffect, useState } from 'react'
import { Activity, RefreshCw, Database, Server, Cpu, ShieldCheck, Sparkles, HardDrive, Bot } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { fetcher } from '@/service/http'
import { useQuery } from '@tanstack/react-query'

type Health = { checked_at: string; checks: Record<string, { status?: string; latency_ms?: number; cpu_percent?: number; memory_percent?: number }> }
type NodeItem = { id: number; name: string; status: string; core_config_id?: number | null; node_version?: string | null; xray_version?: string | null; last_seen_at?: string | null; last_latency_ms?: number | null; message?: string | null }
type NodesResult = { nodes: NodeItem[]; total: number }
type Diagnostic = { checked_at: string; duration_ms: number; health_score: number; checks: Record<string, { status?: string; latency_ms?: number; detail?: string; cpu_percent?: number; memory_percent?: number; disk_percent?: number; disk_free_bytes?: number; error?: string }>; findings: { severity: string; title: string; recommendation: string; check: string }[]; scope: string }
export default function SystemHealthPage() {
  const { t } = useTranslation()
  const [data, setData] = useState<Health | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [diagnostic, setDiagnostic] = useState<Diagnostic | null>(null)
  const [diagnosticBusy, setDiagnosticBusy] = useState(false)
  const [diagnosticError, setDiagnosticError] = useState('')
  const nodesQuery = useQuery({ queryKey: ['/api/nodes', 'network-overview'], queryFn: () => fetcher<NodesResult>('/api/node/nodes?limit=500'), staleTime: 15000, refetchInterval: 30000, refetchIntervalInBackground: false })
  const refresh = async () => { setBusy(true); setError(''); try { setData(await fetcher<Health>('/api/system/health/detailed')) } catch (e: any) { setError(e?.data?.detail || e?.message || t('release080.failed')) } finally { setBusy(false) } }
  useEffect(() => { void refresh() }, [])
  const runDiagnostics = async () => { setDiagnosticBusy(true); setDiagnosticError(''); try { setDiagnostic(await fetcher<Diagnostic>('/api/system/diagnostics')) } catch (e: any) { setDiagnosticError(e?.data?.detail || e?.message || 'Diagnostics failed') } finally { setDiagnosticBusy(false) } }
  const icons: Record<string, any> = { database: Database, process: Cpu, api: Server, resources: HardDrive, node_worker: Server, scheduler_worker: Bot, xray_service: Server, neoexit_service: ShieldCheck }
  return <div className="w-full space-y-4 p-4">
    <Card><CardHeader className="flex flex-row items-center justify-between gap-3"><div><CardTitle className="flex items-center gap-2"><Activity className="h-5 w-5"/>{t('release080.systemHealth')}</CardTitle><CardDescription>{t('release080.systemHealthDescription')}</CardDescription></div><Button variant="outline" onClick={refresh} disabled={busy}><RefreshCw className={`mr-2 h-4 w-4 ${busy ? 'animate-spin' : ''}`}/>{t('refresh')}</Button></CardHeader></Card>
    {error && <Card><CardContent className="p-4 text-sm text-destructive">{error}</CardContent></Card>}
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-3">
        <div><CardTitle className="flex items-center gap-2"><Sparkles className="h-5 w-5 text-primary"/>IDONT Smart Diagnostics</CardTitle><CardDescription>Run bounded, read-only checks for Database, workers, Xray, NeoExit and server resources. No service is restarted and no configuration is changed.</CardDescription></div>
        <Button onClick={runDiagnostics} disabled={diagnosticBusy}><ShieldCheck className={`mr-2 h-4 w-4 ${diagnosticBusy ? 'animate-pulse' : ''}`}/>{diagnosticBusy ? 'Analyzing…' : 'Run diagnostics'}</Button>
      </CardHeader>
      {diagnosticError && <CardContent className="text-sm text-destructive">{diagnosticError}</CardContent>}
      {diagnostic && <CardContent className="space-y-4">
        <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-muted/30 p-4"><div><div className="text-xs text-muted-foreground">Readiness score</div><div className="text-3xl font-semibold tabular-nums">{diagnostic.health_score}<span className="text-base text-muted-foreground">/100</span></div></div><div className="ml-auto text-right text-xs text-muted-foreground"><div>{diagnostic.duration_ms} ms</div><div>{new Date(diagnostic.checked_at).toLocaleString()}</div></div></div>
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(diagnostic.checks).map(([key, value]) => { const Icon = icons[key] || Server; return <div key={key} className="flex items-center justify-between gap-2 rounded-lg border p-3"><div className="flex min-w-0 items-center gap-2"><Icon className="h-4 w-4 shrink-0 text-muted-foreground"/><div className="min-w-0"><div className="truncate text-sm font-medium">{key.replaceAll('_', ' ')}</div><div className="truncate text-xs text-muted-foreground">{value.latency_ms != null ? `${value.latency_ms} ms` : value.memory_percent != null ? `RAM ${value.memory_percent}% · Disk ${value.disk_percent ?? '—'}%` : value.detail || value.error || ''}</div></div></div><Badge variant={value.status === 'ok' ? 'default' : value.status === 'disabled' || value.status === 'unknown' ? 'secondary' : 'destructive'}>{value.status || 'unknown'}</Badge></div> })}</div>
        <div className="space-y-2">{diagnostic.findings.map((finding, i) => <div key={`${finding.check}-${i}`} className="rounded-lg border p-3"><div className="flex items-center gap-2"><Badge variant={finding.severity === 'success' ? 'default' : finding.severity === 'critical' ? 'destructive' : 'secondary'}>{finding.severity}</Badge><span className="text-sm font-medium">{finding.title}</span></div><p className="mt-2 text-sm text-muted-foreground">{finding.recommendation}</p></div>)}</div>
        <p className="text-xs text-muted-foreground">{diagnostic.scope}</p>
      </CardContent>}
    </Card>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(data?.checks || {}).map(([key, value]) => { const Icon = icons[key] || Server; return <Card key={key}><CardContent className="flex items-center justify-between gap-3 p-4"><div className="flex items-center gap-3"><Icon className="h-5 w-5 text-muted-foreground"/><div><div className="font-medium">{t(`release080.checks.${key}`, { defaultValue: key })}</div><div className="text-xs text-muted-foreground">{value.latency_ms != null ? `${value.latency_ms} ms` : value.memory_percent != null ? `${value.memory_percent.toFixed(1)}% RAM` : ''}</div></div></div><Badge variant={value.status === 'ok' ? 'default' : 'destructive'}>{t(`release080.status.${value.status || 'unknown'}`)}</Badge></CardContent></Card> })}</div>
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><Activity className="h-5 w-5"/>Network Overview</CardTitle><CardDescription>Master Panel → Node agents → assigned Core configuration. Node status reflects the latest state reported to the Panel; Core is shown by its assigned configuration ID.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="mx-auto flex max-w-sm items-center justify-center gap-3 rounded-xl border bg-muted/40 p-4"><Server className="h-6 w-6 text-primary"/><div><div className="font-semibold">Master Panel</div><div className="text-xs text-muted-foreground">API · Database · Control plane</div></div><Badge variant="default">Local</Badge></div>
        <div className="mx-auto h-6 w-px bg-border" />
        {nodesQuery.isLoading ? <p className="text-center text-sm text-muted-foreground">Loading Node topology…</p> : nodesQuery.isError ? <p className="text-center text-sm text-destructive">Could not load Node topology. Check Nodes read permission and retry.</p> : (nodesQuery.data?.nodes || []).length === 0 ? <p className="text-center text-sm text-muted-foreground">No Nodes are registered.</p> : <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{nodesQuery.data!.nodes.map(node => <div key={node.id} className="relative rounded-xl border p-4"><div className="absolute -top-4 left-1/2 h-4 w-px bg-border"/><div className="flex items-start justify-between gap-2"><div className="flex min-w-0 items-center gap-2"><Server className="h-5 w-5 shrink-0 text-muted-foreground"/><div className="min-w-0"><div className="truncate font-medium">{node.name}</div><div className="text-xs text-muted-foreground">Node #{node.id}</div></div></div><Badge variant={node.status === 'connected' ? 'default' : node.status === 'disabled' ? 'secondary' : 'destructive'}>{node.status}</Badge></div><div className="mt-3 space-y-1 text-xs text-muted-foreground"><div>Core config: {node.core_config_id == null ? 'Not assigned' : `#${node.core_config_id}`}</div><div>Node: {node.node_version || 'Unknown'} · Xray: {node.xray_version || 'Unknown'}</div><div>Last seen: {node.last_seen_at ? new Date(node.last_seen_at).toLocaleString() : 'Not reported'}</div><div>Latency: {node.last_latency_ms == null ? '—' : `${node.last_latency_ms} ms`}</div>{node.message && <div className="break-words text-destructive">{node.message}</div>}</div></div>)}</div>}
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground"><span>{nodesQuery.data?.total ?? 0} Nodes · refresh while this page is open</span><Button size="sm" variant="outline" onClick={() => nodesQuery.refetch()} disabled={nodesQuery.isFetching}><RefreshCw className={`mr-2 h-3 w-3 ${nodesQuery.isFetching ? 'animate-spin' : ''}`}/>Refresh topology</Button></div>
      </CardContent>
    </Card>
    {data?.checked_at && <p className="text-xs text-muted-foreground">{t('release080.lastChecked')}: {new Date(data.checked_at).toLocaleString()}</p>}
  </div>
}
