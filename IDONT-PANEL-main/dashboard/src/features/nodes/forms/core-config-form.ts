import { z } from 'zod'

// Only backends implemented by the current Node bridge may be selected.
// MTProto and sing-box remain reserved until their real Node lifecycle is shipped.
export const coreBackendTypes = ['xray', 'wg'] as const
export type CoreBackendType = (typeof coreBackendTypes)[number]

export const coreConfigFormSchema = z.object({
  name: z.string().trim().min(1, 'Core name is required'),
  type: z.enum(coreBackendTypes).optional(),
  config: z.string().min(1, 'Configuration is required'),
  fallback_id: z.array(z.string()).optional(),
  excluded_inbound_ids: z.array(z.string()).optional(),
  public_key: z.string().optional(),
  private_key: z.string().optional(),
  restart_nodes: z.boolean().optional(),
})

export type CoreConfigFormValues = z.infer<typeof coreConfigFormSchema>

export const coreConfigFormDefaultValues: Partial<CoreConfigFormValues> = {
  name: '',
  type: 'xray',
  config: JSON.stringify({}, null, 2),
  fallback_id: [],
  excluded_inbound_ids: [],
  restart_nodes: true,
}
