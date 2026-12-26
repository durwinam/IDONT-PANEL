import i18n from 'i18next'
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { ArrowRightLeft, CheckCircle2, Network, Server } from 'lucide-react'
import { toast } from 'sonner'
import { fetcher } from '@/service/http'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

 type ApplyResult = { ok: boolean; core_id: number; core_name: string; outbound_tag: string; host: string; port: number; inbound_tags: string[]; live_on_nodes: boolean; message: string }

export default function NeoExitPage() {
  const [coreId, setCoreId] = useState('')
  const [host, setHost] = useState('')
  const [port, setPort] = useState('1080')
  const [tags, setTags] = useState('')
  const [tag, setTag] = useState('neoexit')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const mutation = useMutation({
    mutationFn: () => fetcher<ApplyResult>('/api/core/providers/neoexit/apply', {
      method: 'POST',
      body: JSON.stringify({ core_id: Number(coreId), host, port: Number(port), inbound_tags: tags.split(',').map(x => x.trim()).filter(Boolean), outbound_tag: tag, username: username || null, password: password || null }),
    }),
    onSuccess: result => toast.success(`NeoExit added to ${result.core_name}`),
    onError: (error: any) => toast.error(error?.data?.detail?.message || error?.data?.detail || error?.message || 'Could not apply NeoExit'),
  })
  return <div className="space-y-6 p-4 md:p-6">
    <div className="flex items-center gap-3"><div className="rounded-xl bg-primary/10 p-3"><ArrowRightLeft className="h-6 w-6 text-primary"/></div><div><h1 className="text-2xl font-semibold">{i18n.t('hc.s144')}</h1><p className="text-sm text-muted-foreground">{i18n.t('hc.s145')}</p></div></div>
    <Card><CardHeader><CardTitle className="flex items-center gap-2"><Server className="h-5 w-5"/>{i18n.t('hc.s146')}</CardTitle><CardDescription>{i18n.t('hc.s147')}</CardDescription></CardHeader><CardContent className="grid gap-4 md:grid-cols-2">
      <div className="space-y-1"><Label>{i18n.t('hc.s148')}</Label><Input type="number" min="1" value={coreId} onChange={e => setCoreId(e.target.value)} placeholder="e.g. 1"/></div>
      <div className="space-y-1"><Label>{i18n.t('hc.s149')}</Label><Input value={tag} onChange={e => setTag(e.target.value)} placeholder="neoexit"/></div>
      <div className="space-y-1"><Label>{i18n.t('hc.s150')}</Label><Input value={host} onChange={e => setHost(e.target.value)} placeholder={i18n.t('hc.s162')}/></div>
      <div className="space-y-1"><Label>{i18n.t('hc.s151')}</Label><Input type="number" min="1" max="65535" value={port} onChange={e => setPort(e.target.value)}/></div>
      <div className="space-y-1 md:col-span-2"><Label>{i18n.t('hc.s152')}</Label><Input value={tags} onChange={e => setTags(e.target.value)} placeholder="inbound-vless, inbound-vmess"/><p className="text-xs text-muted-foreground">{i18n.t('hc.s153')}</p></div>
      <div className="space-y-1"><Label>{i18n.t('hc.s154')}</Label><Input value={username} onChange={e => setUsername(e.target.value)} autoComplete="off"/></div>
      <div className="space-y-1"><Label>{i18n.t('hc.s155')}</Label><Input value={password} onChange={e => setPassword(e.target.value)} type="password" autoComplete="new-password"/></div>
      <div className="md:col-span-2 rounded-lg border p-3 text-sm text-muted-foreground"><div className="mb-1 flex items-center gap-2 font-medium text-foreground"><Network className="h-4 w-4"/>{i18n.t('hc.s156')}</div><ul className="list-disc space-y-1 pl-5"><li>The Panel host installer manages the official NeoExit service lifecycle; check /var/lib/idontpanel/neoexit-install-status.json and /var/log/idont-panel/operations/neoexit-*.log for install/update status.</li><li>{i18n.t('hc.s157')}</li><li>{i18n.t('hc.s158')}</li><li>{i18n.t('hc.s159')}</li><li>{i18n.t('hc.s160')}</li></ul></div>
      <div className="md:col-span-2"><Button className="w-full" disabled={mutation.isPending || !coreId || !host.trim() || !port || !tags.trim() || !tag.trim()} onClick={() => mutation.mutate()}>{mutation.isPending ? 'Applying…' : 'Test connection and apply outbound'}</Button></div>
    </CardContent></Card>
    {mutation.data && <Card><CardHeader><CardTitle className="flex items-center gap-2"><CheckCircle2 className="h-5 w-5 text-green-600"/>{i18n.t('hc.s161')}</CardTitle></CardHeader><CardContent className="space-y-1 text-sm"><p>{mutation.data.message}</p><p>Core: {mutation.data.core_name} (#{mutation.data.core_id})</p><p>Outbound: {mutation.data.outbound_tag} → {mutation.data.host}:{mutation.data.port}</p><p>Inbounds: {mutation.data.inbound_tags.join(', ')}</p><p>Live update: {mutation.data.live_on_nodes ? 'applied live' : 'saved; node restart may be required'}</p></CardContent></Card>}
  </div>
}
