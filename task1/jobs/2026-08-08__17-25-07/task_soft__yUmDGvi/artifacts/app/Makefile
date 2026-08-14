CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2 -I./src
LIBS = -lsqlite3

all: release_gate_server init_db

release_gate_server: src/server.c
	$(CC) $(CFLAGS) src/server.c -o release_gate_server $(LIBS)

init_db: schema.sql seed.sql
	python3 -c "import sqlite3; db = sqlite3.connect('policy.sqlite'); db.executescript(open('schema.sql').read()); db.executescript(open('seed.sql').read()); db.close()"

clean:
	rm -f release_gate_server policy.sqlite

.PHONY: all clean init_db
