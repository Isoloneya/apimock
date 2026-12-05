import argparse
import http.client
import math
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(url, timeout):
    start = time.perf_counter()
    try:
        with OPENER.open(url, timeout=timeout) as response:
            response.read()
            result = response.status
    except urllib.error.HTTPError as error:
        result = error.code
        error.close()
    except (OSError, http.client.HTTPException):
        result = "error"
    return result, time.perf_counter() - start


def percentile(values, percent):
    ordered = sorted(values)
    return ordered[max(math.ceil(len(ordered) * percent / 100) - 1, 0)]


def run(url, total, concurrency, timeout):
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(lambda _: request(url, timeout), range(total)))
    elapsed = time.perf_counter() - start
    statuses = Counter(result for result, _ in results)
    durations = [duration for _, duration in results]
    return {
        "total": total,
        "failed": sum(
            count
            for status, count in statuses.items()
            if status == "error" or status >= 400
        ),
        "rps": total / elapsed,
        "p50": percentile(durations, 50),
        "p95": percentile(durations, 95),
        "p99": percentile(durations, 99),
        "statuses": statuses,
    }


def report(stats):
    lines = [
        f"Requests: {stats['total']}",
        f"Failed:   {stats['failed']} ({stats['failed'] / stats['total']:.1%})",
        f"RPS:      {stats['rps']:.1f}",
    ]
    lines.extend(f"{name}:      {stats[name] * 1000:.1f} ms" for name in ("p50", "p95", "p99"))
    lines.extend(
        f"{status}: {count}"
        for status, count in sorted(stats["statuses"].items(), key=lambda item: str(item[0]))
    )
    return "\n".join(lines)


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simple HTTP load tester")
    parser.add_argument("url")
    parser.add_argument("-n", "--requests", type=positive, default=100)
    parser.add_argument("-c", "--concurrency", type=positive, default=10)
    parser.add_argument("-t", "--timeout", type=float, default=10)
    args = parser.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        parser.error("url must start with http:// or https://")
    print(report(run(args.url, args.requests, args.concurrency, args.timeout)))


if __name__ == "__main__":
    main()