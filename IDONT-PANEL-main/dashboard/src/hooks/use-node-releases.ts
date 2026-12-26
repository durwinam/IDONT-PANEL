import { useQuery } from '@tanstack/react-query'

interface CachedRelease {
  version: string
  url: string
  timestamp: number
}

interface NodeReleaseResult {
  latestVersion: string | null
  releaseUrl: string | null
  isLoading: boolean
  hasUpdate: (currentVersion: string | null) => boolean
}

const VERSION_URL = 'https://raw.githubusercontent.com/durwinam/IDONT-NODE/main/PASARGUARDPRO_NODE_RELEASE'
const REPO_URL = 'https://github.com/durwinam/IDONT-NODE'
// Newest Node release this Panel build ships against.
const MIN_NODE_VERSION = '0.4.0'
const CACHE_KEY = 'idont_node_release'
const CACHE_DURATION = 10 * 60 * 1000

function compareVersions(current: string, latest: string): number {
  const currentParts = current
    .trim()
    .replace(/^v/i, '')
    .split(/[\.-]/)
    .filter(p => !isNaN(Number(p)))
    .map(Number)
  const latestParts = latest
    .trim()
    .replace(/^v/i, '')
    .split(/[\.-]/)
    .filter(p => !isNaN(Number(p)))
    .map(Number)

  for (let i = 0; i < Math.max(currentParts.length, latestParts.length); i++) {
    const curr = currentParts[i] || 0
    const lat = latestParts[i] || 0
    if (curr < lat) return -1
    if (curr > lat) return 1
  }
  return 0
}

function getCached(): CachedRelease | null {
  try {
    const cached = localStorage.getItem(CACHE_KEY)
    if (!cached) return null
    return JSON.parse(cached)
  } catch {
    return null
  }
}

function setCache(version: string, url: string): void {
  try {
    const data: CachedRelease = { version, url, timestamp: Date.now() }
    localStorage.setItem(CACHE_KEY, JSON.stringify(data))
  } catch {
    return
  }
}

async function fetchLatestNodeRelease(): Promise<{ version: string; url: string }> {
  const cached = getCached()
  if (cached && Date.now() - cached.timestamp < CACHE_DURATION) {
    return { version: cached.version, url: cached.url }
  }

  let version = MIN_NODE_VERSION
  try {
    const response = await fetch(VERSION_URL, { referrerPolicy: 'no-referrer', credentials: 'omit', cache: 'no-store' })
    if (response.ok) {
      const remote = (await response.text()).trim().replace(/^v/i, '')
      if (/^\d+\.\d+\.\d+$/.test(remote) && compareVersions(remote, version) > 0) version = remote
    }
  } catch {
    // Offline: fall back to the version bundled with this Panel.
  }
  setCache(version, REPO_URL)
  return { version, url: REPO_URL }
}

export function useNodeReleases(): NodeReleaseResult {
  const { data, isLoading } = useQuery({
    queryKey: ['github-node-release-check'],
    queryFn: fetchLatestNodeRelease,
    staleTime: CACHE_DURATION,
    gcTime: CACHE_DURATION * 2,
    refetchOnWindowFocus: false,
    refetchOnMount: false,
    refetchInterval: CACHE_DURATION,
    retry: 1,
  })

  const hasUpdate = (currentVersion: string | null) => {
    if (!currentVersion || !data?.version) return false
    const cleanCurrent = currentVersion.trim().replace(/^v/i, '')
    const cleanLatest = data.version.trim().replace(/^v/i, '')
    return compareVersions(cleanCurrent, cleanLatest) < 0
  }

  return {
    latestVersion: data?.version || null,
    releaseUrl: data?.url || null,
    isLoading,
    hasUpdate,
  }
}
