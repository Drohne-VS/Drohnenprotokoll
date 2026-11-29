FROM node:22-alpine
RUN apk add --no-cache ffmpeg tzdata
WORKDIR /app
COPY server.js ./
COPY public ./public
COPY import ./import
ENV DATA_DIR=/data PORT=10000 NODE_ENV=production
EXPOSE 10000
CMD ["node", "server.js"]
