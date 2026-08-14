#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR/src"

cat << 'EOF' > "$APP_DIR/src/reconciler.c"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "json_helper.h"

#define MAX_FORMULAS 128
#define MAX_NAME_LEN 128
#define MAX_SHA_LEN 128
#define MAX_PATH_LEN 512

typedef struct {
    char name[MAX_NAME_LEN];
    char version[MAX_NAME_LEN];
    char expected_sha[MAX_SHA_LEN];
    char resolved_sha[MAX_SHA_LEN];
    int tag_matched;
    char status[32];
    char drift_reason[64];
    char deps[16][MAX_NAME_LEN];
    int dep_count;
    int visited;
} FormulaNode;

static FormulaNode formulas[MAX_FORMULAS];
static int formula_count = 0;

static FormulaNode* find_formula(const char *name) {
    for (int i = 0; i < formula_count; i++) {
        if (strcmp(formulas[i].name, name) == 0) {
            return &formulas[i];
        }
    }
    return NULL;
}

static char *read_file(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long len = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *buf = malloc(len + 1);
    if (!buf) {
        fclose(f);
        return NULL;
    }
    size_t read_bytes = fread(buf, 1, len, f);
    buf[read_bytes] = '\0';
    fclose(f);
    return buf;
}

static void resolve_git_tag(FormulaNode *f, const char *app_dir) {
    char repo_path[MAX_PATH_LEN];
    snprintf(repo_path, sizeof(repo_path), "%s/fixtures/repos/%s.git", app_dir, f->name);
    if (access(repo_path, F_OK) != 0) {
        snprintf(repo_path, sizeof(repo_path), "fixtures/repos/%s.git", f->name);
    }

    char cmd[MAX_PATH_LEN * 2];
    snprintf(cmd, sizeof(cmd), "git ls-remote --tags '%s' 2>/dev/null", repo_path);
    FILE *fp = popen(cmd, "r");
    if (!fp) {
        f->tag_matched = 0;
        strcpy(f->resolved_sha, "");
        strcpy(f->status, "TAG_MISSING");
        strcpy(f->drift_reason, "tag_not_found");
        return;
    }

    char line[512];
    char tag_sha[MAX_SHA_LEN] = {0};
    char tag_v[128], tag_plain[128];
    snprintf(tag_v, sizeof(tag_v), "refs/tags/v%s", f->version);
    snprintf(tag_plain, sizeof(tag_plain), "refs/tags/%s", f->version);

    while (fgets(line, sizeof(line), fp)) {
        char sha[128], ref[256];
        if (sscanf(line, "%127s %255s", sha, ref) == 2) {
            if (strstr(ref, tag_v) != NULL || strstr(ref, tag_plain) != NULL) {
                strncpy(tag_sha, sha, sizeof(tag_sha) - 1);
                if (strstr(ref, "^{}") != NULL) {
                    break;
                }
            }
        }
    }
    pclose(fp);

    if (strlen(tag_sha) > 0) {
        f->tag_matched = 1;
        strncpy(f->resolved_sha, tag_sha, sizeof(f->resolved_sha) - 1);
        if (strcmp(f->expected_sha, f->resolved_sha) == 0) {
            strcpy(f->status, "ALIGNED");
            strcpy(f->drift_reason, "none");
        } else {
            strcpy(f->status, "MISMATCH");
            strcpy(f->drift_reason, "sha_mismatch");
        }
    } else {
        f->tag_matched = 0;
        strcpy(f->resolved_sha, "");
        strcpy(f->status, "TAG_MISSING");
        strcpy(f->drift_reason, "tag_not_found");
    }
}

static void load_formula_tree(const char *name, const char *app_dir) {
    if (find_formula(name) != NULL) return;

    char file_path[MAX_PATH_LEN];
    snprintf(file_path, sizeof(file_path), "%s/fixtures/sample_formulas/%s.json", app_dir, name);
    if (access(file_path, F_OK) != 0) {
        snprintf(file_path, sizeof(file_path), "fixtures/sample_formulas/%s.json", name);
    }

    char *json_str = read_file(file_path);
    if (!json_str) return;

    SimpleJSONFormula sf;
    parse_formula_json(json_str, &sf);
    free(json_str);

    FormulaNode *f = &formulas[formula_count++];
    memset(f, 0, sizeof(FormulaNode));
    strncpy(f->name, sf.name, MAX_NAME_LEN - 1);
    strncpy(f->version, sf.version, MAX_NAME_LEN - 1);
    strncpy(f->expected_sha, sf.expected_sha, MAX_SHA_LEN - 1);
    f->dep_count = sf.dep_count;
    for (int i = 0; i < sf.dep_count; i++) {
        strncpy(f->deps[i], sf.deps[i], MAX_NAME_LEN - 1);
    }

    resolve_git_tag(f, app_dir);

    for (int i = 0; i < f->dep_count; i++) {
        load_formula_tree(f->deps[i], app_dir);
    }
}

static FormulaNode* topo_order[MAX_FORMULAS];
static int topo_count = 0;

static void topo_dfs(FormulaNode *f) {
    if (!f || f->visited) return;
    f->visited = 1;
    for (int i = 0; i < f->dep_count; i++) {
        FormulaNode *child = find_formula(f->deps[i]);
        if (child) topo_dfs(child);
    }
    topo_order[topo_count++] = f;
}

int main(int argc, char *argv[]) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <formula_name>\n", argv[0]);
        return 1;
    }

    const char *root_name = argv[1];
    const char *app_dir = "/app";
    if (access(app_dir, F_OK) != 0) {
        app_dir = ".";
    }

    load_formula_tree(root_name, app_dir);

    FormulaNode *root_f = find_formula(root_name);
    if (!root_f) {
        fprintf(stderr, "Formula %s not found\n", root_name);
        return 1;
    }

    topo_dfs(root_f);

    for (int i = 0; i < topo_count; i++) {
        FormulaNode *f = topo_order[i];
        print_reconciliation_ndjson(f->name, f->version, f->deps, f->dep_count, f->tag_matched, f->resolved_sha, f->expected_sha, f->status, f->drift_reason);
    }

    return 0;
}
EOF

make -C "$APP_DIR" clean
make -C "$APP_DIR"

echo "Solution applied successfully to $APP_DIR/src/reconciler.c"
