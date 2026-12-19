import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import svgr from 'vite-plugin-svgr'
import path from 'path'
import { VitePWA } from 'vite-plugin-pwa'

const shellJavaScript = new Set<string>()

export default defineConfig({
  base: process.env.BASE_URL,
  clearScreen: false,
  server: {
    host: true,
    watch: {
      ignored: ['**/build/**'],
    },
  },
  build: {
    outDir: 'build',
    assetsDir: 'statics',
    emptyOutDir: false,
    // Avoid the extra gzip-size pass on every production build.
    reportCompressedSize: false,
    // Vite's default esbuild minifier is substantially faster than Terser.
    minify: 'esbuild',
    sourcemap: false,
    // Single-thread-friendly: fewer parallel chunk renders on small VPSes.
    rollupOptions: { maxParallelFileOps: 2 },
    // Let the bundler preserve lazy import boundaries; manual vendor groups
    // pulled chart and dialog dependencies into the initial app shell.
  },
  resolve: {
    dedupe: ['react', 'react-dom'],
    tsconfigPaths: true,
    alias: [
      {
        find: '@',
        replacement: path.resolve(import.meta.dirname, 'src'),
      },
    ],
  },
  optimizeDeps: {
    holdUntilCrawlEnd: false,
    entries: ['index.html'],
    include: [
      'react',
      'react-dom',
      'react/jsx-runtime',
      'react/jsx-dev-runtime',
      '@tanstack/react-query',
      'dayjs',
      'lodash.debounce',
      'react-use-websocket',
    ],
    exclude: ['monaco-editor', '@monaco-editor/react', 'ace-builds', 'react-ace', 'lucide-react'],
  },
  plugins: [
    tailwindcss(),
    react(),
    svgr(),
    {
      name: 'collect-shell-precache',
      generateBundle(_, bundle) {
        shellJavaScript.clear()
        const visit = (fileName: string) => {
          const chunk = bundle[fileName]
          if (chunk?.type !== 'chunk' || shellJavaScript.has(fileName)) return
          shellJavaScript.add(fileName)
          chunk.imports.forEach(visit)
        }
        // Follow static imports only; route, dialog and editor chunks stay deferred.
        Object.values(bundle).forEach(chunk => {
          if (chunk.type === 'chunk' && chunk.isEntry) visit(chunk.fileName)
        })
      },
    },
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: false,
      workbox: {
        // Large Monaco/Ace chunks are filtered out of the precache manifest
        // below and fetched lazily. Raise the scan ceiling so Workbox does not
        // fail the build while inspecting those intentionally non-precached JS files.
        maximumFileSizeToCacheInBytes: 8 * 1024 * 1024,
        // Workbox's default production mode runs a separate Terser pass in
        // closeBundle. Keep the generated SW readable/unminified to avoid that
        // expensive second minification; app chunks remain minified by Vite.
        // Set IDONTPANEL_SW_MINIFY=true to opt back into SW minification.
        mode: process.env.IDONTPANEL_SW_MINIFY === 'true' ? 'production' : 'development',
        navigateFallback: '/index.html',
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
        globIgnores: [
          'statics/editor.api*.js',
          'statics/ts.worker*.js',
          // Large editor engines are lazy-loaded and cached on first use below.
          // Excluding them from install-time precache avoids Workbox's 2 MiB limit.
          'statics/monaco-editor-*.js',
          'statics/mobile-code-ace-editor-*.js',
        ],
        // Preserve the shell offline without downloading every lazy chunk on install.
        manifestTransforms: [
          async entries => ({
            manifest: entries.filter(entry => !entry.url.endsWith('.js') || shellJavaScript.has(entry.url)),
            warnings: [],
          }),
        ],
        runtimeCaching: [
          {
            urlPattern: ({ request, url, sameOrigin }) => sameOrigin && request.destination === 'script' && /\/statics\/[^/]+\.js$/.test(url.pathname),
            handler: 'CacheFirst',
            options: {
              cacheName: 'pasarguard-lazy-javascript',
              cacheableResponse: { statuses: [200] },
              expiration: { maxEntries: 128, maxAgeSeconds: 30 * 24 * 60 * 60 },
            },
          },
        ],
        cleanupOutdatedCaches: true,
        skipWaiting: true,
        clientsClaim: true,
      },
    }),
  ],
})
