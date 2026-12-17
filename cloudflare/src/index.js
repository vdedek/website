// Runs for every request that matches no static file (html_handling is "none",
// so every page is served at its .html URL, with no redirect).
// not_found_handling must stay "none": with "404-page", Cloudflare answers
// browser navigations itself and never calls this Worker, so "/" became a 404.
//   /en, /cz/, /cs -> 301 to that language's list of works
//   /some/dir/     -> /some/dir/index.html, if it exists
//   /en/work       -> 301 to /en/work.html, if that page exists
//   anything else  -> /404.html with status 404
const REDIRECTS = {
  "/en": "/en/work.html",
  "/cz": "/cz/work.html",
  "/cs": "/cz/work.html",
  "/en/welcome.html": "/", // old intro page, removed
  "/privacy": "/en/privacy.html", // Omnimail privacy policy (Google OAuth consent screen)
  "/soukromi": "/cz/privacy.html",
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const get = (path) => env.ASSETS.fetch(new Request(new URL(path + url.search, url.origin), request));

    const target = REDIRECTS[url.pathname.replace(/\/+$/, "")];
    if (target) return Response.redirect(url.origin + target, 301);

    if (url.pathname.endsWith("/")) {
      const res = await get(url.pathname + "index.html");
      if (res.ok) return res;
    } else if (!/\.[a-z0-9]+$/i.test(url.pathname)) {
      const res = await get(url.pathname + ".html");
      if (res.ok) return Response.redirect(url.origin + url.pathname + ".html" + url.search, 301);
    }
    const page = await env.ASSETS.fetch(new Request(new URL("/404.html", url.origin), request));
    return new Response(page.body, { status: 404, headers: page.headers });
  },
};
