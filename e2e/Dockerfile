# The page check runs in Playwright's own image, which brings the browsers. The image tag and the
# version of the playwright package in package.json must be the same version.
FROM mcr.microsoft.com/playwright:v1.65.1-noble

WORKDIR /e2e

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY check.mjs ./

CMD ["node", "check.mjs"]
