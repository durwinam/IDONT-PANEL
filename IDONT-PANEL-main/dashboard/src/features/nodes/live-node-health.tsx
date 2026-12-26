import { useQuery } from '@tanstack/react-query'
import { RefreshCw, Server } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { fetcher } from '@/service/http'

type NodeHealth = { id: number; name: string; health: string; latency_ms: number | null; message: string }

const LABELS: Record<string, [string, string, string]> = {
  healthy: ['Healthy', 'سالم', 'bg-emerald-500'],
  connecting: ['Connecting', 'در حال اتصال', 'bg-amber-500'],
  core_error: ['Reachable, core error', 'در دسترس، خطای هسته', 'bg-orange-500'],
  down: ['Unreachable', 'در دسترس نیست', 'bg-red-600'],
  disabled: ['Disabled', 'غیرفعال', 'bg-zinc-400'],
  limited: ['Traffic limit reached', 'حجم تمام شده', 'bg-violet-500'],
}

export function LiveNodeHealth() {
  const { i18n } = useTranslation()
  const fa = i18n.language.startsWith('fa')
  const query = useQuery({ queryKey: ['/api/system/nodes-health'], queryFn: () => fetcher<{ nodes: NodeHealth[] }>('/api/system/nodes-health'), refetchInterval: 20000, refetchIntervalInBackground: false })
  const nodes = query.data?.nodes ?? []
  const worst = Math.max(1, ...nodes.map(node => node.latency_ms ?? 0))

  return <Card dir={fa ? 'rtl' : 'ltr'}>
    <CardHeader className="flex flex-row items-center justify-between gap-2"><CardTitle className="flex items-center gap-2 text-base"><Server className="h-5 w-5 text-primary" />{fa ? 'سلامت زنده‌ی نودها' : 'Live node health'}</CardTitle>
      <Button size="icon" variant="ghost" onClick={() => query.refetch()}><RefreshCw className={`h-4 w-4 ${query.isFetching ? 'animate-spin' : ''}`} /></Button></CardHeader>
    <CardContent className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      {query.isError ? <p className="text-sm text-destructive">{fa ? 'دریافت وضعیت نودها ممکن نشد.' : 'Could not load node health.'}</p> : null}
      {nodes.map(node => {
        const [en, faLabel, color] = LABELS[node.health] ?? [node.health, node.health, 'bg-zinc-400']
        return <div key={node.id} className="rounded-xl border p-3">
          <div className="flex items-center justify-between gap-2"><span className="truncate font-semibold">{node.name}</span><span className="flex items-center gap-1.5 text-xs"><span className={`h-2.5 w-2.5 rounded-full ${color}`} />{fa ? faLabel : en}</span></div>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted"><div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${node.latency_ms === null ? 0 : Math.max(6, (node.latency_ms / worst) * 100)}%` }} /></div>
          <p dir="ltr" className="mt-1 text-xs tabular-nums text-muted-foreground">{node.latency_ms === null ? '—' : `${node.latency_ms} ms`}</p>
          {node.message && node.health !== 'healthy' ? <p dir="ltr" className="mt-1 line-clamp-2 text-xs text-muted-foreground">{node.message}</p> : null}
        </div>
      })}
    </CardContent>
  </Card>
}
