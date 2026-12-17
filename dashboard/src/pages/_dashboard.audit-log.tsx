import { useQuery } from '@tanstack/react-query'
import { Activity, RefreshCcw, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { fetcher } from '@/service/http'

type AuditEvent = {
  id: number
  created_at: string
  admin: string
  action: string
  resource_type: string
  resource_id?: string | null
  details: Record<string, unknown>
  ip_address: string
  success: boolean
}

export default function AuditLogPage() {
  const { t } = useTranslation()
  const { data = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['/api/audit-log'],
    queryFn: () => fetcher<AuditEvent[]>('/api/audit-log'),
    refetchInterval: 30000,
  })
  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle className="flex items-center gap-2"><ShieldCheck className="h-5 w-5" />{t('release080.auditLog', { defaultValue: 'Audit Log' })}</CardTitle>
            <CardDescription>{t('release080.auditLogDescription', { defaultValue: 'Your five latest recorded administrative events.' })}</CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={() => refetch()}><RefreshCcw className="mr-2 h-4 w-4" />{t('retry')}</Button>
        </CardHeader>
      </Card>
      {isLoading ? <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('loading')}</CardContent></Card>
        : isError ? <Card><CardContent className="p-8 text-center text-sm text-destructive">{t('pasarguardPro.loadError', { defaultValue: 'Could not load audit events.' })}</CardContent></Card>
        : data.length === 0 ? <Card><CardContent className="flex flex-col items-center gap-2 p-8 text-center text-sm text-muted-foreground"><Activity className="h-8 w-8" />{t('release080.noAuditEvents', { defaultValue: 'No audit events have been recorded yet.' })}</CardContent></Card>
        : <div className="space-y-2">{data.map(event => <Card key={event.id}><CardContent className="flex flex-wrap items-start justify-between gap-3 p-4">
            <div className="min-w-0 space-y-1"><div className="flex flex-wrap items-center gap-2"><span className="font-medium">{event.action}</span><Badge variant={event.success ? 'default' : 'destructive'}>{event.success ? 'Success' : 'Failed'}</Badge></div>
              <div className="text-xs text-muted-foreground">{event.resource_type}{event.resource_id ? ` #${event.resource_id}` : ''} · {event.admin} · {event.ip_address}</div>
              <div className="text-xs text-muted-foreground">{new Date(event.created_at).toLocaleString()}</div>
            </div>
          </CardContent></Card>)}</div>}
    </div>
  )
}
