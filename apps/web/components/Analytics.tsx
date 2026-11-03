import Script from "next/script";

// Loads the configured cookie-less analytics script, or nothing. No cookies, no PII.
export function Analytics() {
  const provider = process.env.NEXT_PUBLIC_ANALYTICS_PROVIDER;
  if (provider === "plausible") {
    const domain = process.env.NEXT_PUBLIC_ANALYTICS_PLAUSIBLE_DOMAIN;
    const src = process.env.NEXT_PUBLIC_ANALYTICS_PLAUSIBLE_SRC || "https://plausible.io/js/script.js";
    if (!domain) return null;
    return <Script src={src} data-domain={domain} strategy="afterInteractive" />;
  }
  if (provider === "posthog") {
    const key = process.env.NEXT_PUBLIC_ANALYTICS_POSTHOG_KEY;
    const host = process.env.NEXT_PUBLIC_ANALYTICS_POSTHOG_HOST || "https://us.i.posthog.com";
    if (!key) return null;
    return (
      <Script id="ph" strategy="afterInteractive">
        {`!function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}(p=t.createElement("script")).type="text/javascript",p.async=!0,p.src=s.api_host+"/static/array.js",(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",u.people=u.people||[],u.toString=function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e},u.people.toString=function(){return u.toString(1)+".people (stub)"},o="init capture".split(" "),n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);posthog.init('${key}',{api_host:'${host}',capture_pageview:true,persistence:'memory'});`}
      </Script>
    );
  }
  return null;
}
