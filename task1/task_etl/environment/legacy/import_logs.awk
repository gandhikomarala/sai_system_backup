# Legacy Awk Log Ingestion Pipeline (Deprecated)
# Limitations: Cannot stream gzipped shards, no request deduplication, no account mapping joins.
BEGIN {
    FS=","
    OFS="\t"
    print "timestamp", "url_path", "status_code", "bytes_sent"
}

{
    # Basic field extraction assuming fixed CSV ordering
    if (NR > 1 && NF >= 6) {
        print $2, $4, $5, $6
    }
}

END {
    print "# Legacy awk import finished." > "/dev/stderr"
}
