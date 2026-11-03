# Next.js 16.4.4 cheat-sheet

App Router · React 19.3 · TypeScript 6 strict · Tailwind CSS 4.3 · ESLint 10 · pnpm monorepo on Windows.

Everything here comes from the docs bundled with the installed version. Each `Source:` path is relative to
`apps/web/node_modules/next/dist/docs/`. If this sheet and your memory disagree, trust the sheet. If the sheet
and those files disagree, trust the files. **CHANGED IN 16** marks behaviour that differs from Next 15; the minor
version is added when the docs give one, as in **CHANGED IN 16 (16.3)**. Snippets are TypeScript only.
Lines marked *(inference)* or *(verify)* are conclusions drawn from the docs, not statements the docs make.

---

## 0. Quick answers
Source: the docs cited in the section each row points to.

| Question | Answer |
| --- | --- |
| Is middleware now `proxy.ts`? | **CHANGED IN 16.** Yes. Put `proxy.ts` in the project root or `src/`, at the same level as `app/`. Export `function proxy(request: NextRequest)`, either as the named export `proxy` or as the default export, plus an optional `export const config = { matcher }`. It always runs on Node.js, and a `runtime` export throws. `middleware.ts` is deprecated but still works; keep it only if you need Edge. See §6. |
| Are `params`, `searchParams`, `cookies()`, `headers()`, `draftMode()` async? | **Yes, all five. CHANGED IN 16:** synchronous access has been removed completely. These are Promises too: `params` and `id` in `opengraph-image`, `twitter-image`, `icon` and `apple-icon`, and `id` in `sitemap`. See §4. |
| Does `next lint` exist? | **No. CHANGED IN 16:** the command is removed, `next build` no longer lints, and the `eslint` key in `next.config` is gone. Run `pnpm exec eslint .` instead. See §14. |
| What is the ESLint flat config for `eslint-config-next@16`? | `defineConfig([...nextVitals, ...nextTs, globalIgnores([...])])`. The exact snippet is in §14. |
| Is Turbopack the default for dev and build? | **CHANGED IN 16:** yes, for both `next dev` and `next build`. Opt out with `--webpack`. A custom `webpack` config makes `next build` fail. See §2. |
| What is the default for `cacheComponents`? | Off until you set it. New apps from `create-next-app` have it on; this repo does not. To enable, set `cacheComponents: true` **and** `partialPrefetching: true`. After that, data is dynamic by default and runtime APIs or uncached data must sit inside `<Suspense>` or `'use cache'`, otherwise you get a blocking-route error. `Date.now()` and `Math.random()` need `connection()`. The `dynamic`, `revalidate`, `fetchCache`, `dynamicParams` and `runtime` segment configs cause errors. PPR becomes the default. See §7. |
| How do I add security headers? | Add `async headers()` to `next.config.ts`, returning `[{ source: '/(.*)', headers: [...] }]`. A static CSP can go there too. A nonce-based CSP needs `proxy.ts` and fully dynamic rendering. See §10 and §11. |
| How do I self-host Google Fonts? | Use `next/font/google`. It **downloads the CSS and font files at build time** and serves them from your own domain, so the browser never contacts Google. See §12. |
| How do OG images work? | `opengraph-image.tsx` default-exports a function that returns `new ImageResponse(jsx, { ...size, fonts })` from `next/og`. Export `alt`, `size` (`{ width: 1200, height: 630 }`) and `contentType` alongside it. It runs on Node.js and is prerendered at build time unless it uses request data. Fonts must be ttf, otf or woff, the bundle limit is 500 KB, and layout is flexbox only. See §17. |
| How do `sitemap.ts` and `robots.ts` work? | `app/sitemap.ts` returns `MetadataRoute.Sitemap` and `app/robots.ts` returns `MetadataRoute.Robots`. Both are special Route Handlers and are cached by default. With `generateSitemaps`, `id` arrives as `Promise<string>` (**CHANGED IN 16**). See §18. |
| How does MDX work with `@next/mdx`? | Install `@next/mdx`, `@mdx-js/loader`, `@mdx-js/react` and `@types/mdx`. A `mdx-components.tsx` file at the project root, next to `app/`, is **required**. Set `pageExtensions: ['js','jsx','md','mdx','ts','tsx']`. Under Turbopack, pass remark and rehype plugins as **strings**, with serializable options. See §20. |
| What is the minimum Node version? | **CHANGED IN 16:** Node.js 20.9.0, so Node 18 is no longer supported. TypeScript must be 5.1.0 or later. ESLint 10 itself needs Node `^20.19.0 \|\| ^22.13.0 \|\| >=24`. See §1. |
| Which APIs were removed? | AMP, `next lint`, runtime config, three `devIndicators` options, `experimental.dynamicIO`, `experimental.useCache`, `experimental.ppr`, `experimental_ppr` and `unstable_rootParams`. `next/legacy/image` and `images.domains` are only **deprecated**. The full table is in §3. |

---

## 1. Versions & toolchain
Source: `01-app/02-guides/upgrading/version-16.md`, `01-app/03-api-reference/05-config/03-eslint.md`, `01-app/03-api-reference/05-config/01-next-config-js/useTypeScriptCli.md`

- **CHANGED IN 16:** Node.js 20.9.0+ and TypeScript 5.1.0+. Supported browsers are Chrome, Edge and Firefox 111+ and Safari 16.4+.
- The App Router runs on a React canary that includes the 19.2 features (`<ViewTransition>`, `useEffectEvent`, `<Activity>`). Keep `@types/react` and `@types/react-dom` up to date.
- `next build` type-checks with the **project-local `tsc` CLI by default**, which works with TypeScript 6 and allows TypeScript 7; errors print as raw `tsc` output. `experimental.useTypeScriptCli: false` switches back to the compiler API.
- **CHANGED IN 16:** `reactCompiler: true` is now a stable top-level option. It is off by default, needs `babel-plugin-react-compiler`, and slows builds because it runs through Babel.
- Upgrade with `pnpm dlx @next/codemod@canary upgrade latest`. That codemod does **not** fix leftover synchronous Request API access, so also run `npx @next/codemod@canary next-async-request-api .`.
- `eslint-config-next@16` needs ESLint 9 or later. **CHANGED IN 16 (16.4):** ESLint 10 is supported from `eslint-config-next@16.4.0`.

## 2. Turbopack (default bundler)
Source: `01-app/02-guides/upgrading/version-16.md`, `01-app/03-api-reference/05-config/01-next-config-js/turbopack.md`, `.../next-config-js/transpilePackages.md`

- **CHANGED IN 16:** both `next dev` and `next build` use Turbopack, so remove `--turbopack` and `--turbo` from your scripts. Opt out with `--webpack`, for example `"build": "next build --webpack"`.
- If the config contains any `webpack` key, `next build` **fails**; plugins often add one without you noticing. Either move the setup into `turbopack` options, run `next build --turbopack` (which ignores the webpack config), or use `--webpack`.
- **CHANGED IN 16:** the config lives under a top-level `turbopack` key, no longer `experimental.turbopack`. Its options are `root`, `rules`, `resolveAlias`, `resolveExtensions` and `debugIds`.

```ts
// next.config.ts
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  turbopack: {
    resolveAlias: {
      fs: { browser: './empty.ts' }, // last resort; better to stop client code importing Node modules
    },
    rules: {
      '*.svg': { loaders: ['@svgr/webpack'], as: '*.js' },
    },
  },
}

export default nextConfig
```

Pitfalls
- `root` is detected from the lockfile (`pnpm-lock.yaml`), so in a pnpm monorepo it is the repo root. Files outside `root` don't resolve. Never widen it, for example to your home directory, because Turbopack watches everything under its roots.
- Loaders must return JavaScript, and their options must be plain JSON-like values, so a `require()`d plugin won't work. Rule globs use `/` even on Windows.
- `resolveExtensions` **replaces** the default list (`.tsx .ts .jsx .js .mjs .json`), so list every extension you still need.
- Sass `@import '~pkg/...'` fails because the `~` prefix is unsupported. Drop the `~`, or add `resolveAlias: { '~*': '*' }`. The filesystem cache is on for both dev and build (`experimental.turbopackFileSystemCacheFor{Dev,Build}`).
- **CHANGED IN 16:** `next dev` writes to `.next/dev`, so dev and build can run at the same time. A lockfile stops two `next dev` or two `next build` processes from running on the same project.
- **CHANGED IN 16:** during `next dev`, `process.argv.includes('dev')` inside `next.config` returns `false`. Check `process.env.NODE_ENV === 'development'` or the `phase` argument instead.
- Workspace packages are transpiled automatically, so `transpilePackages` is only for `node_modules` dependencies that ship raw TS or JSX. A package can't be in both `transpilePackages` and `serverExternalPackages`; the build throws.

## 3. Removed vs deprecated (CHANGED IN 16)
Source: `01-app/02-guides/upgrading/version-16.md`, `01-app/03-api-reference/03-file-conventions/02-route-segment-config/runtime.md`, `01-app/02-guides/upgrading/codemods.md`

| Removed | Replacement |
| --- | --- |
| AMP: the `amp` config, `next/amp` (`useAmp`) and `export const config = { amp: true }` | none |
| The `next lint` command, the `eslint` key in `next.config`, and linting during `next build` | ESLint CLI (§14) |
| `serverRuntimeConfig`, `publicRuntimeConfig`, and `getConfig` from `next/config` | Environment variables (§21), plus `connection()` for reads at request time |
| `devIndicators.appIsrStatus`, `buildActivity` and `buildActivityPosition` | `devIndicators: { position }`, or `false` to hide it |
| `experimental.dynamicIO` and `experimental.useCache` | `cacheComponents: true`. This is more than a rename (§7). |
| `experimental.ppr` and the `experimental_ppr` route config | `cacheComponents`, where PPR is the default |
| `unstable_rootParams` | `next/root-params` |
| Synchronous `params`, `searchParams`, `cookies()`, `headers()` and `draftMode()` | `await`, or React `use()` |
| The `size` and `First Load JS` columns in `next build` output | Lighthouse, or field Web Vitals |

| Deprecated (still works, but migrate) | Use instead |
| --- | --- |
| The `middleware.ts` file and `middleware` export | `proxy.ts` and the `proxy` export (§6) |
| `next/legacy/image` | `next/image` |
| `images.domains` | `images.remotePatterns` |
| `revalidateTag(tag)` with one argument (also a TS error) | `revalidateTag(tag, 'max')` or `updateTag(tag)` (§7) |
| `unstable_cacheLife` and `unstable_cacheTag` | `cacheLife` and `cacheTag`, which are stable (codemod `remove-unstable-prefix`) |
| `runtime = 'edge'` (the Edge Runtime) | Remove the `runtime` export; Node.js is the default |
| `skipMiddlewareUrlNormalize` and the `experimental.middleware*` flags | `skipProxyUrlNormalize`, `experimental.proxyPrefetch`, `proxyClientMaxBodySize` and `externalProxyRewritesResolve` |

Other changes in 16: parallel-route slots need a `default.tsx` (§5), and `next/image` has new defaults (§10). Next no longer
overrides `scroll-behavior: smooth` during navigation; put `data-scroll-behavior="smooth"` on `<html>` to get that back.
`sass-loader` is now v16.

## 4. Async Request APIs & route props (CHANGED IN 16)
Source: `01-app/02-guides/upgrading/version-16.md`, `01-app/03-api-reference/03-file-conventions/{page,layout,route,dynamic-routes}.md`, `01-app/03-api-reference/04-functions/{cookies,headers,draft-mode}.md`

```tsx
// app/blog/[slug]/page.tsx: PageProps, LayoutProps and RouteContext are global types, no import needed
import { cookies, draftMode, headers } from 'next/headers'

export default async function Page(props: PageProps<'/blog/[slug]'>) {
  const { slug } = await props.params
  const query = await props.searchParams // plain object, not URLSearchParams
  const theme = (await cookies()).get('theme') // { name, value } | undefined
  const userAgent = (await headers()).get('user-agent')
  const { isEnabled } = await draftMode()
  return <h1>Blog Post: {slug}</h1>
}
```

Pitfalls
- A Client Component page can't be `async`, so unwrap the promises with React `use()`: `'use client'`, then `const { slug } = use(params)`. A Client Component can also call `useParams()`.
- The helper types are generated by `next dev`, `next build` or `npx next typegen`, into `.next/types` or `.next/dev/types`. A fresh checkout has none until one of those runs.
- `params` types depend on the segment: `[slug]` gives `string`, `[...slug]` gives `string[]`, and `[[...slug]]` gives `slug?: string[]`. To narrow to a known set, use an assertion function that calls `notFound()`.
- `searchParams` values are `string | string[] | undefined`, and only pages receive them. Layouts never see `searchParams` or the pathname, because they don't re-render on navigation; read those with `useSearchParams` or `usePathname` in a Client Component.
- Call `cookies().set()` and `.delete()` only in Server Functions or Route Handlers, never during Server Component render, because HTTP can't set cookies once streaming has started. `path` (default `'/'`) is the only option with a default. `headers()` is read-only; to send headers, return a new `Response`.
- Call `draftMode().enable()` and `.disable()` in a Route Handler, and link to it with `<Link prefetch={false}>`. `isEnabled` can be read inside `'use cache'`; `cookies()` and `headers()` can't.
- `page.md`, `layout.md`, `cookies.md`, `headers.md` and `draft-mode.md` still say synchronous access "works in 15, will be deprecated". That wording is left over from v15; `version-16.md` is authoritative, and synchronous access is removed.
- Calling `cookies()` or `headers()`, or reading `searchParams`, makes the route dynamic in the previous model. Under Cache Components, those reads must sit inside `<Suspense>` (§7).

## 5. Layouts, pages, special files
Source: `01-app/03-api-reference/03-file-conventions/{layout,page,not-found,error}.md`, `01-app/02-guides/upgrading/version-16.md`

- The root layout must render `<html>` and `<body>`. Don't hand-write `<title>` or `<meta>` there; use the Metadata API (§16). Moving between two root layouts (for example in separate route groups) is a full page load.
- `LayoutProps<'/dashboard'>` types both `params` and named parallel slots such as `props.analytics`.
- **CHANGED IN 16:** every parallel-route slot needs an explicit `default.tsx`, or the build fails:

```tsx
// app/@modal/default.tsx
export default function Default() {
  return null // or call notFound() from 'next/navigation'
}
```

- **`not-found.tsx`** takes no props and renders when `notFound()` is thrown. The root `app/not-found.tsx` also handles unmatched URLs and may export `metadata`. The status is 404 only if streaming hasn't started, and 200 otherwise; in both cases Next injects a `noindex` meta tag.
- **`global-not-found.tsx`** is experimental (`experimental: { globalNotFound: true }`). Use it when you have several root layouts or a dynamic root segment. It must return a **full** `<html><body>` document and import its own global CSS and fonts.
- **`error.tsx`** must be a Client Component. **CHANGED IN 16 (16.3):** its props are `{ error: unknown; retry: () => void }`. `retry()` re-fetches and re-renders the segment, while `reset()` still exists but only clears the error state. Narrow `error` with `instanceof Error` before reading `message` or `digest`; in production, Server Component errors carry only a generic message plus `digest`.

```tsx
// app/global-error.tsx: replaces the root layout while it is active
'use client' // Error boundaries must be Client Components

export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    // global-error must include html and body tags
    <html>
      <body>
        <h2>Something went wrong!</h2>
        <button onClick={() => retry()}>Try again</button>
      </body>
    </html>
  )
}
```

Pitfalls
- `error.tsx` doesn't catch errors from the `layout.tsx` or `template.tsx` in its own segment. Errors in the root layout need `global-error.tsx`.
- `global-error.tsx` can't export `metadata`, so use React's `<title>`. It also doesn't get your global styles or theme class, so apply them inside the file. For component-level boundaries, use `catchError` (`04-functions/catchError.md`).

## 6. Proxy (formerly Middleware), CHANGED IN 16
Source: `01-app/01-getting-started/16-proxy.md`, `01-app/03-api-reference/03-file-conventions/proxy.md`, `01-app/02-guides/upgrading/{version-16,codemods}.md`

- Put `proxy.ts` in the project root or in `src/`, at the same level as `app/`. Only one is allowed per project, so split the logic into modules it imports. If `pageExtensions` adds a suffix, name the file `proxy.page.ts`.
- Export exactly one function, either as the named export `proxy` or as `export default function proxy`. It receives `(request: NextRequest, event: NextFetchEvent)`, or you can type it as `NextProxy`. The docs recommend naming it `proxy` even with a default export.
- `export const config = { matcher }` is optional. The function can return `NextResponse.next()`, `.redirect()`, `.rewrite()` or `.json()`, a plain `Response`, or nothing.
- To migrate, run `npx @next/codemod@canary middleware-to-proxy .`. It renames the file, the export, and the `*Middleware*` config flags (§3).

```ts
// proxy.ts
import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'

export function proxy(request: NextRequest) {
  // To pass a value to the app, set it on the *request* headers
  const requestHeaders = new Headers(request.headers)
  requestHeaders.set('x-hello-from-proxy1', 'hello')
  const response = NextResponse.next({ request: { headers: requestHeaders } })
  response.headers.set('x-hello-from-proxy2', 'hello') // response header seen by the client
  return response
}

export const config = {
  matcher: [
    // everything except API routes, static files, the image optimizer and metadata files
    '/((?!api|_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt).*)',
  ],
}
```

Pitfalls
- **The runtime is Node.js and can't be changed**; exporting `runtime` throws. `proxy` doesn't support Edge. If you really need Edge, keep the deprecated `middleware.ts` rather than renaming Edge middleware to `proxy`.
- Without a `matcher`, Proxy runs on **every** request, including `_next/static`, `_next/image` and files in `public/`, so an auth redirect can block CSS, JS and images. Matcher values must be static constants. Each `source` must start with `/`, and patterns are anchored at the start. `_next/data` is still matched even if you exclude it.
- A matcher entry can also be an object, `{ source, locale?, has?, missing? }`, where `has` and `missing` match on `header`, `query` or `cookie`.
- `NextResponse.next({ headers })` exposes the headers to the **client**; pass them upstream with `{ request: { headers } }`. Avoid large headers, which can cause a 431 error.
- Server Functions are POSTs to the page's own route, so a matcher that skips a path also skips its Server Actions. Always check auth inside each action. Proxy is for optimistic checks, not full session handling, authorization or slow data fetching. The `fetch` options `cache`, `next.revalidate` and `next.tags` have no effect inside Proxy.
- Order: `headers` in `next.config` → `redirects` → Proxy → `beforeFiles` rewrites → filesystem (`public/`, `_next/static`, `app/`) → `afterFiles` rewrites → dynamic routes → `fallback` rewrites.
- On RSC requests, Flight headers (`rsc`, `next-router-state-tree`, `next-router-prefetch`) are stripped from `request.headers`. `NextResponse.rewrite()` forwards them for you; a custom `fetch`-based rewrite has to forward them itself.
- Proxy doesn't work with `output: 'export'`. Unit-test matchers with `unstable_doesProxyMatch` from `next/experimental/testing/server`. Simple static redirects belong in `redirects` in `next.config`.

## 7. Cache Components & caching APIs
Source: `01-app/03-api-reference/05-config/01-next-config-js/{cacheComponents,partialPrefetching}.md`, `01-app/01-getting-started/08-caching.md`, `01-app/02-guides/migrating-to-cache-components.md`, `01-app/03-api-reference/04-functions/revalidateTag.md`

**The default is off: the option is unset unless you add it.** `create-next-app`'s recommended defaults turn it on.
**CHANGED IN 16:** `cacheComponents` is a stable top-level option. It replaces `experimental.dynamicIO`, `experimental.useCache` and `experimental.ppr`.

```ts
// next.config.ts
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true, // CHANGED IN 16 (16.3): set it explicitly. Unset logs a warning; true without cacheComponents throws.
}

export default nextConfig
```

What enabling it changes:
- **Data fetching is dynamic by default.** You opt in to caching with `'use cache'` plus `cacheLife()`, and optionally `cacheTag()`, on a function, component or page. Arguments and captured variables become the cache key, and they must be serializable.
- **Every route must produce a static shell (PPR is the default).** Uncached data, `cookies()`, `headers()`, `searchParams`, `params` that aren't known at build time, or `connection()` accessed **outside `<Suspense>`** raise a blocking-route error in the dev overlay and the build. Wrap the access in `<Suspense fallback>`, cache it with `'use cache'`, or opt the segment out with `export const instant = false`.
- **Random and time values need explicit handling.** `Math.random()`, `Date.now()`, `new Date()` and `crypto.randomUUID()` must come after `await connection()` (inside Suspense) or live inside `'use cache'`. `instant = false` does **not** silence these errors.
- **Some segment configs now fail.** Exporting `dynamic`, `revalidate` or `fetchCache` is an **error**, exporting `dynamicParams` fails the build, and any `runtime` export is unsupported, even `'nodejs'`.
- **`generateStaticParams` must return at least one param**; returning `[]` is an error. Params that aren't listed render on request, so use `notFound()` where you would have used `dynamicParams = false`.
- `GET` Route Handlers (§8) and `generateMetadata` (§16) follow the same rules. A nonce-based CSP is incompatible with PPR (§11).
- **Client navigation keeps previous routes mounted** in `<Activity mode="hidden">`, so `useState`, form inputs and open dropdowns or dialogs are still there when the user navigates back.

```tsx
import { Suspense } from 'react'
import { cookies } from 'next/headers'
import { cacheLife, cacheTag } from 'next/cache'

export default function BlogPage() {
  return (
    <>
      <BlogPosts /> {/* cached, so it is part of the static shell */}
      <Suspense fallback={<p>Loading your preferences...</p>}>
        <UserPreferences /> {/* runtime data, streamed at request time */}
      </Suspense>
    </>
  )
}

async function BlogPosts() {
  'use cache'
  cacheLife('hours')
  cacheTag('posts')
  const posts: { id: string; title: string }[] = await (await fetch('https://api.vercel.app/blog')).json()
  return <ul>{posts.map((p) => <li key={p.id}>{p.title}</li>)}</ul>
}

async function UserPreferences() {
  const theme = (await cookies()).get('theme')?.value || 'light'
  return <p>Your theme: {theme}</p>
}
```

Pitfalls
- Don't `await params` at the top of a layout. Pass the promise down and resolve it inside `<Suspense>`, for example `{params.then(({ slug }) => <SlugHeading slug={slug} />)}`, so the rest of the layout stays in the shell.
- `'use cache'` can't go directly in a Route Handler body; call a cached helper instead. Read files that don't depend on the request (fonts, config) at module scope, because an awaited read inside a component counts as uncached data.
- By default, `'use cache'` stores results in memory, separately on each instance. Use `'use cache: remote'` with `cacheHandlers` for a shared, durable cache, and `'use cache: private'` for results that depend on runtime data. No entry survives a deploy, because the build ID is part of the key.
- To adopt gradually, run `npx @next/codemod@canary cache-components-instant-false ./app`. It adds `instant = false` everywhere; then remove it route by route.

**CHANGED IN 16: caching APIs** (these apply with or without Cache Components)
- `revalidateTag(tag, profile)` now needs a second argument. Use `revalidateTag('posts', 'max')` for stale-while-revalidate (recommended), any other `cacheLife` profile, or `{ expire: 0 }` to expire immediately, for example from a webhook. The one-argument form is deprecated and is a TypeScript error.
- `updateTag(tag)` works only in Server Actions. It expires **and** refreshes the data in the same request, so users read their own writes.
- `refresh()` from `next/cache` (Server Actions only) re-fetches the current route's RSC payload without invalidating any cache. `cacheLife` and `cacheTag` are stable; import them without the `unstable_` prefix.

## 8. Route Handlers
Source: `01-app/01-getting-started/15-route-handlers.md`, `01-app/03-api-reference/03-file-conventions/route.md`

```ts
// app/api/users/[id]/route.ts
import type { NextRequest } from 'next/server'

export async function GET(request: NextRequest, ctx: RouteContext<'/api/users/[id]'>) {
  const { id } = await ctx.params // a Promise, like page params
  const q = request.nextUrl.searchParams.get('q')
  return Response.json({ id, q })
}

export async function POST(request: Request) {
  const formData = await request.formData() // or request.json() / request.text()
  return Response.json({ name: formData.get('name') }, { status: 201 })
}
```

- Supported methods are `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD` and `OPTIONS`. Anything else gets a 405, and `OPTIONS` is implemented for you with an `Allow` header. A `route.ts` owns every method for its path and **can't** sit in the same segment as a `page.tsx`.
- **Caching in the previous model:** handlers aren't cached. Opt a `GET` in with `export const dynamic = 'force-static'` or `export const revalidate = 60`. Other methods are never cached.
- **Caching under Cache Components:** a `GET` is prerendered unless it reads `request.url`, `request.headers`, `request.cookies` or the body, calls `cookies()`, `headers()` or `connection()`, touches the network, a database or async fs, or calls `Math.random()`. To cache data, call a `'use cache'` helper; the directive can't go on `GET` itself. Exporting `dynamic` or `revalidate` is an error.
- `cookies()` and `headers()` from `next/headers` work here, including `cookies().set()`. To set response headers, return `new Response(body, { headers })`. `redirect()` from `next/navigation` also works.
- Don't fetch your own Route Handlers from Server Components, because it adds an extra request; call the underlying logic directly. For webhooks, read the body with `await request.text()`; no `bodyParser` config is needed. To stream, return `new Response(readableStream)`.
- Metadata routes (`sitemap.ts`, `robots.ts`, `opengraph-image.tsx`, `icon.tsx`) are special Route Handlers and are static by default (§17, §18).

## 9. Server Actions & forms
Source: `01-app/02-guides/forms.md`, `01-app/02-guides/server-actions.md`, `01-app/03-api-reference/05-config/01-next-config-js/serverActions.md`

```ts
// app/actions.ts
'use server'

import { z } from 'zod'
import { revalidatePath } from 'next/cache'
import { auth } from '@/lib/auth' // your own auth helper

const schema = z.object({ email: z.string() })

export async function createUser(prevState: { message: string }, formData: FormData) {
  const session = await auth() // always authenticate and authorize inside the action
  if (!session?.user) throw new Error('Unauthorized')
  const parsed = schema.safeParse({ email: formData.get('email') })
  if (!parsed.success) return { message: 'Invalid email' }
  // ...mutate
  revalidatePath('/users') // revalidate *before* any redirect()
  return { message: 'Created' }
}
```

```tsx
// app/ui/signup.tsx
'use client'
import { useActionState } from 'react'
import { createUser } from '@/app/actions'

export function Signup() {
  const [state, formAction, pending] = useActionState(createUser, { message: '' })
  return (
    <form action={formAction}>
      <input type="email" name="email" required />
      <p aria-live="polite">{state.message}</p>
      <button disabled={pending}>Sign up</button>
    </form>
  )
}
```

Pitfalls
- **Every action is a public POST endpoint.** Inside each one, authenticate, check the user owns the data, validate the input, and shape the return value, because it is serialized to the client. Have the client send IDs only, and re-read the rows on the server.
- With `useActionState`, the action's signature becomes `(prevState, formData)`. Pass extra arguments with `action.bind(null, id)`; hidden inputs work too, but their values show up in the HTML. `Object.fromEntries(formData)` also includes `$ACTION_*` keys.
- The client dispatches actions **one at a time**, so `Promise.all` over several actions doesn't run them in parallel.
- The response includes the re-rendered page when an action calls `updateTag`, `revalidatePath` or `refresh`, sets or deletes a cookie, or calls `redirect`. It does **not** after `revalidateTag(tag, 'max')`. `redirect()` throws, so nothing after it runs.
- The body limit is 1 MB, and there is a CSRF check of Origin against Host. Configure both under `experimental.serverActions`, for example `bodySizeLimit: '2mb'` and `allowedOrigins: ['my-proxy.com', '*.my-proxy.com']`.
- With several instances or self-hosting, set the same `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` (base64, 16, 24 or 32 bytes) at build time. Each deploy rotates action IDs, so clients still on the old build get "Failed to find Server Action".
- Call `useFormStatus` (from `react-dom`) in a component rendered inside the `<form>`.

## 10. next.config essentials & security headers
Source: `01-app/03-api-reference/05-config/01-next-config-js/{headers,poweredByHeader,serverExternalPackages,output,typedRoutes}.md`, `01-app/02-guides/upgrading/version-16.md` (images)

```ts
// next.config.ts
import type { NextConfig } from 'next'

const securityHeaders = [
  { key: 'X-DNS-Prefetch-Control', value: 'on' },
  { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains; preload' },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' }, // superseded by CSP frame-ancestors
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=(), browsing-topics=()' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'origin-when-cross-origin' },
]

const nextConfig: NextConfig = {
  poweredByHeader: false, // x-powered-by is sent unless you turn it off
  typedRoutes: true, // stable at the top level, not experimental.typedRoutes
  serverExternalPackages: ['@acme/ui'], // load with native require instead of bundling
  // output: 'standalone',
  async headers() {
    return [{ source: '/(.*)', headers: securityHeaders }]
  },
}

export default nextConfig
```

**`headers()`**
- Returns an array of `{ source, headers: { key, value }[], has?, missing?, basePath?: false, locale?: false }`. It can be sync or async. Headers are checked **before** the filesystem, so they also cover pages and `public/`. If two entries set the same key on a path, the **last** one wins.
- `/blog/:slug` doesn't match nested paths, while `:slug*` matches zero or more segments. A regex looks like `'/blog/:post(\\d{1,})'`; escape `( ) { } : * + ?` with `\\` when you mean them literally. Matched params can be used in keys and values (`':slug'`).
- `has` and `missing` match on `header`, `cookie`, `host` or `query`, and a named group `(?<name>...)` becomes `:name`. `basePath` is added to `source` unless the entry sets `basePath: false`. You can't override `Cache-Control` on hashed immutable assets (`public, max-age=31536000, immutable`).

**Other options**
- **`serverExternalPackages`** keeps Node-specific dependencies out of the Server Component bundle. The built-in list already includes `sharp`, `pg`, `@prisma/client`, `prisma`, `better-sqlite3`, `mongodb`, `pino`, `playwright`, `puppeteer`, `shiki` and `typescript`.
- **`output: 'standalone'`** produces `.next/standalone` plus a `server.js`. Start it with `node .next/standalone/server.js`, which honours `PORT` and `HOSTNAME`. `public/` and `.next/static` are **not** copied, so copy them into `standalone/public` and `standalone/.next/static` yourself (the docs use POSIX `cp -r`).
- In a monorepo, tracing starts at the app directory, so set `outputFileTracingRoot` to the repo root to include workspace files. In `outputFileTracingIncludes` and `outputFileTracingExcludes`, keys are route globs and values are file globs relative to the project root. On Windows the symlinks need Developer Mode or admin rights, and the junction fallback uses absolute paths, so that output can't be moved.
- **`typedRoutes`** works only with TypeScript. It validates literal `href` values for `<Link>` and for `router.push`, `replace` and `prefetch`. Cast non-literal strings `as Route` (`import type { Route } from 'next'`), and type wrapper components with `Route<T>`.

**CHANGED IN 16: `next/image` defaults**
- A local `src` with a query string now needs `images.localPatterns: [{ pathname: '/assets/**', search: '?v=1' }]`.
- `minimumCacheTTL` went from 60 seconds to 4 hours (14400), and `16` was removed from `imageSizes`. `qualities` now defaults to `[75]`; other `quality` props round to the nearest allowed value, and an unsupported `q` on `/_next/image` returns 400.
- Upstream images on local IPs are blocked unless `images.dangerouslyAllowLocalIP: true`, which carries SSRF risk. `maximumRedirects` now defaults to 3.

## 11. Content Security Policy
Source: `01-app/02-guides/content-security-policy.md`

Choose one of the two models:

| | Static CSP (`headers()` in `next.config`) | Nonce CSP (`proxy.ts`) |
| --- | --- | --- |
| Scripts and styles | Need `'unsafe-inline'` | Use `'nonce-…' 'strict-dynamic'` |
| Rendering | Static pages, ISR, PPR and CDN caching all keep working | **Every page must render dynamically**, which turns off static optimization, ISR and CDN caching. **PPR is incompatible, and with it Cache Components shells.** |
| Alternative | Experimental SRI: `experimental.sri: { algorithm: 'sha256' }`. It uses hashes, keeps static generation, and works only in the App Router. | none |

```ts
// next.config.ts: static CSP, no nonce (directives condensed from the doc)
import type { NextConfig } from 'next'

const isDev = process.env.NODE_ENV === 'development'
const cspHeader = `
    default-src 'self'; script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ''};
    style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self'; object-src 'none';
    base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests;
`

const nextConfig: NextConfig = {
  async headers() {
    return [
      { source: '/(.*)', headers: [{ key: 'Content-Security-Policy', value: cspHeader.replace(/\n/g, '') }] },
    ]
  },
}

export default nextConfig
```

```ts
// proxy.ts: nonce CSP
import { NextResponse, type NextRequest } from 'next/server'

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString('base64')
  const isDev = process.env.NODE_ENV === 'development'
  const csp = `
    default-src 'self';
    script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ''};
    style-src 'self' 'nonce-${nonce}';
    img-src 'self' blob: data:; font-src 'self'; object-src 'none';
    base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests;
`.replace(/\s{2,}/g, ' ').trim()

  const requestHeaders = new Headers(request.headers)
  requestHeaders.set('x-nonce', nonce)
  requestHeaders.set('Content-Security-Policy', csp) // Next reads the nonce from the *request* CSP header
  const response = NextResponse.next({ request: { headers: requestHeaders } })
  response.headers.set('Content-Security-Policy', csp)
  return response
}

export const config = {
  matcher: [
    {
      source: '/((?!api|_next/static|_next/image|favicon.ico).*)',
      missing: [{ type: 'header', key: 'next-router-prefetch' }, { type: 'header', key: 'purpose', value: 'prefetch' }],
    },
  ],
}
```

Pitfalls
- A project can have only one `proxy.ts`, so merge this CSP proxy with the §6 example into a single file and combine their matchers.
- During SSR, Next parses `'nonce-{value}'` out of the request's CSP header and applies it to framework scripts, page bundles, the inline styles and scripts it generates, and `<Script nonce>`. To use the nonce yourself, read `(await headers()).get('x-nonce')`, for example for `@next/third-parties` `<GoogleTagManager nonce={nonce} />`.
- A nonce page that isn't rendered dynamically still builds, but fails at runtime. Force dynamic rendering with `await connection()` from `next/server`.
- Development needs `'unsafe-eval'` for React's debugging; production doesn't. The doc's dev variant also uses `'unsafe-inline'` for `style-src`.
- WebAssembly needs `'wasm-unsafe-eval'`. Add any third-party origins to `script-src`, `connect-src` and `img-src`.

## 12. Fonts (`next/font`)
Source: `01-app/01-getting-started/13-fonts.md`, `01-app/03-api-reference/02-components/font.md`

- **`next/font/google`** downloads the CSS and font files **at build time** and self-hosts them with your static assets, so the browser sends no requests to Google. The build machine therefore needs network access to Google Fonts *(inference)*.
- **`next/font/local`** resolves `src` **relative to the file that calls `localFont`**, and the files can live anywhere (for example `app/fonts/`).
- Every loader call creates a separate font instance. Define each font once, for example in `app/fonts.ts`, and import the object wherever you need it.

```ts
// app/fonts.ts
import { Inter, Roboto_Mono } from 'next/font/google' // multi-word names use _
import localFont from 'next/font/local'

export const inter = Inter({ subsets: ['latin'], display: 'swap', variable: '--font-inter' })
export const robotoMono = Roboto_Mono({ subsets: ['latin'], display: 'swap', variable: '--font-roboto-mono' })
export const brand = localFont({
  src: [
    { path: './fonts/Brand-Regular.woff2', weight: '400', style: 'normal' },
    { path: './fonts/Brand-Bold.woff2', weight: '700', style: 'normal' },
  ],
  variable: '--font-brand',
})
```

```tsx
// app/layout.tsx
import './globals.css'
import { inter, robotoMono } from './fonts'

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${robotoMono.variable} antialiased`}>
      <body>{children}</body>
    </html>
  )
}
```

```css
/* app/globals.css (Tailwind v4) */
@import 'tailwindcss';

@theme inline {
  --font-sans: var(--font-inter);
  --font-mono: var(--font-roboto-mono);
}
```

Options & pitfalls
- **Weights.** Variable fonts need no `weight`, but static fonts **require** one, such as `'400'`. Google fonts that aren't variable also accept an array like `['400','700']`, and variable local fonts accept a range like `'100 900'`.
- **Google-only options.** Omitting `subsets` while `preload` is `true` (the default) gives a warning. `axes` adds extra variable axes, for example `['slnt']`.
- **Defaults.** `display` is `'swap'`, and `preload` is `true` for every file in the call. `fallback` takes a list such as `['system-ui', 'arial']`. `adjustFontFallback` defaults to `true` for Google fonts and `'Arial'` for local ones.
- **Returned object.** It has `.className`, `.style` (with `.style.fontFamily`), and `.variable` when you set `variable`. Put `.variable` on `<html>` or `<body>` and use `var(--font-…)` in CSS.
- **Preload scope.** A font used in a page is preloaded on that route, one used in a layout on that layout's routes, and one used in the root layout everywhere.
- `declarations` (local fonts only) customizes the generated `@font-face`. If you set `font-family` there, it must match the name of the exported constant.
- `global-not-found.tsx` and `global-error.tsx` bypass the root layout, so import fonts and CSS again in those files.
- The CSS-variable example in `font.md` uses `import styles from './global.css'`. For global CSS, use a side-effect import instead: `import './globals.css'`.

## 13. CSS & Tailwind CSS v4
Source: `01-app/01-getting-started/11-css.md`, `01-app/03-api-reference/05-config/01-next-config-js/turbopack.md`

```js
// postcss.config.mjs   (pnpm add -D tailwindcss @tailwindcss/postcss)
export default {
  plugins: {
    '@tailwindcss/postcss': {},
  },
}
```

- `app/globals.css` starts with `@import 'tailwindcss';` and is imported once, in the root layout, with `import './globals.css'`. The v4 setup in the docs has no `tailwind.config.js`; theme tokens go in CSS with `@theme`. A JS config appears only in the legacy Tailwind v3 guide.
- Global CSS can be imported anywhere in `app/`, but stylesheets **aren't removed when you navigate**. Keep global CSS for truly global rules, and style components with Tailwind or `*.module.css`.
- CSS loads in import order. Turn off import auto-sorting (for example ESLint `sort-imports`) for CSS imports, and check the final order with `next build`, since dev can differ. `cssChunking` controls how CSS is split into chunks.
- CSS from packages, such as `import 'bootstrap/dist/css/bootstrap.css'`, can be imported anywhere in `app/`, and React 19's `<link rel="stylesheet">` works too. Turbopack handles CSS and PostCSS itself, so there's no `css-loader` or `postcss-loader` to configure.

## 14. ESLint (flat config), CHANGED IN 16
Source: `01-app/03-api-reference/05-config/03-eslint.md`, `01-app/02-guides/upgrading/{version-16,codemods}.md`

```js
// eslint.config.mjs   (pnpm add -D eslint eslint-config-next)
import { defineConfig, globalIgnores } from 'eslint/config'
import nextVitals from 'eslint-config-next/core-web-vitals'
import nextTs from 'eslint-config-next/typescript'

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      // project overrides, e.g. '@next/next/no-page-custom-font': 'off'
    },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    '.next/**',
    'out/**',
    'build/**',
    'next-env.d.ts',
  ]),
])

export default eslintConfig
```

Run it with `pnpm exec eslint .` (script: `"lint": "eslint ."`). To add Prettier, `import prettier from 'eslint-config-prettier/flat'` and add `prettier` after `...nextVitals`.

- `eslint-config-next` is the base config, with Next, React and Hooks rules. `/core-web-vitals` adds Core Web Vitals rules raised to errors and is the recommended one. `/typescript` adds the typescript-eslint recommended rules and is used alongside one of the others.
- `next lint` and the `eslint` key in `next.config` are gone, and **`next build` no longer lints**, so run lint explicitly in CI. `globalIgnores([...])` replaces the package's default ignores, so keep the four defaults when you add your own.
- If you already have conflicting plugin setups (airbnb, or separate `react`, `react-hooks`, `jsx-a11y` or `import` plugins), use `@next/eslint-plugin-next` directly: `{ plugins: { '@next/next': nextPlugin }, rules: { ...nextPlugin.configs.recommended.rules } }`.
- If you use the plugin from a config at the monorepo root, set `settings: { next: { rootDir: 'apps/web/' } }`. The value can be a path, a glob or an array.
- ESLint 10 needs `eslint-config-next@16.4.0+`, whose React version detection works, so remove any `settings.react.version` workaround. It also needs Node `^20.19.0 || ^22.13.0 || >=24`. Some bundled plugins don't list ESLint 10 as a peer yet, so pnpm prints peer warnings, or fails if strict peer dependencies are on.
- The `next-lint-to-eslint-cli` codemod generates an older `FlatCompat` config. Prefer the native config shown above.

## 15. TypeScript
Source: `01-app/03-api-reference/05-config/02-typescript.md`, `01-app/03-api-reference/06-cli/next.md`

- **`next.config.ts`** is typed with `NextConfig`. It resolves as CommonJS unless Node's native TypeScript resolver is active (`process.features.typescript`): that is on by default from Node 22.18, while 22.10 to 22.17 need `NODE_OPTIONS=--experimental-transform-types`. The resolver allows ESM, top-level `await` and `import()`. In a `"type": "module"` package, write ESM directly; CommonJS packages should use `next.config.mts`.
- **IDE plugin.** Add `"plugins": [{ "name": "next" }]` to `tsconfig.json` and choose "Use Workspace Version" in VS Code. The plugin checks segment config values, `'use client'` placement and client-only hooks.
- **`next-env.d.ts`** is generated by `next dev`, `next build` and `next typegen`. Add it to `.gitignore`, never edit it, and keep it in `include`. Put your own global types in a separate `.d.ts` file.
- **Generated route types.** `PageProps`, `LayoutProps`, `RouteContext` and typed links are written to `.next/types` (production) or `.next/dev/types` (dev). If the project wasn't created by `create-next-app`, add `.next/types/**/*.ts` to `include`.
- **CI without a build:** `next typegen && tsc --noEmit`, or `next typegen ./apps/web` in a monorepo. `typegen` loads `next.config` in the production phase, so any env vars the config needs must be set.
- **Type checking in `next build`.** The build fails on type errors. It runs `tsc` over **every** file `tsconfig.json` includes, tests too, and prints raw `tsc` output. `typescript.tsconfigPath: 'tsconfig.build.json'` selects a build-specific config (dev still watches only `tsconfig.json`). `typescript.ignoreBuildErrors: true` skips type checking, which is dangerous.
- `experimental.typedEnv: true` generates IntelliSense types for env vars. Async Server Components need TypeScript 5.1.3+ and `@types/react` 18.2.8+.

## 16. Metadata
Source: `01-app/01-getting-started/14-metadata-and-og-images.md`, `01-app/03-api-reference/04-functions/generate-metadata.md`

```tsx
// app/layout.tsx
import type { Metadata } from 'next'

export const metadata: Metadata = {
  metadataBase: new URL('https://acme.com'), // lets URL fields be relative
  title: { template: '%s | Acme', default: 'Acme' }, // default is required when you use template
  description: '...',
  alternates: { canonical: '/' },
}
```

```tsx
// app/blog/[slug]/page.tsx
import type { Metadata, ResolvingMetadata } from 'next'
import { getPost } from '@/app/lib/data' // wrap it in React cache() so the page and metadata share one query

export async function generateMetadata(
  { params }: PageProps<'/blog/[slug]'>,
  parent: ResolvingMetadata
): Promise<Metadata> {
  const { slug } = await params
  const post = await getPost(slug)
  const previousImages = (await parent).openGraph?.images || []
  return { title: post.title, openGraph: { images: ['/some-specific-page-image.jpg', ...previousImages] } }
}
```

Pitfalls
- Metadata exports work only in Server Components, and a segment can export `metadata` **or** `generateMetadata`, not both. If a page needs `'use client'`, move the interactive part into a child component.
- `title.template` applies only to **child** segments, not to the page in the layout's own segment. `title.absolute` ignores templates from parents.
- Merging is **shallow**: a child's `openGraph` replaces the parent's entire `openGraph` object. Share common fields through a constant you spread in.
- A relative URL field without `metadataBase` is a build error. If `generateMetadata` uses `'use cache'`, return `metadataBase` as a string, because `URL` isn't serializable.
- File-based metadata (`opengraph-image`, `icon` and so on) takes priority over `metadata` and `generateMetadata`. `viewport`, `themeColor` and `colorScheme` inside `metadata` are deprecated; use `export const viewport` or `generateViewport`.
- On dynamic pages, metadata streams into `<body>`. HTML-limited bots such as `facebookexternalhit` get it in `<head>` instead, with rendering blocked until it resolves. `htmlLimitedBots: /.*/` turns streaming off, and prerendered pages never stream.
- **Under Cache Components,** if `generateMetadata` reads runtime data or makes an uncached fetch while the rest of the page is static, you get an error. Either add `'use cache'` inside `generateMetadata`, or render a `<Suspense>`-wrapped component that calls `await connection()` to mark the page as intentionally dynamic.
- `fetch` inside `generateMetadata` is memoized across layouts, pages and `generateStaticParams`; for database calls, use React `cache()`. `redirect()` and `notFound()` work inside it.
- For tags the Metadata API doesn't support (`<meta http-equiv>`, `<base>`, `<noscript>`), use response headers or render them directly. For preload hints, call `ReactDOM.preload`, `preconnect` or `prefetchDNS` from a Client Component.

## 17. OG / Twitter images, icons, `ImageResponse`
Source: `01-app/03-api-reference/03-file-conventions/01-metadata/{opengraph-image,app-icons}.md`, `01-app/03-api-reference/04-functions/image-response.md`, `01-app/02-guides/upgrading/version-16.md`

```tsx
// app/blog/[slug]/opengraph-image.tsx  (twitter-image.tsx works the same way)
import { ImageResponse } from 'next/og'
import { readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { getPost } from '@/app/lib/data'

export const alt = 'Acme blog post'
export const size = { width: 1200, height: 630 }
export const contentType = 'image/png'

// Assets that don't depend on the request: read once at module scope, with paths relative to the project root
const interSemiBold = await readFile(join(process.cwd(), 'assets/Inter-SemiBold.ttf'))

export default async function Image({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params // CHANGED IN 16: params is a Promise
  const post = await getPost(slug)
  return new ImageResponse(
    (
      <div style={{ fontSize: 128, background: 'white', width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        {post.title}
      </div>
    ),
    { ...size, fonts: [{ name: 'Inter', data: interSemiBold, style: 'normal', weight: 400 }] }
  )
}
```

The signature is `new ImageResponse(element, { width = 1200, height = 630, emoji = 'twemoji', fonts, debug, status, statusText, headers })`, imported from `next/og`.

- **Runtime and rendering.** It runs on Node.js, the default; don't export `runtime`, because Edge is deprecated and Cache Components forbids the export. Satori and Resvg render to **PNG**, and only flexbox and a CSS subset work (`display: grid` doesn't). The bundle limit is 500 KB, counting JSX, fonts and images. Fonts must be **ttf, otf or woff**; woff2 isn't supported, and ttf or otf parse fastest.
- Generated images are special Route Handlers. They are **prerendered at build time and cached** unless they use Request-time APIs, uncached data or dynamic config, and they accept route segment config.
- `<img src>` accepts a `data:` URI (a `readFile` result encoded as base64) or an `ArrayBuffer`, which needs `// @ts-expect-error`.
- For several images from one file, export `generateImageMetadata({ params })`, whose `params` stays **synchronous**. The image function then receives `id: Promise<string>` (**CHANGED IN 16**).
- **Static files.** You can instead add `opengraph-image.(jpg|jpeg|png|gif)` or `twitter-image.*`, with an optional `opengraph-image.alt.txt`. A file over 8 MB (Open Graph) or 5 MB (Twitter) fails the build, and a file in a deeper segment overrides those above it.
- **Icons.** `favicon.ico` works only at the root of `app/`, while `icon.(ico|jpg|jpeg|png|svg)` and `apple-icon.(jpg|jpeg|png)` work in any segment; numbered files such as `icon1.png` sort lexically. A generated `icon.tsx` or `apple-icon.tsx` uses `ImageResponse` with a `size` such as 32×32, and may return a `Blob`, `ArrayBuffer`, `TypedArray`, `DataView`, `ReadableStream` or `Response`. You can't generate a favicon.

## 18. `sitemap.ts` & `robots.ts`
Source: `01-app/03-api-reference/03-file-conventions/01-metadata/{sitemap,robots}.md`, `01-app/02-guides/upgrading/version-16.md`, `01-app/01-getting-started/15-route-handlers.md`

```ts
// app/sitemap.ts serves /sitemap.xml
import type { MetadataRoute } from 'next'

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    {
      url: 'https://acme.com',
      lastModified: new Date(),
      changeFrequency: 'yearly',
      priority: 1,
      alternates: { languages: { es: 'https://acme.com/es' } },
      images: ['https://acme.com/image.jpg'],
    },
  ]
}
```

```ts
// app/robots.ts serves /robots.txt
import type { MetadataRoute } from 'next'

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      { userAgent: '*', allow: '/', disallow: '/private/' },
      { userAgent: ['Applebot', 'Bingbot'], disallow: ['/'] },
    ],
    sitemap: 'https://acme.com/sitemap.xml',
  }
}
```

```ts
// app/product/sitemap.ts serves /product/sitemap/0.xml, /product/sitemap/1.xml, …
import type { MetadataRoute } from 'next'

export async function generateSitemaps() {
  return [{ id: 0 }, { id: 1 }]
}

export default async function sitemap(props: { id: Promise<string> }): Promise<MetadataRoute.Sitemap> {
  const id = Number(await props.id) // CHANGED IN 16: Promise<string>; sitemap.md's `id * 50000` fails strict TS
  const start = id * 50000 // Google allows at most 50,000 URLs per sitemap
  return [{ url: `https://acme.com/product/${start}` }]
}
```

- Both are special Route Handlers and are **cached by default** unless they use Request-time APIs or dynamic config. Static `app/sitemap.xml` and `app/robots.txt` files also work. `robots` must sit at the root of `app/`, while a sitemap can also be nested in any segment.
- A sitemap entry has `url`, `lastModified?: string | Date`, `changeFrequency?` (from `always` to `never`), `priority?`, `alternates.languages`, `images?: string[]` and `videos?`.
- **Robots fields.** `rules` is an object or an array, and each array item needs a `userAgent`. Rules take `allow`, `disallow` and `crawlDelay`; `sitemap` is a `string | string[]`, and `host` is also available. **CHANGED IN 16 (16.3):** `other: { 'Request-Rate': '10/1m' }` adds non-standard directives, which pass through unchanged.
- Exclude `sitemap.xml` and `robots.txt` from Proxy matchers (§6).
- Under Cache Components, a non-deterministic value such as `new Date()` in a `GET` handler stops prerendering, so prefer real content dates for `lastModified` *(inference for metadata routes)*.

## 19. JSON-LD
Source: `01-app/02-guides/json-ld.md`

```tsx
// app/products/[id]/page.tsx
export default async function Page({ params }: PageProps<'/products/[id]'>) {
  const { id } = await params
  const product = await getProduct(id)
  const jsonLd = { '@context': 'https://schema.org', '@type': 'Product', name: product.name, image: product.image, description: product.description }
  return (
    <section>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />
    </section>
  )
}
```

- Render a native `<script type="application/ld+json">` in a layout or page. Don't use `next/script`; JSON-LD is data, not code.
- `JSON.stringify` doesn't sanitize anything, so always escape `<` as shown above, or use `serialize-javascript`. You can type the object with `schema-dts` (`WithContext<Product>`) and validate it with Google's Rich Results Test.

## 20. MDX with `@next/mdx`
Source: `01-app/02-guides/mdx.md`, `01-app/03-api-reference/03-file-conventions/mdx-components.md`

Install with `pnpm add @next/mdx @mdx-js/loader @mdx-js/react @types/mdx`.

```ts
// next.config.ts (remark and rehype are ESM-only, so use next.config.ts or .mjs, not a CommonJS .js)
import createMDX from '@next/mdx'
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  pageExtensions: ['js', 'jsx', 'md', 'mdx', 'ts', 'tsx'], // lets .md and .mdx files act as routes
}

const withMDX = createMDX({
  options: {
    // Turbopack: plugin *names as strings*, and options must be serializable
    remarkPlugins: ['remark-gfm', ['remark-toc', { heading: 'The Table' }]],
    rehypePlugins: ['rehype-slug', ['rehype-katex', { strict: true, throwOnError: true }]],
  },
})

export default withMDX(nextConfig)
```

```tsx
// mdx-components.tsx: REQUIRED for the App Router. Place it in the project root, at the same level as app/ (or in src/)
import type { MDXComponents } from 'mdx/types'
import Image, { type ImageProps } from 'next/image'

const components = {
  h1: ({ children }) => <h1 className="text-4xl font-bold">{children}</h1>,
  img: (props) => <Image sizes="100vw" style={{ width: '100%', height: 'auto' }} {...(props as ImageProps)} />,
} satisfies MDXComponents

export function useMDXComponents(): MDXComponents {
  return components
}
```

- The file must export exactly one function, `useMDXComponents()`, which takes no arguments. Without the file, `@next/mdx` doesn't work in the App Router.
- Use MDX as a route (`app/notes/page.mdx`, which can `export const metadata`), or import it (`import Welcome from '@/markdown/welcome.mdx'`, then `<Welcome components={overrides} />`). Local overrides merge over the global ones.
- Dynamic imports look like `const { default: Post } = await import(\`@/content/${slug}.mdx\`)`. Keep the `.mdx` extension in the import path and pair it with `generateStaticParams`. The doc's `export const dynamicParams = false` **fails the build under Cache Components**, so call `notFound()` instead.
- Only `.mdx` compiles by default; `createMDX({ extension: /\.(md|mdx)$/ })` is documented for webpack only. Under Turbopack, a plugin whose options can't be serialized (for example functions) can't be used yet.
- Frontmatter isn't supported by default. Put `export const metadata = {...}` inside the MDX file and import it with `import Post, { metadata } from '…mdx'`, or use remark-frontmatter or gray-matter.
- For styling, apply the `@tailwindcss/typography` `prose` classes in a shared `layout.tsx`. `experimental.mdxRs` (a Rust compiler) is experimental and not meant for production.

## 21. Environment variables
Source: `01-app/02-guides/environment-variables.md`, `01-app/02-guides/upgrading/version-16.md`

- Next looks up each variable in this order and stops at the first hit: `process.env`, `.env.$(NODE_ENV).local`, `.env.local` (skipped when `NODE_ENV=test`), `.env.$(NODE_ENV)`, then `.env`. The files belong in the project root, never in `src/`. `NODE_ENV` is one of `development`, `production` or `test`, and is set for you: `next dev` uses `development` and every other command uses `production`.
- Variables are server-only by default. `NEXT_PUBLIC_*` values are **inlined during `next build`** and frozen in the bundle, so one Docker image deployed to several environments keeps the build-time values. Dynamic lookups such as `process.env[name]`, or `const env = process.env; env.X`, aren't inlined.
- To read a server env var at request time, call `await connection()` (from `next/server`) first; otherwise prerendering may bake in the build-time value.
- In `.env` files, `$VAR` expands other variables and `\$` gives a literal dollar sign. Multiline values are allowed inside quotes.
- Outside Next, for example in an ORM config or Vitest setup, use `import { loadEnvConfig } from '@next/env'; loadEnvConfig(process.cwd())`.
- **CHANGED IN 16:** `serverRuntimeConfig`, `publicRuntimeConfig` and `getConfig()` are removed; use env vars instead. The taint API can stop secrets from reaching Client Components.

## 22. Instrumentation
Source: `01-app/02-guides/instrumentation.md`

```ts
// instrumentation.ts goes in the project root (or src/), NOT inside app/
export async function register() {
  // runs once per server instance and must finish before the server accepts requests
  if (process.env.NEXT_RUNTIME === 'nodejs') {
    await import('./instrumentation-node')
  }
}
```

- Import packages with side effects inside `register()`, not at the top of the file. If `pageExtensions` adds a suffix, rename the file to match. For OpenTelemetry, call `registerOTel('next-app')` from `@vercel/otel`.

## 23. Testing
Source: `01-app/02-guides/testing/vitest.md`, `01-app/02-guides/testing/playwright.md`

```ts
// vitest.config.mts  (pnpm add -D vitest @vitejs/plugin-react jsdom @testing-library/react @testing-library/dom vite-tsconfig-paths)
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tsconfigPaths from 'vite-tsconfig-paths'

export default defineConfig({
  plugins: [tsconfigPaths(), react()],
  test: { environment: 'jsdom' },
})
```

- **Vitest** can't render **async Server Components**. Unit-test synchronous components and utilities, and cover async pages with end-to-end tests. Vitest watches by default, so use `vitest run` in CI. Load `.env*` files with `loadEnvConfig` from `@next/env`.
- **Playwright.** Install with `pnpm create playwright`. Test against a production build (`next build && next start`), or let `webServer` start the app. Set `baseURL` so you can write `page.goto('/')`, and in CI run `npx playwright install-deps`.
- With Cache Components, `instant()` from `@next/playwright` checks what is visible right after a navigation (see `02-guides/instant-navigation.md`).

## 24. Self-hosting & production checklist
Source: `01-app/02-guides/self-hosting.md`, `01-app/02-guides/production-checklist.md`, `01-app/03-api-reference/06-cli/next.md`

- `next start` supports Image Optimization, Proxy, ISR, streaming, `after()` and Cache Components with no extra config. Put a reverse proxy such as nginx in front to handle slow clients, payload size limits and rate limiting.
- When streaming through nginx, turn off buffering, for example with an `X-Accel-Buffering: no` header on `source: '/:path*{/}?'`. Every load balancer and proxy in the path must pass chunked responses through; PPR shells depend on it.
- **The default cache** is in memory (50 MB) plus on disk, separately on each instance, and `revalidateTag` only affects the instance it runs on. With several instances or ephemeral disks, set `cacheHandler: require.resolve('./cache-handler.js')` and `cacheMaxMemorySize: 0`, backed by a shared store (Redis or S3) with a tag index. Configure `'use cache'` backends with `cacheHandlers`, and implement `refreshTags()` so tag invalidation reaches every instance.
- **Several instances** must serve the same build (use `generateBuildId` if you rebuild per stage) with the same `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`. Set `deploymentId` for version-skew protection; on a mismatch the client does a hard reload.
- Dynamic pages get `Cache-Control: private, no-cache, no-store, max-age=0, must-revalidate`, and fully static pages get `public`. For a graceful shutdown, send `SIGINT` or `SIGTERM` and allow a 10 to 30 second drain for in-flight requests and pending `after()` callbacks. On glibc-based Linux, sharp may need memory allocator tuning.
- `next build --debug` marks static routes `○` and dynamic routes `ƒ`. `--debug-prerender` helps with prerender errors; use it only while debugging and never deploy that build. **CHANGED IN 16:** the `size` and `First Load JS` columns are gone.
- **Before going to production:** use `<Link>`; add `app/global-error.tsx` and `app/global-not-found.tsx`; wrap Request-time APIs in `<Suspense>`; don't call Route Handlers from Server Components; keep data access in a server-only layer and check auth in every action; taint sensitive values; gitignore `.env*`; add a CSP; set up metadata, OG images, sitemap and robots; send Web Vitals with `useReportWebVitals`; run Lighthouse in an incognito window.

## 25. AI coding agents
Source: `01-app/02-guides/ai-agents.md`

- **CHANGED IN 16 (16.2):** the docs ship in `node_modules/next/dist/docs/`. **CHANGED IN 16 (16.3):** `next dev` writes and maintains a managed block in `AGENTS.md`, between `<!-- BEGIN:nextjs-agent-rules -->` and the matching `END` marker. Commit that block; the `agentRules` option configures it. In a monorepo, the `next` package may not be resolvable from the repo root.
- `next dev` records its PID, port and URL in `.next/dev/lock`, and starting a second `next dev` prints the running server's details instead. During dev, an MCP endpoint at `/_next/mcp` exposes routes, logs and `get_compilation_issues`, and browser console errors are forwarded to the terminal (`logging.browserToTerminal`).
- When Cache Components reports an error, it prints labelled fixes (`[stream]`, `[cache]`, `[block]`) in the overlay, the terminal and build logs.

## 26. Notes for this repo
Source: `apps/web/{package.json,next.config.ts,tsconfig.json,next-env.d.ts,eslint.config.mjs}`, compared against the docs cited above.
These are read-only observations about `apps/web`; nothing was changed.
- `next.config.ts` doesn't set `cacheComponents`, so the **previous caching model** applies: segment configs such as `revalidate` are valid, and Request-time APIs make a route dynamic.
- `transpilePackages: ['@trove/brand', '@trove/report-ui']` is redundant under Turbopack, which transpiles workspace packages automatically, but it does no harm.
- `package.json` sets `"type": "module"` and Node is v24, so `next.config.ts` loads as native ESM. Doc snippets that use `__dirname` or `require.resolve` (`outputFileTracingRoot`, `turbopack.root`, `cacheHandler`) need `import.meta.dirname` or `fileURLToPath(import.meta.url)` instead *(verify)*.
- The `typecheck` script is plain `tsc --noEmit`, but `next-env.d.ts` imports `.next/types/*.d.ts`. On a clean CI checkout, run `next typegen` first.
- `next build` type-checks everything `tsconfig.json` includes (`**/*.ts(x)`), which means tests and `vitest.config.ts` too.
- Turbopack's `root` resolves to the repo root through `pnpm-lock.yaml`. Next reads `.env*` from the Next project directory, `apps/web`, not from the repo root *(inference, verify)*.
- ESLint 10.14 with `eslint-config-next` 16.4.4 on Node 24 meets every ESLint 10 requirement, and the existing `eslint.config.mjs` already matches §14.
- On Windows, `output: 'standalone'` needs Developer Mode or admin rights for its symlinks, and the docs' `cp -r` commands are POSIX-only.
