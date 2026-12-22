import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Megaphone, Network } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { AdTagDialog, ConnectionDialog, TunnelsCard, TUNNELS_KEY, type TunnelProxy } from '@/features/nodes/mtproto-tunnel-dialogs'
import { useAdmin } from '@/hooks/use-admin'
import { fetcher } from '@/service/http'

type ProxyRow = TunnelProxy & { enabled: boolean }

export default function ProxyTunnelPage() {
  const { t } = useTranslation()
  const { admin } = useAdmin()
  const isOwner = Boolean((admin as any)?.is_owner)
  const queryClient = useQueryClient()
  const [connProxy, setConnProxy] = useState<ProxyRow | null>(null)
  const [tagProxy, setTagProxy] = useState<ProxyRow | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: ['my-mtproto-proxies'], queryFn: () => fetcher<ProxyRow[]>('/api/my-mtproto-proxies') })
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['my-mtproto-proxies'] })
    queryClient.invalidateQueries({ queryKey: TUNNELS_KEY })
  }

  return <div className="flex w-full flex-col gap-4 p-4">
    <div><h1 className="flex items-center gap-2 text-2xl font-bold"><Network className="h-6 w-6 text-primary" />{t('nodes.tunnel.menu', { defaultValue: 'Proxy Tunnel' })}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{t('nodes.tunnel.pageHelp', { defaultValue: 'Iran tunnels, connection mode and sponsor channel of your Telegram proxies.' })}</p></div>
    {isOwner ? <TunnelsCard /> : null}
    {!isLoading && data.length === 0 ? <p className="rounded-lg border p-4 text-sm text-muted-foreground">{t('nodes.tunnel.noProxies', { defaultValue: 'Create a proxy in "My Telegram proxies" first.' })}</p> : null}
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{data.map(item => <Card key={item.id}>
      <CardHeader className="pb-2"><CardTitle className="flex items-center justify-between gap-2 text-base"><span className="truncate">{item.name}</span>
        <Badge variant={item.connection === 'tunnel' ? 'default' : 'secondary'}>{item.connection === 'tunnel' ? t('nodes.tunnel.viaTunnel', { defaultValue: 'Via tunnel' }) : t('nodes.tunnel.direct', { defaultValue: 'Direct' })}</Badge></CardTitle>
        <CardDescription dir="ltr" className="break-all">{item.public_host}:{item.port}</CardDescription></CardHeader>
      <CardContent className="flex flex-wrap gap-2">
        {isOwner ? <Button size="sm" variant="outline" onClick={() => setConnProxy(item)}><Network className="me-1 h-4 w-4" />{t('nodes.tunnel.connection', { defaultValue: 'Connection mode' })}</Button> : null}
        <Button size="sm" variant="outline" onClick={() => setTagProxy(item)}><Megaphone className="me-1 h-4 w-4" />{t('nodes.tunnel.sponsor', { defaultValue: 'Sponsor channel' })}{item.ad_tag ? ' ✓' : ''}</Button>
      </CardContent>
    </Card>)}</div>
    <ConnectionDialog proxy={connProxy} onClose={() => setConnProxy(null)} onDone={refresh} />
    <AdTagDialog proxy={tagProxy} onClose={() => setTagProxy(null)} onDone={refresh} />
  </div>
}
