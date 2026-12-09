// Runs only for requests that match no static file (html_handling is "none",
// so every page is served at its .html URL, with no redirect).
//   /some/dir/    -> /some/dir/index.html, if it exists
//   /en/work      -> 301 to /en/work.html, if that page exists
//   anything else -> the 404 page
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const get = (path) => env.ASSETS.fetch(new Request(new URL(path + url.search, url.origin), request));

    if (url.pathname.endsWith("/")) {
      const res = await get(url.pathname + "index.html");
      if (res.ok) return res;
    } else if (!/\.[a-z0-9]+$/i.test(url.pathname)) {
      const res = await get(url.pathname + ".html");
      if (res.ok) return Response.redirect(url.origin + url.pathname + ".html" + url.search, 301);
    }
    return env.ASSETS.fetch(request);
  },
};
