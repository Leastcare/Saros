"""SAROS v0.4 Linux/Python baseline: access to the SAME SPSC ring code (qnx/common/saros_ring.c, built as
qnx/build/host/libsaros_ring.so) from Python via ctypes, in a POSIX shared-memory file under /dev/shm.

Header field offsets are fixed by _Static_assert in saros_ring.h; the producer-only counters (notify_ok, notify_fail,
pair_errors, final_actions, producer_attached, producer_done) are written here with aligned 8/4-byte stores. On x86-64
such stores are single-copy atomic and keep program order (TSO), which gives the same ordering the C producer gets from
relaxed stores + a release store of producer_done. The ring push/pop themselves run in the C library (C11 atomics).
"""
import ctypes
import mmap
import os

import numpy as np

from .limits import REPO
from .recfile import REC_DTYPE

LIB = os.path.join(REPO, "qnx", "build", "host", "libsaros_ring.so")
OFF = dict(rec_pid=16, rec_chid=20, rec_prio=24, ready=40, head=64, tail=128, attempts=192, dropped_full=200,
           notify_ok=208, notify_fail=216, pair_errors=224, final_actions=232, producer_attached=240, producer_done=244)
RING_OK, RING_FULL, RING_EMPTY, RING_BADREC = 0, 1, 2, 3


def lib():
    L = ctypes.CDLL(LIB)
    L.saros_ring_bytes.restype = ctypes.c_size_t
    L.saros_ring_bytes.argtypes = [ctypes.c_uint32]
    L.saros_ring_init.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32]
    L.saros_ring_set_ready.argtypes = [ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    L.saros_ring_check.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    L.saros_ring_push.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    L.saros_ring_pop.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    L.saros_ring_used.restype = ctypes.c_uint64
    L.saros_ring_used.argtypes = [ctypes.c_void_p]
    L.saros_crc32_init()
    return L


class Shm:
    """A /dev/shm file mapped MAP_SHARED. create=True uses O_CREAT|O_EXCL (like saros-rec)."""

    def __init__(self, name, nbytes=None, create=False):
        self.path = "/dev/shm/" + name.lstrip("/")
        if create:
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
            os.ftruncate(fd, nbytes)
        else:
            fd = os.open(self.path, os.O_RDWR)
            nbytes = os.fstat(fd).st_size
        self.nbytes = nbytes
        self.mm = mmap.mmap(fd, nbytes, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
        os.close(fd)
        self.buf = (ctypes.c_char * nbytes).from_buffer(self.mm)
        self.ptr = ctypes.addressof(self.buf)

    def u64(self, field, value=None):
        p = ctypes.c_uint64.from_address(self.ptr + OFF[field])
        if value is not None:
            p.value = value
        return p.value

    def u32(self, field, value=None):
        p = ctypes.c_uint32.from_address(self.ptr + OFF[field])
        if value is not None:
            p.value = value
        return p.value

    def i32(self, field):
        return ctypes.c_int32.from_address(self.ptr + OFF[field]).value

    def close(self, unlink=False):
        del self.buf
        self.mm.close()
        if unlink:
            os.unlink(self.path)


def new_record():
    return np.zeros(1, dtype=REC_DTYPE)
