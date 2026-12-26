FROM node:20-alpine AS build
WORKDIR /web
ARG REACT_APP_BACKEND_URL=http://localhost:8080
ENV REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL
ARG REACT_APP_DEFAULT_TENANT_SLUG=default
ENV REACT_APP_DEFAULT_TENANT_SLUG=$REACT_APP_DEFAULT_TENANT_SLUG
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile
COPY . .
RUN yarn build

FROM nginx:1.27-alpine
COPY --from=build /web/build /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
