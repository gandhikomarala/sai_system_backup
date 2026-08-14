#include "json_helper.h"

static char *extract_str(const char *json, const char *key) {
    char pattern[128];
    snprintf(pattern, sizeof(pattern), "\"%s\"", key);
    const char *p = strstr(json, pattern);
    if (!p) return NULL;
    p = strchr(p + strlen(pattern), ':');
    if (!p) return NULL;
    p = strchr(p, '"');
    if (!p) return NULL;
    p++;
    const char *end = strchr(p, '"');
    if (!end) return NULL;
    size_t len = end - p;
    char *res = malloc(len + 1);
    strncpy(res, p, len);
    res[len] = '\0';
    return res;
}

int parse_formula_json(const char *json_str, SimpleJSONFormula *out) {
    memset(out, 0, sizeof(SimpleJSONFormula));
    char *name = extract_str(json_str, "name");
    char *ver = extract_str(json_str, "version");
    char *sha = extract_str(json_str, "expected_sha");

    if (name) { strncpy(out->name, name, 127); free(name); }
    if (ver) { strncpy(out->version, ver, 127); free(ver); }
    if (sha) { strncpy(out->expected_sha, sha, 127); free(sha); }

    const char *deps_pos = strstr(json_str, "\"dependencies\"");
    if (deps_pos) {
        const char *arr_start = strchr(deps_pos, '[');
        const char *arr_end = arr_start ? strchr(arr_start, ']') : NULL;
        if (arr_start && arr_end) {
            const char *curr = arr_start;
            while (curr < arr_end) {
                const char *q1 = strchr(curr, '"');
                if (!q1 || q1 >= arr_end) break;
                const char *q2 = strchr(q1 + 1, '"');
                if (!q2 || q2 > arr_end) break;
                size_t dlen = q2 - (q1 + 1);
                strncpy(out->deps[out->dep_count], q1 + 1, dlen);
                out->deps[out->dep_count][dlen] = '\0';
                out->dep_count++;
                curr = q2 + 1;
            }
        }
    }
    return 0;
}

void print_reconciliation_ndjson(const char *formula, const char *version, char deps[16][128], int dep_count, int tag_matched, const char *resolved_sha, const char *expected_sha, const char *status, const char *drift_reason) {
    char deps_buf[2048] = "[";
    for (int i = 0; i < dep_count; i++) {
        char item[256];
        snprintf(item, sizeof(item), "\"%s\"%s", deps[i], (i == dep_count - 1) ? "" : ",");
        strcat(deps_buf, item);
    }
    strcat(deps_buf, "]");

    printf("{\"formula\":\"%s\",\"version\":\"%s\",\"dependencies\":%s,\"tag_matched\":%s,\"resolved_sha\":\"%s\",\"expected_sha\":\"%s\",\"status\":\"%s\",\"drift_reason\":\"%s\"}\n",
        formula, version, deps_buf, tag_matched ? "true" : "false", resolved_sha, expected_sha, status, drift_reason);
}
