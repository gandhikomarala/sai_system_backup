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

static void handle_validate_release(int socket, const char *body, const char *db_path) {
    (void)body;
    (void)db_path;
    /* BUG: validation logic removed pending restoration */
    send_json_response(socket, 200,
        "{\n"
        "  \"status\": \"REJECTED\",\n"
        "  \"policy_checks\": {\n"
        "    \"schema_valid\": false,\n"
        "    \"registry_approved\": false,\n"
        "    \"tag_pattern_valid\": false\n"
        "  },\n"
        "  \"errors\": [\"Validation logic not implemented\"]\n"
        "}"
    );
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
        ssize_t bytes_read = read(new_socket, buffer, BUFFER_SIZE - 1);
        if (bytes_read > 0) {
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
