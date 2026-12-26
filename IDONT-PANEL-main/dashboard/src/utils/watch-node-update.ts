import { toast } from 'sonner'
import { $fetch } from '@/service/http'

type Status = { state: 'running' | 'success' | 'failed' | 'unknown'; time?: number }

const read = (nodeId: number) => $fetch<Status>(`/api/node/${nodeId}/update/status`).catch(() => null)

/** Call before triggering the update; run the returned function after it was scheduled. */
export async function prepareNodeUpdateWatch(nodeId: number) {
  const before = (await read(nodeId))?.time
  return (onDone: (ok: boolean) => void) => {
    let tries = 0
    const timer = window.setInterval(async () => {
      const status = await read(nodeId)
      const done = !!status && status.time !== before && (status.state === 'success' || status.state === 'failed')
      if (done) onDone(status.state === 'success')
      if (done || ++tries >= 90) window.clearInterval(timer)
      if (!done && tries >= 90) toast.warning('Node update status is unknown; check the Node logs.')
    }, 10000)
  }
}
