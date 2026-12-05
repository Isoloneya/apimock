# apimock

Легкий мок-сервер для API на Go та генератор конфігурації з OpenAPI 3 на Python.

```
openapi.json → mockgen (Python) → config/mocks.json → apimock (Go)
```

## Можливості

- маршрути з JSON-конфігурації, зокрема з параметрами шляху `/users/{id}`
- власні статуси, заголовки та тіло відповіді
- штучна затримка відповіді
- випадкові помилки із заданою ймовірністю
- перезавантаження конфігурації без перезапуску сервера
- журнал запитів
- генерація моків з OpenAPI 3 у форматі JSON

## Швидкий старт

Потрібен Docker.

```bash
docker compose up -d --build
curl -i http://localhost:8080/users/5
```

Логи та зупинка:

```bash
docker compose logs -f apimock
docker compose down
```

## Конфігурація

Файл `config/mocks.json`:

```json
{
  "routes": [
    { "method": "GET", "path": "/users/{id}", "body": { "id": 1, "name": "Anna" } },
    { "method": "POST", "path": "/users", "status": 201, "body": { "id": 2 } },
    { "method": "GET", "path": "/slow", "delay": "2s", "body": { "ok": true } },
    { "method": "GET", "path": "/flaky", "failRate": 0.5, "body": { "ok": true } }
  ]
}
```

| Поле | Обов'язкове | Опис |
|---|---|---|
| `method` | так | HTTP-метод |
| `path` | так | шлях у форматі `net/http` |
| `status` | ні | код відповіді 200–599, типово 200 |
| `delay` | ні | затримка, наприклад `300ms` або `2s` |
| `failRate` | ні | ймовірність відповіді 500, від 0 до 1 |
| `headers` | ні | додаткові заголовки |
| `body` | ні | тіло відповіді у форматі JSON |

Якщо нова конфігурація містить помилку, сервер продовжує працювати з попередньою.

## Генерація з OpenAPI

Linux та macOS:

```bash
docker run --rm -v "$PWD:/src" -w /src python:3.13-alpine \
  python mockgen/mockgen.py mockgen/openapi.json -o config/mocks.json
```

PowerShell:

```powershell
docker run --rm -v "${PWD}:/src" -w /src python:3.13-alpine python mockgen/mockgen.py mockgen/openapi.json -o config/mocks.json
```

Команда перезаписує `config/mocks.json`.

Обмеження генератора: лише OpenAPI 3 у JSON та локальні посилання `$ref`.

## Тести

Потрібні Go 1.24+ та Python 3.13+.

```bash
go test ./...
python -m unittest discover -s mockgen -v
```

## CI

GitHub Actions перевіряє форматування, запускає `go vet`, тести Go та Python і збирає Docker-образ.

## Kubernetes

Потрібен локальний кластер Kubernetes у Docker Desktop.

```bash
docker build -t apimock:v1 .
kubectl create configmap apimock-config --from-file=config/mocks.json
kubectl apply -f k8s/
curl -i http://localhost:8081/users/5
```

Для автомасштабування потрібен `metrics-server`:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.0/components.yaml
kubectl patch deployment metrics-server -n kube-system --type=json --patch-file k8s-local/metrics-server-patch.json
```

Прапорець `--kubelet-insecure-tls` призначений лише для локального кластера.

Видалення:

```bash
kubectl delete -f k8s/
kubectl delete configmap apimock-config
```