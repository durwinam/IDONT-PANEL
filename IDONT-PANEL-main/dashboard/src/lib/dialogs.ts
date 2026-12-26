/** Themed, promise-based replacements for window.confirm / alert / prompt. */
import i18n from 'i18next'

function open(message: string, mode: 'confirm' | 'alert' | 'prompt'): Promise<string | null> {
  return new Promise(resolve => {
    const fa = Boolean(i18n.language?.startsWith('fa'))
    const root = document.createElement('div')
    root.dir = fa ? 'rtl' : 'ltr'
    root.style.cssText = 'position:fixed;inset:0;z-index:300;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(0,0,0,.55);backdrop-filter:blur(6px);pointer-events:auto'
    const box = document.createElement('div')
    box.setAttribute('role', 'alertdialog')
    box.className = 'w-full max-w-md rounded-2xl border bg-card p-5 text-card-foreground shadow-2xl'
    const text = document.createElement('p')
    text.className = 'whitespace-pre-wrap break-words text-sm leading-7'
    text.textContent = message
    const input = document.createElement('input')
    input.className = 'mt-3 h-10 w-full rounded-xl border bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-primary'
    const row = document.createElement('div')
    row.className = 'mt-5 flex justify-end gap-2'
    const done = (value: string | null) => { root.remove(); document.removeEventListener('keydown', onKey, true); resolve(value) }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); done(null) }
      if (e.key === 'Enter') { e.preventDefault(); done(mode === 'prompt' ? input.value : '') }
    }
    const button = (label: string, primary: boolean, value: () => string | null) => {
      const b = document.createElement('button')
      b.type = 'button'
      b.textContent = label
      b.className = `rounded-xl px-4 py-2 text-sm font-semibold ${primary ? 'bg-primary text-primary-foreground' : 'border bg-background'}`
      b.onclick = () => done(value())
      row.appendChild(b)
      return b
    }
    if (mode !== 'alert') button(fa ? 'انصراف' : 'Cancel', false, () => null)
    const ok = button(fa ? 'تأیید' : 'OK', true, () => (mode === 'prompt' ? input.value : ''))
    box.append(text, ...(mode === 'prompt' ? [input] : []), row)
    root.appendChild(box)
    // Keep clicks inside this dialog from closing an underlying modal.
    root.addEventListener('pointerdown', e => e.stopPropagation())
    document.body.appendChild(root)
    document.addEventListener('keydown', onKey, true)
    ;(mode === 'prompt' ? input : ok).focus()
  })
}

export const askConfirm = async (message: string) => (await open(message, 'confirm')) !== null
export const askAlert = async (message: string) => { await open(message, 'alert') }
export const askText = (message: string) => open(message, 'prompt')
