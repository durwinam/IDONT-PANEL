import { FancySelect } from '@/components/common/fancy-select'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Gauge, Loader2 } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { NodeStatus, nodeOutboundsLatency, useGetNodes } from '@/service/api'

/** `null` means the node has no result for that tag; a negative number means unreachable. */
type Result = number | null

/** Deadline of the panel-to-node request; the node limits each outbound itself. */
const TIMEOUT_SECONDS = 30

export function useOutboundPing(coreId: number | null) {
  const { t } = useTranslation()
  const [chosen, setChosen] = useState<number | null>(null)
  const [results, setResults] = useState<Record<string, Result>>({})
  const [pending, setPending] = useState<string[]>([])

  const { data } = useGetNodes(
    { status: NodeStatus.connected, core_id: coreId ?? undefined, limit: 1000, offset: 0 },
    { query: { enabled: coreId !== null, refetchOnWindowFocus: false } },
  )
  const nodes = coreId === null ? [] : (data?.nodes ?? [])
  const nodeId = nodes.some(node => node.id === chosen) ? chosen : (nodes[0]?.id ?? null)

  // Results belong to one node of one core.
  useEffect(() => setResults({}), [nodeId, coreId])

  const ping = async (tags: string[], all = false) => {
    if (nodeId === null) {
      toast.error(t('coreEditor.providers.noNode'))
      return
    }
    setPending(list => [...list, ...tags])
    try {
      const response = await nodeOutboundsLatency(nodeId, { ...(all ? {} : { name: tags[0] }), timeout: TIMEOUT_SECONDS })
      const found = new Map((response.latencies ?? []).map(item => [item.name, item.alive ? item.delay : -1]))
      setResults(current => ({ ...current, ...Object.fromEntries(tags.map(tag => [tag, found.get(tag) ?? null])) }))
    } catch (error) {
      const detail = (error as { data?: { detail?: unknown } })?.data?.detail
      toast.error(t('coreEditor.providers.pingFailed'), { description: typeof detail === 'string' ? detail : undefined })
    } finally {
      setPending(list => list.filter(tag => !tags.includes(tag)))
    }
  }

  return { nodes, nodeId, setNodeId: setChosen, results, pending, ping }
}

export type OutboundPing = ReturnType<typeof useOutboundPing>

export function OutboundPingCell({ tag, state }: { tag: string; state: OutboundPing }) {
  const { t } = useTranslation()
  const busy = state.pending.includes(tag)
  const result = state.results[tag]
  const color = result === undefined || result === null ? 'text-muted-foreground' : result < 0 ? 'text-destructive' : 'text-green-600 dark:text-green-400'

  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      dir="ltr"
      className={`h-7 min-w-20 font-mono text-xs ${color}`}
      disabled={!tag || busy}
      title={result === null ? t('coreEditor.providers.noResult') : 'Ping'}
      onClick={event => {
        event.stopPropagation()
        void state.ping([tag])
      }}
    >
      {busy ? <Loader2 className="size-3.5 animate-spin" /> : result === undefined ? <Gauge className="size-3.5" /> : result === null ? '—' : result < 0 ? '✕' : `${result} ms`}
    </Button>
  )
}

export function OutboundPingToolbar({ tags, state }: { tags: string[]; state: OutboundPing }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center gap-2">
      {state.nodes.length > 1 && (
        <FancySelect
          aria-label={t('coreEditor.outbound.latency.node', { defaultValue: 'Connected node' })}
          className="bg-background h-9 max-w-32 rounded-md border px-2 text-sm"
          value={state.nodeId ?? ''}
          onChange={event => state.setNodeId(Number(event.target.value))}
        >
          {state.nodes.map(node => (
            <option key={node.id} value={node.id}>
              {node.name}
            </option>
          ))}
        </FancySelect>
      )}
      <Button type="button" variant="outline" size="sm" className="h-9" disabled={!tags.length || state.pending.length > 0} onClick={() => void state.ping(tags, true)}>
        {state.pending.length > 0 ? <Loader2 className="size-4 animate-spin" /> : <Gauge className="size-4" />}
        <span className="hidden sm:inline">{t('coreEditor.outbound.latency.testAll', { defaultValue: 'Test all' })}</span>
      </Button>
    </div>
  )
}
