import { useState } from 'react'
import { Activity, ArrowUpRight, Cpu, Send, ShieldCheck } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useGetCoresSimple, useGetNodesSimple } from '@/service/api'
import { useAdmin } from '@/hooks/use-admin'
import { hasPermission } from '@/utils/rbac'
import NodeInboundPoliciesDialog from '@/features/nodes/dialogs/node-inbound-policies-dialog'
import NodeMTProtoDialog from '@/features/nodes/dialogs/node-mtproto-dialog'
import { InboundUsageChart } from '@/components/charts/inbound-usage-chart'
import { useNavigate } from 'react-router'

export default function NodeProManagement() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { admin } = useAdmin()
  const canManage = hasPermission(admin, 'nodes', 'read') && hasPermission(admin, 'nodes', 'update_core')
  const canReadCores = hasPermission(admin, 'cores', 'read')
  const { data, isLoading, isError, refetch } = useGetNodesSimple({ all: true }, { query: { enabled: canManage } })
  const { data: coresResponse } = useGetCoresSimple({ all: true }, { query: { enabled: canManage && canReadCores } })
  const [selected, setSelected] = useState<{ id: number; name: string; feature: 'inbounds' | 'mtproto' } | null>(null)
  const nodes = data?.nodes ?? []

  const open = (node: (typeof nodes)[number], feature: 'inbounds' | 'mtproto') =>
    setSelected({ id: node.id, name: node.name, feature })

  return (
    <div className="w-full space-y-4 p-4 pb-8">
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-primary" />
            <CardTitle>{t('nodes.pro.title', { defaultValue: 'Nodes · Advanced Management' })}</CardTitle>
          </div>
          <CardDescription>
            {t('nodes.pro.description', { defaultValue: 'Manage each Inbound: real-byte cap, billing factor, traffic history, WARP profiles and Telegram MTProto services.' })}
          </CardDescription>
        </CardHeader>
      </Card>

      {!canManage ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground">{t('pasarguardPro.permissionRequired', { defaultValue: 'Your admin role does not have permission to manage Node core services.' })}</CardContent></Card>
      ) : isLoading ? (
        <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('loading')}</CardContent></Card>
      ) : isError ? (
        <Card><CardContent className="flex flex-col items-center gap-3 p-8 text-sm text-muted-foreground">{t('pasarguardPro.loadError', { defaultValue: 'Could not load Nodes.' })}<Button variant="outline" onClick={() => refetch()}>{t('retry')}</Button></CardContent></Card>
      ) : nodes.length === 0 ? (
        <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">{t('pasarguardPro.noNodes', { defaultValue: 'No Nodes are configured yet.' })}</CardContent></Card>
      ) : (
        <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
          {nodes.map(node => {
            const isWireGuard = coresResponse?.cores?.find(core => core.id === node.core_config_id)?.type === 'wg'
            return (
            <Card key={node.id} className="overflow-hidden">
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-base">{node.name}</CardTitle>
                  <Badge variant={node.status === 'connected' ? 'default' : 'secondary'}>{t(`nodes.status.${node.status}`, { defaultValue: node.status })}</Badge>
                </div>
                <CardDescription>Node #{node.id}</CardDescription>
              </CardHeader>
              <CardContent className={`grid grid-cols-1 gap-2 ${isWireGuard ? 'sm:grid-cols-2' : 'sm:grid-cols-4'}`}>
                <Button variant="outline" className="justify-start" onClick={() => navigate('/nodes/cores')}><Cpu className="mr-2 h-4 w-4 text-primary" />{t('nodes.cores.manage', { defaultValue: 'Core configuration' })}<ArrowUpRight className="ml-auto h-4 w-4 opacity-60" /></Button>
                <Button variant="outline" className="justify-start" onClick={() => open(node, 'mtproto')}><Send className="mr-2 h-4 w-4 text-primary" />{t('pasarguardPro.mtproto', { defaultValue: 'Telegram MTProto' })}</Button>
                {!isWireGuard && (
                  <>
                    <Button variant="outline" className="justify-start" onClick={() => open(node, 'inbounds')}>
                      <Activity className="mr-2 h-4 w-4 text-primary" />{t('nodeInboundPolicies.menu', { defaultValue: 'Inbound quota & billing factor' })}
                    </Button>
                  </>
                )}
              </CardContent>
              {!isWireGuard && <CardContent className="border-t pt-4"><div className="mb-3 flex items-center justify-between gap-2"><div className="text-sm font-semibold">{t('nodes.pro.inboundTraffic', { defaultValue: 'Per-Inbound traffic history' })}</div><Badge variant="outline">{t('nodes.pro.liveHistory', { defaultValue: 'Usage history' })}</Badge></div><InboundUsageChart nodeId={node.id} /></CardContent>}
            </Card>
          )})}
        </div>
      )}

      {selected?.feature === 'inbounds' && <NodeInboundPoliciesDialog nodeId={selected.id} nodeName={selected.name} open onOpenChange={open => !open && setSelected(null)} />}
      {selected?.feature === 'mtproto' && <NodeMTProtoDialog nodeId={selected.id} nodeName={selected.name} open onOpenChange={open => !open && setSelected(null)} />}
    </div>
  )
}
