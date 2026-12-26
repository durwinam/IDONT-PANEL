import type { CSSProperties } from 'react'
import { useTranslation } from 'react-i18next'
import { PRO_PALETTES, VIP_PALETTES, hsl } from './palettes'
import { VipScene } from './vip-scene'
import { setProPalette, setVipPalette, useProPalette, useVipPalette } from './use-vip-palette'

export function VipPalettePicker({ pro = false }: { pro?: boolean }) {
  const { i18n } = useTranslation()
  const fa = i18n.language?.startsWith('fa')
  const vipActive = useVipPalette()
  const proActive = useProPalette()
  const active = pro ? proActive : vipActive

  return (
    <div className="vip-picker" role="radiogroup" aria-label={fa ? 'رنگ تم' : 'Theme colors'}>
      {(pro ? PRO_PALETTES : VIP_PALETTES).map(([id, faName, enName, bg, , a, b, c], i) => (
        <button key={id} type="button" role="radio" aria-checked={active === id} className="vip-swatch" onClick={() => (pro ? setProPalette : setVipPalette)(id)} style={{ background: bg, color: a, animationDelay: `${i * 60}ms` }}>
          <span className="vip-swatch__screen" style={{ '--vip-jade': hsl(a), '--vip-orchid': hsl(b), '--vip-apricot': hsl(c), '--background': hsl(bg), '--foreground': '0 0% 95%' } as CSSProperties}>
            {pro ? (
              <span className="pro-backdrop pro-backdrop--mini">
                <i />
                <i />
              </span>
            ) : (
              <VipScene id={id} />
            )}
          </span>
          <span className="vip-swatch__name">{fa ? faName : enName}</span>
        </button>
      ))}
    </div>
  )
}
