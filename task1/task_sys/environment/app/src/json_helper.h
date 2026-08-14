#ifndef JSON_HELPER_H
#define JSON_HELPER_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char key[128];
    char value[1024];
} JSONPair;

typedef struct {
    char name[128];
    char version[128];
    char expected_sha[128];
    char deps[16][128];
    int dep_count;
} SimpleJSONFormula;

int parse_formula_json(const char *json_str, SimpleJSONFormula *out);
void print_reconciliation_ndjson(const char *formula, const char *version, char deps[16][128], int dep_count, int tag_matched, const char *resolved_sha, const char *expected_sha, const char *status, const char *drift_reason);

#endif
