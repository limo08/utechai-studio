import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

const communityProductExtension = fileURLToPath(new URL('./src/product/community.ts', import.meta.url))
const configuredProductExtension = process.env.UTECH_PRODUCT_UI_EXTENSION?.trim()
const developmentService = process.env.UTECH_DEV_SERVICE_URL?.trim().replace(/\/+$/, '')

// The deployed gateway serves the standalone product introduction page at
// /index.html while the SPA stays at /. Mirror that route in the dev server so
// `dev.sh` and `dev_dsh.sh` behave like a deployed gateway. The page itself
// lives in `public/landing/`, so it needs no SPA/i18n integration.
function landingDevRoute(): Plugin {
    return {
        name: 'utech-landing-dev-route',
        configureServer(server) {
            server.middlewares.use((req, res, next) => {
                const [path, query] = (req.url || '').split('?')
                if (path === '/index.html') {
                    req.url = query ? `/landing/index.html?${query}` : '/landing/index.html'
                } else if (path === '/welcome') {
                    res.statusCode = 302
                    res.setHeader('Location', '/index.html')
                    res.end()
                    return
                }
                next()
            })
        },
    }
}

// https://vitejs.dev/config/
export default defineConfig({
    plugins: [vue(), landingDevRoute()],
    resolve: {
        alias: {
            '@utech-product-extension': configuredProductExtension || communityProductExtension,
            '@utech-user-web': fileURLToPath(new URL('./src', import.meta.url)),
            'vue': fileURLToPath(new URL('./node_modules/vue', import.meta.url)),
            'naive-ui': fileURLToPath(new URL('./node_modules/naive-ui', import.meta.url)),
            'axios': fileURLToPath(new URL('./node_modules/axios', import.meta.url)),
        },
    },
    build: {
        target: 'esnext',
    },
    optimizeDeps: {
        esbuildOptions: {
            target: 'esnext',
        },
    },
    server: {
        host: '0.0.0.0',
        port: 3000,
        proxy: developmentService ? Object.fromEntries(
            ['/api', '/portal-api', '/knowledge-api', '/sso', '/aigc', '/askai-api', '/admin-api']
                .map((prefix) => [prefix, {
                    target: developmentService,
                    changeOrigin: true,
                    ws: prefix === '/askai-api',
                }]),
        ) : {
            '/api': {
                target: process.env.VITE_LEGACY_API_TARGET || 'http://127.0.0.1:8000',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/api/, ''),
            },
            '/portal-api': {
                target: process.env.VITE_PORTAL_API_TARGET || 'http://127.0.0.1:8100',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/portal-api/, ''),
            },
            '/knowledge-api': {
                target: process.env.VITE_KNOWLEDGE_API_TARGET || 'http://127.0.0.1:8100',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/knowledge-api/, ''),
            },
            '/sso': {
                target: process.env.VITE_SSO_API_TARGET || 'http://127.0.0.1:8100',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/sso/, ''),
            },
            '/aigc': {
                target: process.env.VITE_AIGC_API_TARGET || 'http://127.0.0.1:8000',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/aigc/, ''),
            },
            '/askai-api': {
                target: 'http://localhost:8000',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/askai-api/, ''),
                ws: true,
            },
            '/admin-api': {
                target: process.env.VITE_ADMIN_API_TARGET || 'http://127.0.0.1:8100',
                changeOrigin: true,
                rewrite: (path) => path.replace(/^\/admin-api/, ''),
            },
        }
    }
})
