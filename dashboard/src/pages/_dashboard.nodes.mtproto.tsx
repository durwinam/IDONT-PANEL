import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, RefreshCcw, Send, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useGetNodesSimple } from '@/service/api'
import { fetcher } from '@/service/http'
import { formatBytes } from '@/utils/formatByte'
import { useAdmin } from '@/hooks/use-admin'
import { hasPermission } from '@/utils/rbac'
import MTProtoPublicDefaults from '@/features/nodes/components/mtproto-public-defaults'
import NodeMTProtoDialog from '@/features/nodes/dialogs/node-mtproto-dialog'

export default function NodeMTProtoManagement() {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const canManage = hasPermission(admin, 'nodes', 'read') && hasPermission(admin, 'nodes', 'update_core')
  const { data, isLoading, isError, refetch } = useGetNodesSimple({ all: true }, { query: { enabled: canManage } })
  const [selected, setSelected] = useState<{ id: number; name: string } | null>(null)
  const nodes = data?.nodes ?? []
  const { data: mtprotoSummary, isFetching: summaryLoading } = useQuery({
    queryKey: ['mtproto-global-summary', nodes.map(node => node.id)],
    enabled: canManage && nodes.length > 0,
    queryFn: async () => {
      const summaries = await Promise.all(nodes.map(async node => {
        try {
          const inbounds = await fetcher<Array<{ id: string; clients?: Array<{ id: string; enabled?: boolean }> }>>(`/api/node/${node.id}/mtproto/inbounds`)
          const stats = await Promise.all(inbounds.map(inbound => fetcher<{ users?: Record<string, { quota_used?: number; bytes_in?: number; bytes_out?: number }> }>(`/api/node/${node.id}/mtproto/inbounds/${inbound.id}/stats`).catch(() => null)))
          let used = 0
          let proxies = 0
          inbounds.forEach((inbound, index) => {
            const clients = inbound.clients || []
            proxies += clients.length
            const users = stats[index]?.users || {}
            clients.forEach(client => {
              const stat = users[client.id]
              if (stat) used += stat.quota_used ?? ((stat.bytes_in || 0) + (stat.bytes_out || 0))
            })
          })
          return { used, proxies }
        } catch { return { used: 0, proxies: 0 } }
      }))
      return summaries.reduce((total, item) => ({ used: total.used + item.used, proxies: total.proxies + item.proxies }), { used: 0, proxies: 0 })
    },
    refetchInterval: 60_000,
    staleTime: 30_000,
  })

  if (!canManage) {
    return <Card className="m-4"><CardContent className="p-6 text-sm text-muted-foreground">{t('pasarguardPro.permissionRequired', { defaultValue: 'Your admin role does not have permission to manage Node core services.' })}</CardContent></Card>
  }

  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="flex items-center gap-2 text-xl font-semibold"><Send className="h-5 w-5 text-primary" />{t('nodes.mtproto.title', { defaultValue: 'MTProto Manager' })}</h1><p className="mt-1 text-xs text-muted-foreground">{t('nodes.mtproto.description', { defaultValue: 'Manage Telegram MTProto services and per-client limits.' })}</p></div>
        <Button variant="outline" size="sm" onClick={() => refetch()}><RefreshCcw className="mr-2 h-4 w-4" />{t('refresh')}</Button>
      </div>
      {(admin as any)?.role?.is_owner === true && <MTProtoPublicDefaults nodes={nodes.map(n => ({ id: n.id, name: n.name }))} />}
      <div className="grid gap-3 sm:grid-cols-2">
        <Card><CardContent className="flex items-center justify-between p-4"><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.totalUsed', { defaultValue: 'Total used traffic' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{summaryLoading ? '…' : formatBytes(mtprotoSummary?.used || 0)}</p></div><Activity className="h-6 w-6 text-primary" /></CardContent></Card>
        <Card><CardContent className="flex items-center justify-between p-4"><div><p className="text-xs text-muted-foreground">{t('nodes.mtproto.proxyCount', { defaultValue: 'Proxies' })}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{summaryLoading ? '…' : mtprotoSummary?.proxies || 0}</p></div><ShieldCheck className="h-6 w-6 text-primary" /></CardContent></Card>
      </div>
      {isLoading ? (
        <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('loading')}</CardContent></Card>
      ) : isError ? (
        <Card><CardContent className="flex flex-col items-center gap-3 p-8 text-sm text-muted-foreground">{t('pasarguardPro.loadError', { defaultValue: 'Could not load Nodes.' })}<Button variant="outline" onClick={() => refetch()}><RefreshCcw className="mr-2 h-4 w-4" />{t('retry')}</Button></CardContent></Card>
      ) : nodes.length === 0 ? (
        <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('pasarguardPro.noNodes', { defaultValue: 'No Nodes are configured yet.' })}</CardContent></Card>
      ) : (
        <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
          {nodes.map(node => (
            <Card key={node.id}>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">{node.name}</CardTitle>
                  <Badge variant={node.status === 'connected' ? 'default' : 'secondary'}>{t(`nodes.status.${node.status}`, { defaultValue: node.status })}</Badge>
                </div>
                <CardDescription>Node #{node.id}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-sm text-muted-foreground"><ShieldCheck className="h-4 w-4" />{t('nodes.mtproto.nodeScope', { defaultValue: 'MTProto processes are isolated and supervised per Node' })}</div>
                <Button variant="outline" onClick={() => setSelected({ id: node.id, name: node.name })}><Send className="mr-2 h-4 w-4" />{t('nodes.mtproto.manage', { defaultValue: 'Manage MTProto' })}</Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {selected && <NodeMTProtoDialog nodeId={selected.id} nodeName={selected.name} open onOpenChange={open => !open && setSelected(null)} />}
    </div>
  )
}
