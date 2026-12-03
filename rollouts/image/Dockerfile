FROM nginxinc/nginx-unprivileged:stable-alpine
ARG RELEASE_VERSION=v1
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY ${RELEASE_VERSION}/ /usr/share/nginx/html/
EXPOSE 8080
