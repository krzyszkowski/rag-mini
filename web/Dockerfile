# Multi-stage build: Node builds the static files, nginx serves them.

FROM node:22-alpine AS build
WORKDIR /app
# Install first: cached until package.json or the lock file changes.
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
