CC ?= gcc
CFLAGS ?= -Wall -Wextra -O2 -I./src

all: formula_reconciler

formula_reconciler: src/reconciler.c src/json_helper.c
	$(CC) $(CFLAGS) src/reconciler.c src/json_helper.c -o formula_reconciler

clean:
	rm -f formula_reconciler

.PHONY: all clean
