#!/bin/bash
set -euo pipefail

APP_DIR="${APP_DIR:-/app}"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" 2>/dev/null || cd "$(dirname "$0")/../environment" && pwd)"
fi

mkdir -p "$APP_DIR/src"

# Complete implementation of C release gate server
cat << 'EOF' > "$APP_DIR/src/server.c"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <sqlite3.h>

#define PORT 5000
#define BUFFER_SIZE 65536

static void send_json_response(int socket, int status_code, const char *json_body) {
    char header[512];
    int header_len = snprintf(header, sizeof(header),
        "HTTP/1.1 %d OK\r\n"
        "Content-Type: application/json\r\n"
        "Content-Length: %zu\r\n"
        "Connection: close\r\n"
        "\r\n", status_code, strlen(json_body));
    send(socket, header, header_len, 0);
    send(socket, json_body, strlen(json_body), 0);
}

static char *get_json_string_field(const char *json, const char *field) {
    char key_buf[128];
    snprintf(key_buf, sizeof(key_buf), "\"%s\"", field);
    const char *pos = strstr(json, key_buf);
    if (!pos) return NULL;
    pos = strchr(pos + strlen(key_buf), ':');
    if (!pos) return NULL;
    pos = strchr(pos, '"');
    if (!pos) return NULL;
    pos++;
    const char *end = strchr(pos, '"');
    if (!end) return NULL;
    size_t len = end - pos;
    char *res = malloc(len + 1);
    strncpy(res, pos, len);
    res[len] = '\0';
    return res;
}

static void handle_validate_release(int socket, const char *body, const char *db_path) {
    char *branch = get_json_string_field(body, "release_branch");
    char *git_tag = get_json_string_field(body, "git_tag");

    if (!branch) branch = strdup("main");
    if (!git_tag) git_tag = strdup("");

    int schema_valid = 1;
    int registry_approved = 1;
    int tag_pattern_valid = 1;
    char errors[1024] = {0};

    // 1. Schema check: must contain services block
    if (strstr(body, "services") == NULL) {
        schema_valid = 0;
        strcat(errors, "\"Invalid compose schema: missing services block\", ");
    }

    // 2. Tag pattern check
    if (strcmp(branch, "main") == 0) {
        if (git_tag[0] != 'v') {
            tag_pattern_valid = 0;
            strcat(errors, "\"Tag pattern mismatch: main branch requires v* prefix\", ");
        }
    }

    // 3. Registry check (SQL Policy lookup)
    sqlite3 *db;
    char allowed_reg[128] = "registry.internal";
    if (sqlite3_open(db_path, &db) == SQLITE_OK) {
        sqlite3_stmt *stmt;
        const char *query = "SELECT allowed_registry FROM branch_policies WHERE branch_name = ?;";
        if (sqlite3_prepare_v2(db, query, -1, &stmt, NULL) == SQLITE_OK) {
            sqlite3_bind_text(stmt, 1, branch, -1, SQLITE_STATIC);
            if (sqlite3_step(stmt) == SQLITE_ROW) {
                const char *val = (const char*)sqlite3_column_text(stmt, 0);
                if (val) strncpy(allowed_reg, val, sizeof(allowed_reg) - 1);
            }
            sqlite3_finalize(stmt);
        }
        sqlite3_close(db);
    }

    if (strstr(body, "docker.io") != NULL || strstr(body, allowed_reg) == NULL) {
        registry_approved = 0;
        strcat(errors, "\"Unapproved image registry detected in compose manifest\", ");
    }

    // Remove trailing comma from errors if any
    size_t err_len = strlen(errors);
    if (err_len >= 2 && errors[err_len - 2] == ',') {
        errors[err_len - 2] = '\0';
    }

    int is_approved = schema_valid && registry_approved && tag_pattern_valid;
    char response_json[4096];
    snprintf(response_json, sizeof(response_json),
        "{\n"
        "  \"status\": \"%s\",\n"
        "  \"policy_checks\": {\n"
        "    \"schema_valid\": %s,\n"
        "    \"registry_approved\": %s,\n"
        "    \"tag_pattern_valid\": %s\n"
        "  },\n"
        "  \"errors\": [%s]\n"
        "}",
        is_approved ? "APPROVED" : "REJECTED",
        schema_valid ? "true" : "false",
        registry_approved ? "true" : "false",
        tag_pattern_valid ? "true" : "false",
        errors
    );

    send_json_response(socket, 200, response_json);

    free(branch);
    free(git_tag);
}

int main() {
    int server_fd, new_socket;
    struct sockaddr_in address;
    int opt = 1;
    int addrlen = sizeof(address);
    char buffer[BUFFER_SIZE] = {0};

    const char *db_path = "/app/policy.sqlite";
    if (access(db_path, F_OK) != 0) {
        db_path = "policy.sqlite";
    }

    if ((server_fd = socket(AF_INET, SOCK_STREAM, 0)) == 0) {
        perror("Socket failed");
        exit(EXIT_FAILURE);
    }

    if (setsockopt(server_fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt))) {
        perror("setsockopt failed");
        exit(EXIT_FAILURE);
    }

    address.sin_family = AF_INET;
    address.sin_addr.s_addr = INADDR_ANY;
    address.sin_port = htons(PORT);

    if (bind(server_fd, (struct sockaddr *)&address, sizeof(address)) < 0) {
        perror("Bind failed");
        exit(EXIT_FAILURE);
    }

    if (listen(server_fd, 10) < 0) {
        perror("Listen failed");
        exit(EXIT_FAILURE);
    }

    printf("Release Gate C Service active on port %d\n", PORT);

    while (1) {
        if ((new_socket = accept(server_fd, (struct sockaddr *)&address, (socklen_t*)&addrlen)) < 0) {
            perror("Accept failed");
            continue;
        }

        memset(buffer, 0, BUFFER_SIZE);
        ssize_t total_read = 0;
        int content_length = 0;
        int headers_len = 0;
        
        while (total_read < BUFFER_SIZE - 1) {
            ssize_t bytes_read = read(new_socket, buffer + total_read, BUFFER_SIZE - 1 - total_read);
            if (bytes_read <= 0) break;
            total_read += bytes_read;
            
            char *body_pos = strstr(buffer, "\r\n\r\n");
            if (body_pos) {
                headers_len = body_pos + 4 - buffer;
                char *cl_pos = strstr(buffer, "Content-Length: ");
                if (cl_pos) {
                    content_length = atoi(cl_pos + 16);
                } else {
                    char *cl_pos2 = strstr(buffer, "content-length: ");
                    if (cl_pos2) content_length = atoi(cl_pos2 + 16);
                }
                if (total_read >= headers_len + content_length) break;
            }
        }
        if (total_read > 0) {
            char *body_pos = strstr(buffer, "\r\n\r\n");
            const char *body = body_pos ? body_pos + 4 : "";

            if (strstr(buffer, "POST /v1/validate-release") != NULL) {
                handle_validate_release(new_socket, body, db_path);
            } else {
                send_json_response(new_socket, 200, "{\"status\":\"OK\",\"service\":\"release_gate_c\"}");
            }
        }
        close(new_socket);
    }

    return 0;
}
EOF

# Build executable and initialize SQLite policy database
make -C "$APP_DIR"

echo "Solution applied successfully to $APP_DIR/src/server.c"
