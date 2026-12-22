import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { fetcher } from '@/service/http'

type Config = { default_public_address: string; node_overrides: Record<string, string> }
const URL = '/api/my-mtproto-proxies/public-defaults/config'

// Owner-only: default public domain/IP for representatives + optional per-Node override.
export default function MTProtoPublicDefaults({ nodes }: { nodes: Array<{ id: number; name: string }> }) {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: ['mtproto-public-defaults'], queryFn: () => fetcher<Config>(URL), staleTime: 60_000 })
  const [def, setDef] = useState('')
  const [over, setOver] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  useEffect(() => { if (data) { setDef(data.default_public_address || ''); setOver(data.node_overrides || {}) } }, [data])

  const save = async () => {
    setSaving(true)
    try {
      await fetcher(URL, { method: 'PUT', body: { default_public_address: def, node_overrides: over } })
      await qc.invalidateQueries({ queryKey: ['mtproto-public-defaults'] })
      toast.success('Saved')
    } catch { toast.error('Could not save public address settings') } finally { setSaving(false) }
  }

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">MTProto public address</CardTitle>
        <CardDescription>Default domain/IP for representatives. A per-Node value overrides it. Representatives cannot change it.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="space-y-1"><Label>Default address</Label><Input dir="ltr" value={def} placeholder="proxy.example.com" onChange={e => setDef(e.target.value)} /></div>
        {nodes.map(node => (
          <div key={node.id} className="space-y-1"><Label>{node.name} (override)</Label>
            <Input dir="ltr" value={over[String(node.id)] ?? ''} placeholder="(use default)" onChange={e => setOver(prev => ({ ...prev, [String(node.id)]: e.target.value }))} /></div>
        ))}
        <Button size="sm" disabled={saving} onClick={save}>Save</Button>
      </CardContent>
    </Card>
  )
}
