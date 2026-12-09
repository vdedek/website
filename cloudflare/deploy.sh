#!/bin/sh
# Publishes the committed site (HEAD) to Cloudflare on viktordedek.com and www.
# Only the public files go out: index.html, 404.html, en, cz, assets, robots.txt, sitemap.xml.
set -e
cd "$(dirname "$0")/.."
rm -rf cloudflare/public && mkdir -p cloudflare/public
git archive HEAD index.html 404.html en cz assets robots.txt sitemap.xml | tar -x -C cloudflare/public
cd cloudflare && npx -y wrangler@latest deploy
