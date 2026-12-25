import { ThemedDateInput } from '@/components/common/themed-date'
import i18n from 'i18next'
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, RefreshCcw, ShieldCheck, ChevronLeft, ChevronRight } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { fetcher } from '@/service/http'

type AuditEvent = {
  id: number; created_at: string; admin: string; action: string; resource_type: string
  resource_id?: string | null; details: Record<string, unknown>; ip_address: string; success: boolean
}
type AuditResponse = { items: AuditEvent[]; total: number; offset: number; limit: number }
const PAGE_SIZE = 50

export default function AuditLogPage() {
  const { t } = useTranslation()
  const [action, setAction] = useState('')
  const [actor, setActor] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [page, setPage] = useState(0)
  const params = useMemo(() => {
    const p = new URLSearchParams({ offset: String(page * PAGE_SIZE), limit: String(PAGE_SIZE) })
    if (action.trim()) p.set('action', action.trim())
    if (actor.trim()) p.set('actor', actor.trim())
    if (start) p.set('start', new Date(start).toISOString())
    if (end) p.set('end', new Date(end).toISOString())
    return p.toString()
  }, [action, actor, start, end, page])
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['/api/audit-log', params],
    queryFn: () => fetcher<AuditResponse>(`/api/audit-log?${params}`),
    refetchInterval: 60000,
  })
  const items = data?.items || []
  const total = data?.total || 0
  const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1)
  const resetPage = (setter: (value: string) => void) => (value: string) => { setter(value); setPage(0) }
  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle className="flex items-center gap-2"><ShieldCheck className="h-5 w-5" />{t('release080.auditLog', { defaultValue: 'Audit Log' })}</CardTitle>
            <CardDescription>{t('release080.auditLogDescription', { defaultValue: 'Filter and review administrative events.' })}</CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={() => refetch()} disabled={isFetching}><RefreshCcw className={`mr-2 h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />{t('retry')}</Button>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Input aria-label={i18n.t('hc.s129')} placeholder={i18n.t('hc.s130')} value={action} onChange={e => resetPage(setAction)(e.target.value)} />
          <Input aria-label={i18n.t('hc.s131')} placeholder={i18n.t('hc.s132')} value={actor} onChange={e => resetPage(setActor)(e.target.value)} />
          <ThemedDateInput aria-label={i18n.t('hc.s133')} withTime value={start} onChange={e => resetPage(setStart)(e.target.value)} />
          <ThemedDateInput aria-label={i18n.t('hc.s134')} withTime value={end} onChange={e => resetPage(setEnd)(e.target.value)} />
        </CardContent>
      </Card>
      {isLoading ? <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('loading')}</CardContent></Card>
        : isError ? <Card><CardContent className="p-8 text-center text-sm text-destructive">{t('pasarguardPro.loadError', { defaultValue: 'Could not load audit events.' })}</CardContent></Card>
        : items.length === 0 ? <Card><CardContent className="flex flex-col items-center gap-2 p-8 text-center text-sm text-muted-foreground"><Activity className="h-8 w-8" />{t('release080.noAuditEvents', { defaultValue: 'No audit events match these filters.' })}</CardContent></Card>
        : <div className="space-y-2">{items.map(event => <Card key={event.id}><CardContent className="flex flex-wrap items-start justify-between gap-3 p-4">
            <div className="min-w-0 space-y-1"><div className="flex flex-wrap items-center gap-2"><span className="font-medium">{event.action}</span><Badge variant={event.success ? 'default' : 'destructive'}>{event.success ? 'Success' : 'Failed'}</Badge></div>
              <div className="text-xs text-muted-foreground">{event.resource_type}{event.resource_id ? ` #${event.resource_id}` : ''} · {event.admin} · {event.ip_address}</div>
              <div className="text-xs text-muted-foreground">{new Date(event.created_at).toLocaleString()}</div>
              {Object.keys(event.details || {}).length > 0 && <pre className="max-w-full overflow-auto rounded bg-muted p-2 text-xs">{JSON.stringify(event.details, null, 2)}</pre>}
            </div>
          </CardContent></Card>)}</div>}
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
        <span>{total.toLocaleString()} events · {total ? `${page * PAGE_SIZE + 1}–${Math.min((page + 1) * PAGE_SIZE, total)}` : '0'}</span>
        <div className="flex items-center gap-2"><Button size="sm" variant="outline" disabled={page === 0 || isFetching} onClick={() => setPage(v => Math.max(0, v - 1))}><ChevronLeft className="h-4 w-4" />{i18n.t('hc.s127')}</Button><span>{page + 1} / {maxPage + 1}</span><Button size="sm" variant="outline" disabled={page >= maxPage || isFetching} onClick={() => setPage(v => Math.min(maxPage, v + 1))}>{i18n.t('hc.s128')}<ChevronRight className="h-4 w-4" /></Button></div>
      </div>
    </div>
  )
}
