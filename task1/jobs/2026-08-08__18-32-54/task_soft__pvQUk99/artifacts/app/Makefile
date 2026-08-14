CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2 -I./src
LIBS = -lsqlite3

all: release_gate_server init_db

release_gate_server: src/server.c
	$(CC) $(CFLAGS) src/server.c -o release_gate_server $(LIBS)

init_db:
	@echo "Database is pre-generated"

clean:
	rm -f release_gate_server policy.sqlite

.PHONY: all clean init_db
