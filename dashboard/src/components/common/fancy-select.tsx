import React from 'react'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'

const EMPTY = '__empty__'
type Props = { value?: string | number; defaultValue?: string | number; onChange?: (event: any) => void; disabled?: boolean; className?: string; children?: React.ReactNode }

/** Themed replacement for the browser <select>; keeps the same <option> children and onChange contract. */
export function FancySelect({ value, defaultValue, onChange, disabled, className, children }: Props) {
  const options: { value: string; label: React.ReactNode; disabled?: boolean }[] = []
  const walk = (nodes: React.ReactNode) => React.Children.forEach(nodes, (node: any) => {
    if (!node) return
    if (node.type === 'option') options.push({ value: String(node.props.value ?? node.props.children), label: node.props.children, disabled: node.props.disabled })
    else if (node.props?.children) walk(node.props.children)
  })
  walk(children)
  const encode = (v: string | number | undefined) => (v === undefined ? undefined : String(v) || EMPTY)
  return <Select value={encode(value)} defaultValue={encode(defaultValue)} disabled={disabled} onValueChange={next => onChange?.({ target: { value: next === EMPTY ? '' : next }, currentTarget: { value: next === EMPTY ? '' : next } })}>
    <SelectTrigger className={className}><SelectValue /></SelectTrigger>
    <SelectContent>{options.map(o => <SelectItem key={o.value} value={o.value || EMPTY} disabled={o.disabled}>{o.label}</SelectItem>)}</SelectContent>
  </Select>
}
