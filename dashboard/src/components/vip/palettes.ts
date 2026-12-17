// id, fa name, en name, background, card, accent A, accent B, accent C
export const VIP_PALETTES = [
  ['singularity', 'سیاه‌چاله', 'Singularity', '#030208', '#0d0a18', '#ffb45c', '#8a5cff', '#4de8ff'],
  ['neon', 'شهر نئون', 'Neon horizon', '#0b0220', '#180a33', '#ff3cac', '#2bd9fe', '#ffe45e'],
  ['aurora', 'شفق قطبی', 'Aurora', '#071421', '#0f2233', '#3ee6b0', '#8b7bff', '#5cc8ff'],
  ['orbit', 'مدار کهکشان', 'Orbit', '#120c26', '#1e1640', '#a78bfa', '#f472b6', '#67e8f9'],
  ['sea', 'دریای آزاد', 'Open sea', '#04181d', '#0b2a31', '#22d3c5', '#ffd27d', '#60a5fa'],
  ['flight', 'پرواز غروب', 'Sunset flight', '#1a0f1f', '#2a1930', '#ff8a5b', '#ff5c8a', '#ffd166'],
  ['lantern', 'شب فانوس', 'Lantern night', '#14100a', '#231c12', '#ffb938', '#ff6f61', '#7ed9a7'],
] as const

export const PRO_PALETTES = [
  ['emerald-champagne', 'زمرد و شامپاین', 'Emerald champagne', '#0b1210', '#131d1a', '#4fd6a5', '#e9d3a1', '#86c5d8'],
  ['navy-copper', 'سرمه‌ای و مس', 'Navy copper', '#0c1220', '#141c2e', '#f0a272', '#8fb4ff', '#d9c2a3'],
] as const

export type VipPaletteId = (typeof VIP_PALETTES)[number][0] | (typeof PRO_PALETTES)[number][0]

export const findPalette = (id: string | null) => [...VIP_PALETTES, ...PRO_PALETTES].find(p => p[0] === id) ?? VIP_PALETTES[2]

export function hsl(hex: string, maxL = 100) {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
  const max = Math.max(r, g, b)
  const d = max - Math.min(r, g, b)
  const l = max - d / 2
  const s = d ? d / (1 - Math.abs(2 * l - 1)) : 0
  const h = !d ? 0 : max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4
  return `${Math.round(h * 60)} ${Math.round(s * 100)}% ${Math.round(Math.min(l * 100, maxL))}%`
}

/** Theme tokens for one palette. `!important` so they win over the provider's inline variables. */
export function paletteCss(id: string | null, style = 'vip-template') {
  const [, , , bg, card, a, b, c] = findPalette(id)
  const rule = (selector: string, vars: Record<string, string>) =>
    `${selector}{${Object.entries(vars).map(([k, v]) => `--${k}:${v}!important`).join(';')}}`
  const hue = hsl(bg).split(' ')[0]
  const build = (dark: boolean) => {
    const [x, y, z] = [a, b, c].map(v => hsl(v, dark ? 100 : 36))
    const text = dark ? `${hue} 25% 94%` : `${hue} 40% 12%`
    const base = dark ? hsl(bg) : `${hue} 30% 96%`
    const surface = dark ? hsl(card) : '0 0% 100%'
    const soft = dark ? `${hue} 26% 16%` : `${hue} 24% 92%`
    const line = dark ? `${hue} 24% 22%` : `${hue} 20% 85%`
    const on = dark ? hsl(bg) : '0 0% 100%'
    const vars: Record<string, string> = {
      'vip-jade': x, 'vip-orchid': y, 'vip-apricot': z,
      background: base, foreground: text, card: surface, 'card-foreground': text, popover: surface, 'popover-foreground': text,
      primary: x, 'primary-foreground': on, secondary: soft, 'secondary-foreground': text, muted: soft,
      'muted-foreground': dark ? `${hue} 12% 70%` : `${hue} 12% 40%`, accent: soft, 'accent-foreground': text,
      border: line, input: soft, ring: x, 'chart-1': x, 'chart-2': y, 'chart-3': z,
      'sidebar-background': base, 'sidebar-foreground': text, 'sidebar-primary': x, 'sidebar-primary-foreground': on,
      'sidebar-accent': soft, 'sidebar-accent-foreground': text, 'sidebar-border': line, 'sidebar-ring': x,
    }
    return vars
  }
  return rule(`:root[data-style='${style}']`, build(true)) + rule(`:root.light[data-style='${style}']`, build(false))
}
