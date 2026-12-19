const devBackend = process.env.NUXT_DEV_API_PROXY_TARGET || `http://127.0.0.1:${process.env.DEV_BACKEND_PORT || 8012}`

export default defineNuxtConfig({
  $development: {
    runtimeConfig: {
      apiBaseUrl: `${devBackend}/api`,
      public: {
        apiBaseUrl: '/api',
        // В режиме без nginx Nuxt не передаёт Upgrade от браузера в FastAPI.
        chatBaseUrl: /^https?:\/\/(localhost|127\.0\.0\.1):\d+$/.test(devBackend) ? `${devBackend}/api` : '',
      },
    },
  },
  devtools: { enabled: true },

  modules: [
    '@nuxt/ui',
    '@nuxtjs/color-mode',
    '@pinia/nuxt',
    'pinia-plugin-persistedstate/nuxt',
    '@nuxt/image',
    '@nuxt/icon',
    '@pinia/colada-nuxt'
  ],
  // IPX/sharp в docker-dev падает (IPX_ERROR / sharp-linux-x64), из‑за этого
  // NuxtImg → /_ipx/_/images/... отдаёт 500 (заглушки и локальные картинки «невидимы»).
  // provider: 'none' — отдаём исходный src как обычный <img> без оптимизации.
  image: {
    provider: 'none',
  },
  css: ['~/assets/css/main.css'],
  future: {
    compatibilityVersion: 4
  },
  runtimeConfig: {
    // Private keys that are exposed to the server
    apiBaseUrl: process.env.API_BASE_URL,
    
    // Keys within public are also exposed to the client
    public: {
      chatBaseUrl: '',
      apiBaseUrl: process.env.VITE_PUBLIC_API_URL
    }
  },
  // Настройки для работы через nginx
  nitro: {
    experimental: {
      wasm: true
    },
    // Указываем правильный baseURL для статических ресурсов
    baseURL: '/',
    // Настройки для правильной работы с API в production
    routeRules: {
      '/api/**': { 
        headers: { 'cache-control': 's-maxage=60' },
        cors: true
      },
      '/profile/documents': { ssr: false },
      '/cart': { ssr: false },
      '/checkout': { ssr: false },
    }
  },
  // Add explicit colorMode configuration
  ui: {
    colorMode: false,
    // Полностью отключаем автоматическую загрузку шрифтов
    fonts: false
  },
  // Configure Nuxt Icon
  icon: {
    size: '24px',
    class: 'icon',
    provider: 'server',
    serverBundle: {
      collections: ['heroicons', 'lucide', 'simple-icons']
    },
    aliases: {
      'nuxt': 'logos:nuxt-icon',
    }
  },
  compatibilityDate: '2024-11-27',
  ssr: true,
  colorMode: {
    preference: 'light', // принудительно использует только светлую тему
    fallback: 'light',   // если preference не указан, всё равно будет светлая
    classSuffix: '',     // убирает суффиксы классов (например 'light:')
    storage: 'none',     // не читать/не писать dark из localStorage и системы
  },
  app: {
    baseURL: '/',
    head: {
      title: 'TradeSynergy',
      htmlAttrs: {
        lang: 'ru',
      },
      meta: [
        { charset: 'utf-8' },
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'TradeSynergy - платформа для бизнеса' }
      ],
      link: [
        { rel: 'icon', type: 'image/x-icon', href: '/favicon.ico' }
      ],
      script: [
        {
          key: 'force-light-mode',
          innerHTML:
            "document.documentElement.classList.remove('dark');document.documentElement.classList.add('light');",
          type: 'text/javascript',
        },
      ],
    }
  },
  // Настройки для работы в dev режиме через nginx
  devServer: {
    host: '0.0.0.0',
    port: 3000
  },
  // Настройки для правильной генерации путей
  vite: {
    server: {
      // HMR: при доступе через nginx (localhost:8080) клиент подключается к тому же хосту/порту
      hmr: process.env.DEV_NGINX_PORT
        ? { clientPort: Number(process.env.DEV_NGINX_PORT), host: 'localhost', protocol: 'ws' }
        : true,
      proxy: {
        // Исключаем _nuxt_icon из прокси
        '^/api/(?!_nuxt_icon)': {
          // Dev proxy: в docker — NUXT_DEV_API_PROXY_TARGET=http://backend:8000
          // На хосте — http://localhost:8012 (порт бэкенда из DEV_BACKEND_PORT)
          target: devBackend,
          changeOrigin: true,
          secure: false,
          rewrite: (path) => path
        },
        // Вложения чата / логотипы: без nginx same-origin /uploads → 404 на Nuxt
        '^/uploads': {
          target: devBackend,
          changeOrigin: true,
          secure: false,
        },
      }
    }
  },
  // Конфигурация PostCSS
  postcss: {
    plugins: {
      '@tailwindcss/postcss': {},
      autoprefixer: {},
    }
  }
})