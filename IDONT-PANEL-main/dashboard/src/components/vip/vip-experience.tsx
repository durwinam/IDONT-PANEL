import { useEffect, useState } from 'react'
import { useTheme } from '@/app/providers/theme-provider'
import { VipLoader } from './vip-loader'
import { VipScene } from './vip-scene'
import { paletteCss } from './palettes'
import { useProPalette, useVipPalette } from './use-vip-palette'

const BOOT_KEY = 'idont-vip-booted'

function seenBoot() {
  try {
    return sessionStorage.getItem(BOOT_KEY) === '1'
  } catch {
    return true
  }
}

export function VipExperience() {
  const { customization } = useTheme()
  const isVip = customization.style === 'vip-template'
  const palette = useVipPalette()
  const proPalette = useProPalette()
  const [booting, setBooting] = useState(() => isVip && !seenBoot())

  useEffect(() => {
    if (!booting) return
    const id = window.setTimeout(() => {
      try {
        sessionStorage.setItem(BOOT_KEY, '1')
      } catch {
        /* private mode: the splash just shows again next load */
      }
      setBooting(false)
    }, 2200)
    return () => window.clearTimeout(id)
  }, [booting])

  if (customization.style === 'pro-template')
    return (
      <>
        <style>{paletteCss(proPalette, 'pro-template')}</style>
        <div className="pro-backdrop" aria-hidden="true">
          <i />
          <i />
        </div>
      </>
    )
  if (!isVip) return null

  return (
    <>
      <style>{paletteCss(palette)}</style>
      <div className="vip-backdrop">
        <VipScene id={palette} />
      </div>
      {booting && <VipLoader className="vip-boot" />}
    </>
  )
}
