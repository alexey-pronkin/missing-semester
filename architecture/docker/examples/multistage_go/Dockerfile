# syntax=docker/dockerfile:1

# ---- Стадия сборки: полный тулчейн Go, в финальный образ не попадает ----
FROM golang:1.27-alpine AS build
WORKDIR /src

# Сначала только go.mod/go.sum: слой с зависимостями кешируется,
# пока они не меняются, даже если меняется код.
COPY go.mod ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
# CGO_ENABLED=0 — статический бинарник без libc, его можно запускать в scratch.
# -trimpath и -ldflags="-s -w" убирают пути сборки и отладочную информацию.
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server .

# ---- Финальная стадия: distroless static (CA-сертификаты, tzdata, пользователь nonroot) ----
FROM gcr.io/distroless/static-debian12:nonroot AS runtime-distroless
COPY --from=build /out/server /server
USER nonroot:nonroot
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/server", "-healthcheck"]
ENTRYPOINT ["/server"]

# ---- Альтернатива: scratch, совсем пустой образ ----
# Нет ни shell, ни CA-сертификатов, ни /etc/passwd, поэтому USER задаю числом.
FROM scratch AS runtime-scratch
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/server", "-healthcheck"]
ENTRYPOINT ["/server"]

# Стадия по умолчанию — последняя в файле, поэтому явно выбираю distroless.
FROM runtime-distroless
