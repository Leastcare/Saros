# SAROS QNX-side build.
#   make host-test   build host (gcc) unit tests, wire_dump, libsaros_clamp.so into build/host/
#   make test        build and run host C unit tests
#   make wire-qnx    compile the portable wire code with qcc for QNX x86_64 (portability check)
#   make clamp-qnx   compile the portable clamp/filter code with qcc for QNX x86_64 (portability check)
#   make ctrl-qnx    build saros-ctrl for QNX 8.0 x86_64 -> build/qnx/saros-ctrl
#   make clean
# QNX targets require: source ~/qnx800/qnxsdp-env.sh
# Never add -ffast-math: the filter relies on isfinite().

CC_HOST  ?= gcc
QCC      ?= qcc
QNXFLAGS  = -Vgcc_ntox86_64 -std=gnu11 -O2 -Wall -Wextra -Werror
HOSTFLAGS = -std=c11 -O2 -Wall -Wextra -Werror -pedantic

B  = build
BH = $(B)/host
BQ = $(B)/qnx

WIRE  = common/saros_wire.c common/saros_wire.h
CLAMP = common/saros_clamp.c common/saros_clamp.h common/saros_limits.h

RING  = common/saros_ring.c common/saros_ring.h common/saros_wire.h
# v0.2: saros-ctrl links the recorder ring (used only with -R); saros-rec is the separate recorder process
CTRL_SRC = ctrl/saros_ctrl.c common/saros_wire.c common/saros_clamp.c common/saros_ring.c
REC_SRC  = rec/saros_rec.c common/saros_ring.c

.PHONY: host-test test wire-qnx clamp-qnx ring-qnx ctrl-qnx ctrl-faultprio-qnx rec-qnx load-qnx bench-host clean

# v0.4 benchmark helpers (not part of the controller/recorder): CPU load generator (QNX + Linux from one source),
# host shared library of the SAME ring code for the Linux/Python baseline
load-qnx: $(BQ)/saros-load
$(BQ)/saros-load: tools/saros_load.c | $(BQ)
	$(QCC) $(QNXFLAGS) -o $@ tools/saros_load.c
bench-host: $(BH)/saros-load $(BH)/libsaros_ring.so
$(BH)/saros-load: tools/saros_load.c | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -o $@ tools/saros_load.c
$(BH)/libsaros_ring.so: $(RING) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -fPIC -shared -o $@ common/saros_ring.c

# v0.2 recorder for QNX 8.0 x86_64 -> build/qnx/saros-rec
rec-qnx: $(BQ)/saros-rec
$(BQ)/saros-rec: $(REC_SRC) common/saros_ring.h common/saros_wire.h | $(BQ)
	$(QCC) $(QNXFLAGS) -o $@ $(REC_SRC)
ring-qnx: $(RING) | $(BQ)
	$(QCC) $(QNXFLAGS) -c -o $(BQ)/saros_ring.o common/saros_ring.c

# saros-ctrl for QNX 8.0 x86_64 (links the shared wire + clamp code unchanged)
ctrl-qnx: $(BQ)/saros-ctrl

$(BQ)/saros-ctrl: $(CTRL_SRC) common/saros_wire.h common/saros_clamp.h common/saros_limits.h common/saros_ring.h | $(BQ)
	$(QCC) $(QNXFLAGS) -o $@ $(CTRL_SRC) -lsocket -lm

# TEST-ONLY negative control for the priority check: old pulse settings; must exit 3. Never deploy for real runs.
ctrl-faultprio-qnx: $(BQ)/saros-ctrl-faultprio

$(BQ)/saros-ctrl-faultprio: $(CTRL_SRC) common/saros_wire.h common/saros_clamp.h common/saros_limits.h common/saros_ring.h | $(BQ)
	$(QCC) $(QNXFLAGS) -DSAROS_FAULT_PRIO_INHERIT -o $@ $(CTRL_SRC) -lsocket -lm
# -lm: QNX math.h implements isfinite() as a call to __isfinitef, exported by libm.so.3 (not libc).
#      libm.so.3 is in the guest IFS (/proc/boot/libm.so.3). Found by the failed link in step7 run1.

host-test: $(BH)/test_wire $(BH)/wire_dump $(BH)/test_clamp $(BH)/libsaros_clamp.so $(BH)/test_ring
$(BH)/test_ring: tests/test_ring.c $(RING) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -o $@ tests/test_ring.c common/saros_ring.c -lpthread

$(BH)/test_wire: tests/test_wire.c $(WIRE) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -o $@ tests/test_wire.c common/saros_wire.c -lm

$(BH)/wire_dump: tools/wire_dump.c $(WIRE) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -o $@ tools/wire_dump.c common/saros_wire.c

$(BH)/test_clamp: tests/test_clamp.c $(CLAMP) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -o $@ tests/test_clamp.c common/saros_clamp.c -lm

$(BH)/libsaros_clamp.so: $(CLAMP) | $(BH)
	$(CC_HOST) $(HOSTFLAGS) -fPIC -shared -o $@ common/saros_clamp.c -lm

test: host-test
	./$(BH)/test_wire
	./$(BH)/test_clamp
	./$(BH)/test_ring

wire-qnx: $(WIRE) | $(BQ)
	$(QCC) $(QNXFLAGS) -c -o $(BQ)/saros_wire.o common/saros_wire.c

clamp-qnx: $(CLAMP) | $(BQ)
	$(QCC) $(QNXFLAGS) -c -o $(BQ)/saros_clamp.o common/saros_clamp.c

$(BH) $(BQ):
	mkdir -p $@

clean:
	rm -rf $(BH) $(BQ)
