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
    <div className="flex items-center gap-3"><div className="rounded-xl bg-primary/10 p-3"><ArrowRightLeft className="h-6 w-6 text-primary"/></div><div><h1 className="text-2xl font-semibold">NeoExit Outbound</h1><p className="text-sm text-muted-foreground">Connect the NeoExit SOCKS5 service installed and maintained automatically by the IDONT PANEL host installer.</p></div></div>
    <Card><CardHeader><CardTitle className="flex items-center gap-2"><Server className="h-5 w-5"/>Connection</CardTitle><CardDescription>The IDONT PANEL installer installs the official NeoExit release on the Panel host; every Panel update runs the official NeoExit upgrade flow as well. This does not install NeoExit on remote Nodes. NeoExit defaults to a loopback-only listener; remote Nodes require an explicitly configured authenticated listener reachable over a private network and a firewall rule limited to those Node IPs. The default 127.0.0.1 is not reachable across Docker/remote-host boundaries.</CardDescription></CardHeader><CardContent className="grid gap-4 md:grid-cols-2">
      <div className="space-y-1"><Label>Core ID</Label><Input type="number" min="1" value={coreId} onChange={e => setCoreId(e.target.value)} placeholder="e.g. 1"/></div>
      <div className="space-y-1"><Label>Outbound tag</Label><Input value={tag} onChange={e => setTag(e.target.value)} placeholder="neoexit"/></div>
      <div className="space-y-1"><Label>SOCKS5 host</Label><Input value={host} onChange={e => setHost(e.target.value)} placeholder="Reachable Panel-host address"/></div>
      <div className="space-y-1"><Label>SOCKS5 port</Label><Input type="number" min="1" max="65535" value={port} onChange={e => setPort(e.target.value)}/></div>
      <div className="space-y-1 md:col-span-2"><Label>Inbound tags (comma-separated)</Label><Input value={tags} onChange={e => setTags(e.target.value)} placeholder="inbound-vless, inbound-vmess"/><p className="text-xs text-muted-foreground">Only traffic entering through these inbounds is routed to NeoExit.</p></div>
      <div className="space-y-1"><Label>SOCKS username (optional)</Label><Input value={username} onChange={e => setUsername(e.target.value)} autoComplete="off"/></div>
      <div className="space-y-1"><Label>SOCKS password (optional)</Label><Input value={password} onChange={e => setPassword(e.target.value)} type="password" autoComplete="new-password"/></div>
      <div className="md:col-span-2 rounded-lg border p-3 text-sm text-muted-foreground"><div className="mb-1 flex items-center gap-2 font-medium text-foreground"><Network className="h-4 w-4"/>What happens when you apply</div><ul className="list-disc space-y-1 pl-5"><li>The Panel host installer manages the official NeoExit service lifecycle; check /var/lib/idontpanel/neoexit-install-status.json and /var/log/idont-panel/operations/neoexit-*.log for install/update status.</li><li>The panel checks that the configured SOCKS listener is reachable from the Panel API.</li><li>An Xray SOCKS outbound is added or updated using the selected tag.</li><li>An inbound routing rule is added without replacing other core rules.</li><li>The core is validated and synchronized using the existing core update flow.</li></ul></div>
      <div className="md:col-span-2"><Button className="w-full" disabled={mutation.isPending || !coreId || !host.trim() || !port || !tags.trim() || !tag.trim()} onClick={() => mutation.mutate()}>{mutation.isPending ? 'Applying…' : 'Test connection and apply outbound'}</Button></div>
    </CardContent></Card>
    {mutation.data && <Card><CardHeader><CardTitle className="flex items-center gap-2"><CheckCircle2 className="h-5 w-5 text-green-600"/>Applied</CardTitle></CardHeader><CardContent className="space-y-1 text-sm"><p>{mutation.data.message}</p><p>Core: {mutation.data.core_name} (#{mutation.data.core_id})</p><p>Outbound: {mutation.data.outbound_tag} → {mutation.data.host}:{mutation.data.port}</p><p>Inbounds: {mutation.data.inbound_tags.join(', ')}</p><p>Live update: {mutation.data.live_on_nodes ? 'applied live' : 'saved; node restart may be required'}</p></CardContent></Card>}
  </div>
}
