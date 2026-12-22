import { useEffect, useState } from 'react'

/** Yalda night theme: default for 12 hours after this build is first opened, then the user's own theme returns. */
const START_KEY = 'idont-yalda-start'
const SEEN_KEY = 'idont-yalda-intro'
const WINDOW_MS = 12 * 60 * 60 * 1000
const REPLAY = 'idont-yalda-replay'

const read = (key: string) => { try { return localStorage.getItem(key) } catch { return null } }
const write = (key: string, value: string) => { try { localStorage.setItem(key, value) } catch { /* storage blocked */ } }

function remainingMs() {
  let start = Number(read(START_KEY))
  if (!start) { start = Date.now(); write(START_KEY, String(start)) }
  return Math.max(0, start + WINDOW_MS - Date.now())
}

export function Pomegranate({ size = 24, className = '' }: { size?: number; className?: string }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
    <path d="M24 14l-2-10 6 5 4-7 4 7 6-5-2 10z" fill="#b91c1c" />
    <circle cx="32" cy="37" r="24" fill="#dc2626" />
    <path d="M32 22c10 0 17 7 17 16s-7 16-17 16-17-7-17-16 7-16 17-16z" fill="#fde2c4" />
    {[[26, 31], [35, 29], [42, 37], [31, 39], [23, 41], [37, 46], [28, 48]].map(([x, y]) => <ellipse key={`${x}-${y}`} cx={x} cy={y} rx="3.6" ry="4.4" fill="#be123c" />)}
  </svg>
}

export function Watermelon({ size = 24, className = '' }: { size?: number; className?: string }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
    <path d="M4 22h56a28 28 0 0 1-56 0z" fill="#166534" />
    <path d="M8 22h48a24 24 0 0 1-48 0z" fill="#bbf7d0" />
    <path d="M12 22h40a20 20 0 0 1-40 0z" fill="#ef4444" />
    {[[23, 29], [32, 34], [41, 29], [28, 25], [37, 25]].map(([x, y]) => <ellipse key={`${x}-${y}`} cx={x} cy={y} rx="1.6" ry="2.4" fill="#1c1917" />)}
  </svg>
}

/** Small decoration next to the panel logo; click replays the greeting. Hidden once the theme expires. */
export function YaldaBadge() {
  const [active] = useState(() => remainingMs() > 0)
  if (!active) return null
  return <span role="button" title="شب چله خجسته باد" className="yalda-badge inline-flex shrink-0 items-center"
    onClick={event => { event.preventDefault(); event.stopPropagation(); window.dispatchEvent(new Event(REPLAY)) }}>
    <Pomegranate size={18} /><Watermelon size={18} />
  </span>
}

const VARS = (bg: string, card: string, border: string, fg: string) => `
  --background:${bg}!important;--card:${card}!important;--popover:${card}!important;--border:${border}!important;--input:${border}!important;
  --foreground:${fg}!important;--card-foreground:${fg}!important;--popover-foreground:${fg}!important;
  --primary:350 78% 46%!important;--primary-foreground:40 100% 97%!important;--ring:350 78% 50%!important;
  --sidebar-primary:350 78% 46%!important;--sidebar-ring:350 78% 50%!important;
  --chart-1:350 80% 55%!important;--chart-2:142 55% 40%!important;--chart-3:28 90% 55%!important;--chart-4:330 70% 55%!important;--chart-5:45 90% 55%!important;`

const CSS = `
html.yalda{${VARS('15 60% 97%', '20 70% 99%', '355 45% 86%', '350 45% 14%')}--accent:355 75% 93%!important;--sidebar-accent:355 75% 93%!important;--muted:15 45% 93%!important}
html.yalda.dark{${VARS('348 45% 7%', '348 40% 10%', '350 35% 21%', '30 60% 94%')}--accent:350 45% 17%!important;--sidebar-accent:350 45% 17%!important;--muted:348 30% 14%!important;--sidebar-background:348 45% 8%!important}
html.yalda body{background-image:radial-gradient(900px 500px at 100% -10%,rgba(220,38,38,.16),transparent 70%),radial-gradient(700px 500px at -10% 110%,rgba(190,18,60,.14),transparent 70%);background-attachment:fixed}
.yalda-badge{gap:1px;cursor:pointer;animation:yalda-swing 3s ease-in-out infinite;transform-origin:top center}
.yalda-intro{position:fixed;inset:0;z-index:200;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:22px;overflow:hidden;cursor:pointer;color:#fff7ed;background:radial-gradient(circle at 50% 40%,#9f1239,#450a0a 55%,#12040a);animation:yalda-fade .5s ease both}
.yalda-hero{display:flex;gap:20px;animation:yalda-pop .9s cubic-bezier(.2,1.6,.4,1) both;filter:drop-shadow(0 0 40px rgba(251,113,133,.7))}
.yalda-title{padding:0 24px;text-align:center;font-size:clamp(24px,6vw,52px);font-weight:800;line-height:1.7;text-shadow:0 0 30px rgba(251,113,133,.9);animation:yalda-rise .9s .45s ease both}
.yalda-sub{font-size:14px;opacity:.75;animation:yalda-rise .9s .9s ease both}
.yalda-fall{position:absolute;top:-70px;animation:yalda-fall linear infinite}
@keyframes yalda-swing{50%{transform:rotate(9deg)}}
@keyframes yalda-fade{from{opacity:0}}
@keyframes yalda-pop{from{opacity:0;transform:scale(.2) rotate(-25deg)}}
@keyframes yalda-rise{from{opacity:0;transform:translateY(34px);filter:blur(8px)}}
@keyframes yalda-fall{to{transform:translateY(115vh) rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.yalda-badge,.yalda-intro *{animation:none!important}.yalda-fall{display:none}}
`

export function YaldaExperience() {
  const [active, setActive] = useState(() => remainingMs() > 0)
  const [intro, setIntro] = useState(() => remainingMs() > 0 && !read(SEEN_KEY))

  useEffect(() => {
    const left = remainingMs()
    document.documentElement.classList.toggle('yalda', left > 0)
    if (!left) return
    const expire = window.setTimeout(() => { setActive(false); setIntro(false); document.documentElement.classList.remove('yalda') }, left)
    const replay = () => setIntro(true)
    window.addEventListener(REPLAY, replay)
    return () => { window.clearTimeout(expire); window.removeEventListener(REPLAY, replay) }
  }, [])

  useEffect(() => {
    if (!intro) return
    const close = window.setTimeout(() => { write(SEEN_KEY, '1'); setIntro(false) }, 6500)
    return () => window.clearTimeout(close)
  }, [intro])

  if (!active) return null
  return <>
    <style>{CSS}</style>
    {intro ? <div className="yalda-intro" dir="rtl" role="dialog" aria-label="شب چله خجسته باد" onClick={() => { write(SEEN_KEY, '1'); setIntro(false) }}>
      {Array.from({ length: 16 }, (_, i) => {
        const Fruit = i % 2 ? Watermelon : Pomegranate
        return <span key={i} className="yalda-fall" style={{ left: `${(i * 61) % 100}%`, animationDuration: `${4 + (i % 5)}s`, animationDelay: `${-(i % 7) * 0.8}s`, opacity: 0.75 }}><Fruit size={26 + (i % 4) * 8} /></span>
      })}
      <div className="yalda-hero"><Pomegranate size={120} /><Watermelon size={120} /></div>
      <h1 className="yalda-title">شب چله همه دوستان خجسته باد</h1>
      <p className="yalda-sub">برای ورود کلیک کنید</p>
    </div> : null}
  </>
}
