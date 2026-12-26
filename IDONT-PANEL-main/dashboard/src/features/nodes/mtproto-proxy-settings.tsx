import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { FancySelect } from '@/components/common/fancy-select'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { errorText } from '@/features/nodes/mtproto-tunnel-dialogs'
import { fetcher } from '@/service/http'

type Config = { default_public_address: string; node_id: number | null; nodes: { id: number; name: string; connected: boolean }[] }
const URL = '/api/my-mtproto-proxies/public-defaults/config'

/** Owner-only: the domain and Node used by every new proxy. */
export function ProxySettingsCard() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const { data } = useQuery({ queryKey: ['mtproto-public-defaults'], queryFn: () => fetcher<Config>(URL) })
  const [domain, setDomain] = useState('')
  const [nodeId, setNodeId] = useState('')
  useEffect(() => {
    if (!data) return
    setDomain(data.default_public_address)
    setNodeId(data.node_id ? String(data.node_id) : '')
  }, [data])
  const save = useMutation({
    mutationFn: () => fetcher(URL, { method: 'PUT', body: { default_public_address: domain.trim(), node_id: Number(nodeId) } }),
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ['mtproto-public-defaults'] }); toast.success(t('nodes.proxySettings.saved', { defaultValue: 'Proxy settings saved.' })) },
    onError: (error: any) => toast.error(errorText(error, t('error'))),
  })
  return <Card>
    <CardHeader className="pb-3"><CardTitle className="text-base">{t('nodes.proxySettings.title', { defaultValue: 'Proxy domain and Node' })}</CardTitle>
      <CardDescription>{t('nodes.proxySettings.help', { defaultValue: 'Every new proxy is built on this Node with this address. Tunnel proxies use the Iran address instead.' })}</CardDescription></CardHeader>
    <CardContent className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <div className="grid gap-1.5"><Label>{t('nodes.proxySettings.domain', { defaultValue: 'Domain or IP' })}</Label><Input dir="ltr" value={domain} onChange={e => setDomain(e.target.value)} placeholder="proxy.example.com" /></div>
      <div className="grid gap-1.5"><Label>{t('nodes.proxySettings.node', { defaultValue: 'Node' })}</Label>
        <FancySelect className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm" value={nodeId} onChange={e => setNodeId(e.target.value)}><option value="">—</option>{data?.nodes.map(node => <option key={node.id} value={node.id}>{node.name}{node.connected ? '' : ' ⚠'}</option>)}</FancySelect></div>
      <Button onClick={() => save.mutate()} disabled={!nodeId || save.isPending}>{t('save')}</Button>
    </CardContent>
  </Card>
}
