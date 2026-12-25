import { useState } from 'react'
import { Wifi, RefreshCcw, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useGetNodesSimple } from '@/service/api'
import { useAdmin } from '@/hooks/use-admin'
import { hasPermission } from '@/utils/rbac'
import NodeWarpProfilesDialog from '@/features/nodes/dialogs/node-warp-profiles-dialog'

export default function NodeWarpManagement() {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const canManage = hasPermission(admin, 'nodes', 'read') && hasPermission(admin, 'nodes', 'update_core')
  const { data, isLoading, isError, refetch } = useGetNodesSimple({ all: true }, { query: { enabled: canManage } })
  const [selected, setSelected] = useState<{ id: number; name: string } | null>(null)
  const nodes = data?.nodes ?? []

  if (!canManage) {
    return <Card className="m-4"><CardContent className="p-6 text-sm text-muted-foreground">{t('pasarguardPro.permissionRequired', { defaultValue: 'Your admin role does not have permission to manage Node core services.' })}</CardContent></Card>
  }

  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2"><Wifi className="h-5 w-5 text-primary" />{t('nodes.warp.title', { defaultValue: 'WARP Management' })}</CardTitle>
          <CardDescription>{t('nodes.warp.description', { defaultValue: 'Manage WARP profiles independently for each remote Node and control their inbound routing.' })}</CardDescription>
        </CardHeader>
      </Card>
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
                <div className="flex items-center gap-2 text-sm text-muted-foreground"><ShieldCheck className="h-4 w-4" />{t('nodes.warp.nodeScope', { defaultValue: 'Profiles and routes are isolated per Node' })}</div>
                <Button variant="outline" onClick={() => setSelected({ id: node.id, name: node.name })}><Wifi className="mr-2 h-4 w-4" />{t('nodes.pro.warpManager', { defaultValue: 'WARP Manager' })}</Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      {selected && <NodeWarpProfilesDialog nodeId={selected.id} nodeName={selected.name} open onOpenChange={open => !open && setSelected(null)} />}
    </div>
  )
}
