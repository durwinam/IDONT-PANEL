import { useSyncExternalStore } from 'react'
import { PRO_PALETTES, VIP_PALETTES, type VipPaletteId } from './palettes'

/** One remembered color choice per template. */
function createStore(key: string, list: readonly (readonly string[])[]) {
  const listeners = new Set<() => void>()
  let current: string | null = null
  const read = () => {
    if (current) return current
    let saved: string | null = null
    try {
      saved = localStorage.getItem(key)
    } catch {
      /* storage blocked: keep the default palette */
    }
    return (current = (list.find(p => p[0] === saved) ?? list.find(p => p[0] === 'aurora') ?? list[0])[0])
  }
  const set = (id: VipPaletteId) => {
    current = id
    try {
      localStorage.setItem(key, id)
    } catch {
      /* storage blocked: the choice lasts until reload */
    }
    listeners.forEach(l => l())
  }
  const subscribe = (l: () => void) => {
    listeners.add(l)
    return () => {
      listeners.delete(l)
    }
  }
  return { set, use: () => useSyncExternalStore(subscribe, read) }
}

const vip = createStore('idont-vip-palette', VIP_PALETTES)
const pro = createStore('idont-pro-palette', PRO_PALETTES)

export const setVipPalette = vip.set
export const useVipPalette = vip.use
export const setProPalette = pro.set
export const useProPalette = pro.use
