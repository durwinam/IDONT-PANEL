import { useQuery } from '@tanstack/react-query'

interface CachedRelease {
  version: string
  url: string
  timestamp: number
}

interface VersionCheckResult {
  hasUpdate: boolean
  latestVersion: string | null
  currentVersion: string | null
  releaseUrl: string | null
  isLoading: boolean
}

interface UseVersionCheckOptions {
  enabled?: boolean
}

const RELEASE_API_URL = 'https://api.github.com/repos/durwinam/IDONT-PANEL/releases/latest'
const REPO_URL = 'https://github.com/durwinam/IDONT-PANEL'
const CACHE_KEY = 'idont_panel_release_v2'
const CACHE_DURATION = 10 * 60 * 1000 // only a published GitHub Release (tag) counts as an update

function compareVersions(current: string, latest: string): number {
  const currentParts = current.replace(/^v/, '').split('.').map(Number)
  const latestParts = latest.replace(/^v/, '').split('.').map(Number)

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

async function fetchLatestRelease(): Promise<{ version: string; url: string } | null> {
  const cached = getCached()
  if (cached && Date.now() - cached.timestamp < CACHE_DURATION) {
    return { version: cached.version, url: cached.url }
  }

  try {
    const response = await fetch(RELEASE_API_URL, { referrerPolicy: 'no-referrer', credentials: 'omit', cache: 'no-store', headers: { Accept: 'application/vnd.github+json' } })

    if (!response.ok) {
      return cached ? { version: cached.version, url: cached.url } : null
    }

    const release = (await response.json()) as { tag_name?: string; html_url?: string; draft?: boolean; prerelease?: boolean }
    const tag = String(release.tag_name ?? '').trim().replace(/^v/i, '')
    const version = !release.draft && /^\d+\.\d+\.\d+/.test(tag) ? tag.match(/^\d+\.\d+\.\d+/)![0] : ''
    const url = release.html_url || REPO_URL

    if (version) setCache(version, url)
    return version ? { version, url } : null
  } catch {
    return cached ? { version: cached.version, url: cached.url } : null
  }
}

export function useVersionCheck(currentVersion: string | null, options: UseVersionCheckOptions = {}): VersionCheckResult {
  const enabled = options.enabled ?? true
  const { data, isLoading } = useQuery({
    queryKey: ['github-release-check'],
    queryFn: fetchLatestRelease,
    enabled,
    staleTime: CACHE_DURATION,
    gcTime: CACHE_DURATION * 2,
    refetchOnWindowFocus: false,
    refetchOnMount: 'always',
    refetchInterval: CACHE_DURATION,
    retry: 1,
  })

  const latestVersion = data?.version || null
  const cleanCurrentVersion = currentVersion?.replace(/^v/, '') || null

  const hasUpdate = enabled && !!(cleanCurrentVersion && latestVersion && compareVersions(cleanCurrentVersion, latestVersion) < 0)

  return {
    hasUpdate,
    latestVersion: enabled ? latestVersion : null,
    currentVersion: cleanCurrentVersion,
    releaseUrl: enabled ? data?.url || null : null,
    isLoading: enabled ? isLoading : false,
  }
}
