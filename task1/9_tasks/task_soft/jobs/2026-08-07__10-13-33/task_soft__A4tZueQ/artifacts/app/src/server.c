#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <netinet/in.h>
#include <sqlite3.h>

#define PORT 5000
#define BUFFER_SIZE 262144
#define MAX_ERRORS 16
#define ERR_LEN 256

static const char *DB_PATH = "/app/policy.sqlite";
static const char *SCHEMA_PATH = "/app/schemas/compose-spec.json";

/* ---------- error accumulator ---------- */
typedef struct {
    char items[MAX_ERRORS][ERR_LEN];
    int count;
} err_list;

static void err_add(err_list *e, const char *msg) {
    if (e->count >= MAX_ERRORS) return;
    snprintf(e->items[e->count], ERR_LEN, "%s", msg);
    e->count++;
}

/* ---------- minimal JSON parsing helpers ---------- */
static const char *skip_ws(const char *p) {
    while (*p && (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r')) p++;
    return p;
}

/* Parse a JSON string literal starting at '"'. Returns malloc'd decoded string,
   advances *pp past closing quote. */
static char *parse_json_string(const char **pp) {
    const char *p = skip_ws(*pp);
    if (*p != '"') return NULL;
    p++;
    size_t cap = 64, len = 0;
    char *out = malloc(cap);
    if (!out) return NULL;
    while (*p && *p != '"') {
        char c = *p;
        if (c == '\\') {
            p++;
            if (!*p) break;
            switch (*p) {
                case 'n': c = '\n'; break;
                case 't': c = '\t'; break;
                case 'r': c = '\r'; break;
                case 'b': c = '\b'; break;
                case 'f': c = '\f'; break;
                case '/': c = '/'; break;
                case '"': c = '"'; break;
                case '\\': c = '\\'; break;
                case 'u': {
                    unsigned int cp = 0;
                    int ok = 1;
                    for (int i = 1; i <= 4; i++) {
                        char h = p[i];
                        if (!isxdigit((unsigned char)h)) { ok = 0; break; }
                        cp = cp * 16 + (unsigned)(isdigit((unsigned char)h) ? h - '0'
                              : (tolower((unsigned char)h) - 'a' + 10));
                    }
                    if (ok) { p += 4; c = (char)(cp & 0x7F); }
                    else c = '?';
                    break;
                }
                default: c = *p; break;
            }
        }
        if (len + 2 > cap) { cap *= 2; char *n = realloc(out, cap); if (!n) { free(out); return NULL; } out = n; }
        out[len++] = c;
        p++;
    }
    if (*p == '"') p++;
    out[len] = '\0';
    *pp = p;
    return out;
}

/* Skip any JSON value at *pp */
static const char *skip_json_value(const char *p);

static const char *skip_json_value(const char *p) {
    p = skip_ws(p);
    if (!*p) return p;
    if (*p == '"') {
        const char *q = p;
        char *s = parse_json_string(&q);
        free(s);
        return q;
    }
    if (*p == '{' || *p == '[') {
        char open = *p, close = (open == '{') ? '}' : ']';
        int depth = 0;
        while (*p) {
            if (*p == '"') {
                const char *q = p;
                char *s = parse_json_string(&q);
                free(s);
                p = q;
                continue;
            }
            if (*p == open) depth++;
            else if (*p == close) { depth--; p++; if (depth == 0) return p; continue; }
            p++;
        }
        return p;
    }
    while (*p && *p != ',' && *p != '}' && *p != ']') p++;
    return p;
}

/* Find value pointer for key inside a JSON object text (top level of that object). */
static const char *find_key(const char *obj, const char *key) {
    const char *p = skip_ws(obj);
    if (*p != '{') return NULL;
    p++;
    while (1) {
        p = skip_ws(p);
        if (*p == '}' || !*p) return NULL;
        const char *kp = p;
        char *k = parse_json_string(&kp);
        if (!k) return NULL;
        p = skip_ws(kp);
        if (*p != ':') { free(k); return NULL; }
        p++;
        p = skip_ws(p);
        if (strcmp(k, key) == 0) { free(k); return p; }
        free(k);
        p = skip_json_value(p);
        p = skip_ws(p);
        if (*p == ',') p++;
    }
}

static char *json_get_string(const char *obj, const char *key) {
    const char *v = find_key(obj, key);
    if (!v) return NULL;
    v = skip_ws(v);
    if (*v != '"') return NULL;
    return parse_json_string(&v);
}

/* ---------- glob matching (supports * and ?) ---------- */
static int glob_match(const char *pat, const char *str) {
    if (!pat || !str) return 0;
    if (*pat == '\0') return *str == '\0';
    if (*pat == '*') {
        while (*(pat + 1) == '*') pat++;
        for (const char *s = str; ; s++) {
            if (glob_match(pat + 1, s)) return 1;
            if (*s == '\0') return 0;
        }
    }
    if (*str == '\0') return 0;
    if (*pat == '?' || *pat == *str) return glob_match(pat + 1, str + 1);
    return 0;
}

/* ---------- object member iteration ---------- */
/* p points just after '{' or after a ','. Returns 1 when a member was read. */
static int obj_iter(const char **pp, char **key, const char **val) {
    const char *p = skip_ws(*pp);
    if (*p == ',') p = skip_ws(p + 1);
    if (*p == '}' || *p == '\0') return 0;
    const char *kp = p;
    char *k = parse_json_string(&kp);
    if (!k) return 0;
    p = skip_ws(kp);
    if (*p != ':') { free(k); return 0; }
    p = skip_ws(p + 1);
    *key = k;
    *val = p;
    *pp = skip_json_value(p);
    return 1;
}

static char *read_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    if (sz < 0) { fclose(f); return NULL; }
    fseek(f, 0, SEEK_SET);
    char *buf = malloc((size_t)sz + 1);
    if (!buf) { fclose(f); return NULL; }
    size_t rd = fread(buf, 1, (size_t)sz, f);
    buf[rd] = '\0';
    fclose(f);
    return buf;
}

/* ---------- schema driven compose validation ---------- */
/* Collect the strings of a JSON array of strings into out (max n). */
static int array_strings(const char *arr, char out[][64], int n) {
    const char *p = skip_ws(arr);
    if (*p != '[') return 0;
    p++;
    int c = 0;
    while (1) {
        p = skip_ws(p);
        if (*p == ']' || *p == '\0') break;
        if (*p == '"') {
            const char *q = p;
            char *s = parse_json_string(&q);
            if (s) {
                if (c < n) { snprintf(out[c], 64, "%s", s); c++; }
                free(s);
            }
            p = q;
        } else {
            p = skip_json_value(p);
        }
        p = skip_ws(p);
        if (*p == ',') p++;
    }
    return c;
}

static int validate_compose(const char *manifest, const char *schema,
                           err_list *errs, char images[][256], int max_images,
                           int *image_count) {
    *image_count = 0;
    if (!manifest) {
        err_add(errs, "Compose manifest missing from request payload");
        return 0;
    }
    const char *m = skip_ws(manifest);
    if (*m != '{') {
        err_add(errs, "Compose manifest schema validation failed: manifest is not a JSON object");
        return 0;
    }
    int ok = 1;
    char required[16][64];
    int nreq = 0;
    const char *svc_required_arr = NULL;
    if (schema) {
        const char *req = find_key(schema, "required");
        if (req) nreq = array_strings(req, required, 16);
        const char *props = find_key(schema, "properties");
        if (props) {
            const char *svcs = find_key(props, "services");
            if (svcs) {
                const char *addl = find_key(svcs, "additionalProperties");
                if (addl) svc_required_arr = find_key(addl, "required");
            }
        }
    }
    if (nreq == 0) { snprintf(required[0], 64, "version"); snprintf(required[1], 64, "services"); nreq = 2; }

    for (int i = 0; i < nreq; i++) {
        if (!find_key(manifest, required[i])) {
            char buf[ERR_LEN];
            snprintf(buf, ERR_LEN, "Compose schema validation failed: missing required property '%s'", required[i]);
            err_add(errs, buf);
            ok = 0;
        }
    }

    const char *services = find_key(manifest, "services");
    if (services) {
        const char *sp = skip_ws(services);
        if (*sp != '{') {
            err_add(errs, "Compose schema validation failed: 'services' must be an object");
            ok = 0;
        } else {
            const char *p = sp + 1;
            int nsvc = 0;
            char *key = NULL;
            const char *val = NULL;
            while (obj_iter(&p, &key, &val)) {
                nsvc++;
                char svc_req[8][64];
                int nsr = 0;
                if (svc_required_arr) nsr = array_strings(svc_required_arr, svc_req, 8);
                if (nsr == 0) { snprintf(svc_req[0], 64, "image"); nsr = 1; }
                for (int i = 0; i < nsr; i++) {
                    if (!find_key(val, svc_req[i])) {
                        char buf[ERR_LEN];
                        snprintf(buf, ERR_LEN, "Compose schema validation failed: service '%s' missing required property '%s'", key, svc_req[i]);
                        err_add(errs, buf);
                        ok = 0;
                    }
                }
                char *img = json_get_string(val, "image");
                if (img) {
                    if (*image_count < max_images) {
                        snprintf(images[*image_count], 256, "%s", img);
                        (*image_count)++;
                    }
                    free(img);
                }
                free(key);
                key = NULL;
            }
            if (nsvc == 0) {
                err_add(errs, "Compose schema validation failed: 'services' must define at least one service");
                ok = 0;
            }
        }
    }
    return ok;
}
