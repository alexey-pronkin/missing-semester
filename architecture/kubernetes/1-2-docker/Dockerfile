# syntax=docker/dockerfile:1

# Стадия сборки: тулчейн Go нужен только здесь
FROM golang:1.27-alpine AS builder
WORKDIR /src
COPY go.mod ./
RUN go mod download
COPY main.go ./
# CGO_ENABLED=0 — статический бинарник, которому не нужна libc
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app .

# Финальная стадия: только бинарник, без shell и пакетного менеджера
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/app /app
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/app"]
