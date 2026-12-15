FROM node:22-alpine AS build
RUN apk add --no-cache rsvg-convert
WORKDIR /app
COPY package*.json ./
RUN npm install --no-audit --no-fund
COPY . .
# Phones want PNG icons; they are drawn from the two SVG files.
RUN cd public \
 && rsvg-convert -w 192 icon.svg -o icon-192.png \
 && rsvg-convert -w 512 icon.svg -o icon-512.png \
 && rsvg-convert -w 512 icon-maskable.svg -o icon-maskable-512.png \
 && rsvg-convert -w 180 icon-maskable.svg -o apple-touch-icon.png
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
