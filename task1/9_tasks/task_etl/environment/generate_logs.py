import os
import gzip
from pathlib import Path

def main():
    log_dir = Path("/app/legacy_logs")
    log_dir.mkdir(parents=True, exist_ok=True)

    # 1. sys_auth.log (ISO timestamps with offset, multi-line traces, PII)
    auth_lines = [
        "[2026-03-15T08:00:12.100+02:00] [20] SYS=AUTH_SVC TRACE=tr-1001 User authentication initiated for user_id=8912 | METRIC:login_attempts=1",
        "[2026-03-15T08:00:15.500+02:00] [40] SYS=AUTH_SVC TRACE=tr-1002 Auth Failure for Card: 4111-2222-3333-4444 and SSN: 123-45-6789",
        "  at com.auth.Gateway.authenticate(Gateway.java:142)",
        "  at com.auth.Gateway.main(Gateway.java:30)",
        "  Caused by: java.lang.SecurityException: Invalid card verification value",
        "[2026-03-15T08:01:00.000+02:00] [10] SYS=AUTH_SVC TRACE=tr-1003 Debug session token generated: token_abc123 | METRIC:session_ttl=3600",
        "[2026-03-15T08:02:45.888+02:00] [30] SYS=AUTH_SVC TRACE=tr-1004 High latency detected on LDAP auth pool | METRIC:pool_usage=0.92"
    ]
    with open(log_dir / "sys_auth.log", "w", encoding="utf-8") as f:
        f.write("\n".join(auth_lines) + "\n")

    # 2. sys_tx.log.gz (Epoch milliseconds timestamps, numeric level codes, metrics, gzipped)
    tx_lines = [
        "[1773561630000] [20] SYS=TX_GATEWAY TRACE=tr-2001 Transaction processed for SSN 987-65-4321 successfully | METRIC:amount=250.50 METRIC:duration_ms=45.2",
        "[1773561690000] [40] SYS=TX_GATEWAY TRACE=tr-2002 Payment failed for account 5555444433332222 | METRIC:amount=1200.00 METRIC:retry_count=3",
        "  org.payment.EngineException: Gateway timeout during authorization",
        "  at org.payment.Engine.execute(Engine.java:99)",
        "[1773561750000] [50] SYS=TX_GATEWAY TRACE=tr-2003 Database connection pool exhausted | METRIC:active_conns=50 METRIC:queue_len=120"
    ]
    with gzip.open(log_dir / "sys_tx.log.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(tx_lines) + "\n")

    # 3. corrupted_stream.log (Contains valid lines and binary corrupted or unparseable lines)
    corrupted_lines = [
        "[2026-03-15T08:05:00.000Z] [20] SYS=AUDIT_SVC TRACE=tr-3001 Health check passed",
        "CORRUPT_RAW_BINARY_DATA_\x00\xff\xfe_UNPARSEABLE_HEADER_WITHOUT_TIMESTAMP",
        "[2026-03-15T08:06:10.250Z] [20] SYS=AUDIT_SVC TRACE=tr-3002 Audit log flush completed | METRIC:flushed_records=450"
    ]
    with open(log_dir / "corrupted_stream.log", "w", encoding="utf-8") as f:
        f.write("\n".join(corrupted_lines) + "\n")

    print("Legacy logs successfully generated in /app/legacy_logs/")

if __name__ == "__main__":
    main()
