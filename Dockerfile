FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY *.go ./
RUN CGO_ENABLED=0 go build -o /apimock .

FROM alpine:3.21
COPY --from=build /apimock /usr/local/bin/apimock
WORKDIR /app
USER nobody
ENTRYPOINT ["apimock"]