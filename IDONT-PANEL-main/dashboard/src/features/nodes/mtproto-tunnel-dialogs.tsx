import { FancySelect } from '@/components/common/fancy-select'
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Megaphone, Network, Plus, Trash2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { CopyButton } from '@/components/common/copy-button'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { fetcher } from '@/service/http'

export type TunnelItem = { id: number; name: string; host: string; tunnel_port: number; proxies: number }
export type TunnelProxy = {
  id: number
  name: string
  public_host: string
  port: number
  node_port?: number
  secret: string
  connection?: 'direct' | 'tunnel'
  forward_name?: string | null
  ad_tag?: string | null
}

const errorText = (error: any, fallback: string) => error?.data?.detail || error?.message || fallback
const selectClass = 'h-10 w-full rounded-md border border-input bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring'

export const TUNNELS_KEY = ['mtproto-tunnels']

/** Owner-only list of registered Iran tunnels; a tunnel is added by pasting the idont-tunnel:// link. */
export function TunnelsCard() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [link, setLink] = useState('')
  const { data = [] } = useQuery({ queryKey: TUNNELS_KEY, queryFn: () => fetcher<TunnelItem[]>('/api/mtproto-tunnels') })
  const refresh = () => queryClient.invalidateQueries({ queryKey: TUNNELS_KEY })
  const addMutation = useMutation({
    mutationFn: () => fetcher('/api/mtproto-tunnels', { method: 'POST', body: { name: name.trim(), link: link.trim() } }),
    onSuccess: async () => { setOpen(false); setName(''); setLink(''); await refresh(); toast.success(t('nodes.tunnel.added', { defaultValue: 'Tunnel added.' })) },
    onError: (error: any) => toast.error(errorText(error, t('error'))),
  })
  const deleteMutation = useMutation({
    mutationFn: (id: number) => fetcher(`/api/mtproto-tunnels/${id}`, { method: 'DELETE' }),
    onSuccess: async () => { await refresh(); toast.success(t('nodes.tunnel.deleted', { defaultValue: 'Tunnel deleted.' })) },
    onError: (error: any) => toast.error(errorText(error, t('error'))),
  })
  const installCmd = 'bash <(curl -fsSL https://raw.githubusercontent.com/durwinam/idont-tunnel/main/install.sh) install'

  return <Card>
    <CardHeader className="pb-3"><div className="flex items-start justify-between gap-2">
      <div><CardTitle className="flex items-center gap-2 text-base"><Network className="h-5 w-5 text-primary" />{t('nodes.tunnel.title', { defaultValue: 'Proxy tunnels' })}</CardTitle>
        <CardDescription className="mt-1">{t('nodes.tunnel.description', { defaultValue: 'Run the install command on your Iran server, then paste the tunnel link here. Proxies can then connect through the Iran address and forward port.' })}</CardDescription></div>
      <Button size="sm" onClick={() => setOpen(true)}><Plus className="mr-1 h-4 w-4" />{t('nodes.tunnel.add', { defaultValue: 'Add tunnel' })}</Button>
    </div></CardHeader>
    <CardContent className="space-y-3">
      <div className="flex items-center gap-2 rounded-lg border bg-muted/40 p-2"><code dir="ltr" className="min-w-0 flex-1 truncate text-xs">{installCmd}</code><CopyButton value={installCmd} /></div>
      {data.length === 0 ? <p className="text-sm text-muted-foreground">{t('nodes.tunnel.empty', { defaultValue: 'No tunnels yet.' })}</p> : <div className="grid gap-2">
        {data.map(item => <div key={item.id} className="flex items-center justify-between gap-3 rounded-lg border p-3">
          <div className="min-w-0"><p className="truncate font-medium">{item.name}</p><p dir="ltr" className="truncate text-xs text-muted-foreground">{item.host}:{item.tunnel_port}</p></div>
          <div className="flex items-center gap-2"><Badge variant="secondary">{item.proxies} {t('nodes.tunnel.proxies', { defaultValue: 'proxies' })}</Badge>
            <Button size="icon" variant="ghost" disabled={item.proxies > 0 || deleteMutation.isPending} onClick={() => deleteMutation.mutate(item.id)}><Trash2 className="h-4 w-4" /></Button></div>
        </div>)}
      </div>}
    </CardContent>
    <Dialog open={open} onOpenChange={setOpen}><DialogContent>
      <DialogHeader><DialogTitle>{t('nodes.tunnel.add', { defaultValue: 'Add tunnel' })}</DialogTitle><DialogDescription>{t('nodes.tunnel.addHelp', { defaultValue: 'Paste the idont-tunnel:// link printed by the Iran server script. Keep it secret.' })}</DialogDescription></DialogHeader>
      <div className="grid gap-3">
        <div className="grid gap-1.5"><Label>{t('name')}</Label><Input value={name} onChange={e => setName(e.target.value)} placeholder="Tehran-1" /></div>
        <div className="grid gap-1.5"><Label>{t('nodes.tunnel.link', { defaultValue: 'Tunnel link' })}</Label><Input dir="ltr" value={link} onChange={e => setLink(e.target.value)} placeholder="idont-tunnel://v1/..." /></div>
      </div>
      <DialogFooter><Button variant="outline" onClick={() => setOpen(false)}>{t('cancel')}</Button>
        <Button disabled={!name.trim() || !link.trim().startsWith('idont-tunnel://') || addMutation.isPending} onClick={() => addMutation.mutate()}>{addMutation.isPending ? t('loading') : t('save')}</Button></DialogFooter>
    </DialogContent></Dialog>
  </Card>
}

/** Owner-only: switch one proxy between a direct connection and an Iran tunnel. */
export function ConnectionDialog({ proxy, onClose, onDone }: { proxy: TunnelProxy | null; onClose: () => void; onDone: () => void }) {
  const { t } = useTranslation()
  const { data: tunnels = [] } = useQuery({ queryKey: TUNNELS_KEY, queryFn: () => fetcher<TunnelItem[]>('/api/mtproto-tunnels'), enabled: Boolean(proxy) })
  const [mode, setMode] = useState<'direct' | 'tunnel'>('direct')
  const [tunnelId, setTunnelId] = useState('')
  const [forwardPort, setForwardPort] = useState('')
  const [forwardName, setForwardName] = useState('')
  useEffect(() => {
    if (!proxy) return
    setMode(proxy.connection === 'tunnel' ? 'tunnel' : 'direct')
    setForwardName(proxy.forward_name || '')
    setForwardPort(proxy.connection === 'tunnel' ? String(proxy.port) : '')
  }, [proxy])
  useEffect(() => { if (!tunnelId && tunnels.length) setTunnelId(String(tunnels[0].id)) }, [tunnels, tunnelId])
  const mutation = useMutation({
    mutationFn: () => fetcher(`/api/my-mtproto-proxies/${proxy!.id}/connection`, {
      method: 'PUT',
      body: mode === 'direct' ? { mode } : { mode, tunnel_id: Number(tunnelId), forward_port: Number(forwardPort), forward_name: forwardName.trim() || undefined },
    }),
    onSuccess: () => { toast.success(t('nodes.tunnel.saved', { defaultValue: 'Connection updated.' })); onDone(); onClose() },
    onError: (error: any) => toast.error(errorText(error, t('error'))),
  })
  const toggle = (value: 'direct' | 'tunnel') => `rounded-lg border px-3 py-2 text-sm font-medium transition ${mode === value ? 'border-primary bg-primary/10 text-primary' : 'text-muted-foreground'}`
  const invalid = mode === 'tunnel' && (!tunnelId || !Number(forwardPort))
  return <Dialog open={Boolean(proxy)} onOpenChange={open => !open && onClose()}><DialogContent>
    <DialogHeader><DialogTitle>{t('nodes.tunnel.connection', { defaultValue: 'Connection mode' })}</DialogTitle>
      <DialogDescription>{t('nodes.tunnel.connectionHelp', { defaultValue: 'Direct uses the Node address. Tunnel uses the Iran address and forward port; the Node dials the Iran server.' })}</DialogDescription></DialogHeader>
    <div className="grid gap-3">
      <div className="grid grid-cols-2 gap-2"><button type="button" className={toggle('direct')} onClick={() => setMode('direct')}>{t('nodes.tunnel.direct', { defaultValue: 'Direct' })}</button><button type="button" className={toggle('tunnel')} onClick={() => setMode('tunnel')}>{t('nodes.tunnel.viaTunnel', { defaultValue: 'Via tunnel' })}</button></div>
      {mode === 'tunnel' ? <>
        {tunnels.length === 0 ? <p className="text-sm text-muted-foreground">{t('nodes.tunnel.noTunnels', { defaultValue: 'Add a tunnel first.' })}</p> : <div className="grid gap-1.5"><Label>{t('nodes.tunnel.tunnel', { defaultValue: 'Tunnel' })}</Label>
          <FancySelect className={selectClass} value={tunnelId} onChange={e => setTunnelId(e.target.value)}>{tunnels.map(item => <option key={item.id} value={item.id}>{item.name} — {item.host}</option>)}</FancySelect></div>}
        <div className="grid gap-1.5"><Label>{t('nodes.tunnel.forwardPort', { defaultValue: 'Forward port (Iran)' })}</Label><Input dir="ltr" type="number" min="1" max="65535" value={forwardPort} onChange={e => setForwardPort(e.target.value)} placeholder="443" /></div>
        <div className="grid gap-1.5"><Label>{t('nodes.tunnel.forwardName', { defaultValue: 'Forward name (optional)' })}</Label><Input dir="ltr" value={forwardName} onChange={e => setForwardName(e.target.value)} placeholder={forwardPort ? `fwd-${forwardPort}` : 'fwd-443'} />
          <p className="text-xs text-muted-foreground">{t('nodes.tunnel.forwardNameHelp', { defaultValue: 'Must match the forward created on the Iran server (default: fwd-<port>).' })}</p></div>
      </> : null}
    </div>
    <DialogFooter><Button variant="outline" onClick={onClose}>{t('cancel')}</Button><Button disabled={invalid || mutation.isPending} onClick={() => mutation.mutate()}>{mutation.isPending ? t('loading') : t('save')}</Button></DialogFooter>
  </DialogContent></Dialog>
}

/** Sponsor channel tag: step-by-step @MTProxybot registration guide plus the tag field. */
export function AdTagDialog({ proxy, onClose, onDone }: { proxy: TunnelProxy | null; onClose: () => void; onDone: () => void }) {
  const { t } = useTranslation()
  const [tag, setTag] = useState('')
  useEffect(() => { if (proxy) setTag(proxy.ad_tag || '') }, [proxy])
  const mutation = useMutation({
    mutationFn: () => fetcher(`/api/my-mtproto-proxies/${proxy!.id}/ad-tag`, { method: 'PUT', body: { ad_tag: tag } }),
    onSuccess: () => { toast.success(t('nodes.tunnel.tagSaved', { defaultValue: 'Sponsor tag saved.' })); onDone(); onClose() },
    onError: (error: any) => toast.error(errorText(error, t('error'))),
  })
  const hostPort = proxy ? `${proxy.public_host}:${proxy.port}` : ''
  const steps: { text: string; value?: string }[] = proxy ? [
    { text: t('nodes.tunnel.step1', { defaultValue: 'Open @MTProxybot and send:' }), value: '/newproxy' },
    { text: t('nodes.tunnel.step2', { defaultValue: 'When it asks for the address (host:port), send:' }), value: hostPort },
    { text: t('nodes.tunnel.step3', { defaultValue: 'When it asks for the secret, send only the first 32 characters:' }), value: proxy.secret.replace(/^(dd|ee)/i, '').slice(0, 32) },
    { text: t('nodes.tunnel.step4', { defaultValue: 'The bot replies with a 32-character tag. Paste it (or the whole reply) below, then send /myproxies in the bot, pick the proxy and press Set promotion.' }) },
  ] : []
  return <Dialog open={Boolean(proxy)} onOpenChange={open => !open && onClose()}><DialogContent>
    <DialogHeader><DialogTitle className="flex items-center gap-2"><Megaphone className="h-5 w-5 text-primary" />{t('nodes.tunnel.sponsor', { defaultValue: 'Sponsor channel' })}</DialogTitle>
      <DialogDescription>{t('nodes.tunnel.sponsorHelp', { defaultValue: 'Show your channel on top of the chat list of people who connect. Never share the link the bot gives you; share only the link from this panel.' })}</DialogDescription></DialogHeader>
    <ol className="grid gap-3">{steps.map((step, index) => <li key={index} className="grid gap-1.5 text-sm"><span>{index + 1}. {step.text}</span>
      {step.value ? <div className="flex items-center gap-2 rounded-lg border bg-muted/40 p-2"><code dir="ltr" className="min-w-0 flex-1 truncate text-xs">{step.value}</code><CopyButton value={step.value} /></div> : null}</li>)}</ol>
    <div className="grid gap-1.5"><Label>{t('nodes.tunnel.tag', { defaultValue: 'Promotion tag (32 characters)' })}</Label><Input dir="ltr" value={tag} onChange={e => setTag(e.target.value)} placeholder="0123456789abcdef0123456789abcdef" />
      <p className="text-xs text-muted-foreground">{t('nodes.tunnel.tagHelp', { defaultValue: 'Empty removes the tag. The Node must support promotion tags, otherwise saving fails and nothing changes.' })}</p></div>
    <DialogFooter><Button variant="outline" onClick={onClose}>{t('cancel')}</Button><Button disabled={mutation.isPending} onClick={() => mutation.mutate()}>{mutation.isPending ? t('loading') : t('save')}</Button></DialogFooter>
  </DialogContent></Dialog>
}
