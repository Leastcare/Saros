#!/usr/bin/env python3
"""Minimal READ-ONLY QNX6 filesystem reader (disk opened 'rb'; never writes to the disk image).
Layout per the Linux kernel fs/qnx6 documentation: boot area 0x2000, superblock at 0x2000, little-endian.
Usage:
  qnx6_read.py info <disk> <part>
  qnx6_read.py ls   <disk> <part> <path>
  qnx6_read.py cat  <disk> <part> <path> <outfile>     (outfile must not exist)
<part> is the MBR partition number 1..4.
"""
import struct, sys, os, hashlib

MAGIC = 0x68191122


class Q6:
    def __init__(self, disk, part):
        self.f = open(disk, "rb")  # read-only
        self.f.seek(446 + 16 * (part - 1))
        e = self.f.read(16)
        self.ptype = e[4]
        start, nsec = struct.unpack("<II", e[8:16])
        self.base = start * 512
        self.size = nsec * 512
        self.f.seek(self.base + 0x2000)
        sb = self.f.read(0x200)
        # struct qnx6_super_block: magic,csum (4+4), serial (8), ctime,atime,flags (4*3), version1,2 (2*2), volumeid[16] -> 48
        (magic, csum, serial, ctime, atime, flags, v1, v2) = struct.unpack("<IIQIIIHH", sb[:32])
        if magic != MAGIC:
            raise SystemExit("bad qnx6 magic 0x%08x at partition %d (type 0x%02x)" % (magic, part, self.ptype))
        self.serial = serial
        (self.bs, self.ninodes, self.free_inodes, self.nblocks, self.free_blocks, self.allocgroup) = struct.unpack("<6I", sb[48:72])
        self.ptrbits = (self.bs // 4).bit_length() - 1
        self.nper = self.bs // 4
        self.boff = (0x2000 + 0x1000) // self.bs
        # qnx6_root_node = u64 size, u32 ptr[16], u8 levels, u8 mode, u8 spare[6] = 80 bytes; Inode@72, Bitmap@152, Longfile@232
        self.inode_root = self._root(sb[72:152])
        self.longfile_root = self._root(sb[232:312])

    @staticmethod
    def _root(b):
        size = struct.unpack("<Q", b[:8])[0]
        ptrs = struct.unpack("<16I", b[8:72])
        levels = b[72]
        return (size, ptrs, levels)

    def blk(self, p):
        off = self.base + (p + self.boff) * self.bs
        self.f.seek(off)
        d = self.f.read(self.bs)
        if len(d) != self.bs:
            raise SystemExit("short read at block %d" % p)
        return d

    def map_block(self, ptrs, levels, i):
        shift = self.ptrbits * levels
        idx = i >> shift
        if idx >= 16:
            return None
        p = ptrs[idx]
        for _ in range(levels):
            if p == 0xFFFFFFFF:
                return None
            shift -= self.ptrbits
            b = self.blk(p)
            j = (i >> shift) & (self.nper - 1)
            p = struct.unpack_from("<I", b, j * 4)[0]
        return None if p == 0xFFFFFFFF else p

    def read_tree(self, size, ptrs, levels):
        out = bytearray()
        nblk = (size + self.bs - 1) // self.bs
        for i in range(nblk):
            p = self.map_block(ptrs, levels, i)
            out += (b"\0" * self.bs) if p is None else self.blk(p)
        return bytes(out[:size])

    def inode(self, ino):
        size, ptrs, levels = self.inode_root
        per = self.bs // 128
        i = (ino - 1) // per
        p = self.map_block(ptrs, levels, i)
        if p is None:
            raise SystemExit("inode %d not mapped" % ino)
        b = self.blk(p)
        o = ((ino - 1) % per) * 128
        e = b[o : o + 128]
        # struct qnx6_inode_entry (128 B): u64 size; u32 uid,gid,ftime,mtime,atime,ctime; u16 mode,ext_mode; u32 ptr[16]; u8 levels,status
        dsize, uid, gid, ft, mt, at, ct, mode, extmode = struct.unpack("<QIIIIIIHH", e[:36])
        bptrs = struct.unpack("<16I", e[36:100])
        lev = e[100]
        return dict(ino=ino, size=dsize, uid=uid, gid=gid, mtime=mt, mode=mode, ptrs=bptrs, levels=lev, status=e[101])

    def read_inode(self, ino):
        i = self.inode(ino)
        return self.read_tree(i["size"], i["ptrs"], i["levels"])

    def listdir(self, ino):
        data = self.read_inode(ino)
        ents = []
        for o in range(0, len(data), 32):
            de_ino, de_size = struct.unpack("<IB", data[o : o + 5])
            if de_ino == 0:
                continue
            if de_size == 0xFF or de_size > 27:
                ents.append(("<longname>", de_ino))
                continue
            ents.append((data[o + 5 : o + 5 + de_size].decode("latin1"), de_ino))
        return ents

    def lookup(self, path):
        ino = 1
        for part in [p for p in path.split("/") if p]:
            m = dict(self.listdir(ino))
            if part not in m:
                raise SystemExit("not found: %r in dir inode %d (have: %s)" % (part, ino, ", ".join(sorted(m))))
            ino = m[part]
        return ino


def main():
    cmd, disk, part = sys.argv[1], sys.argv[2], int(sys.argv[3])
    q = Q6(disk, part)
    if cmd == "info":
        print("partition type 0x%02x base %d size %d" % (q.ptype, q.base, q.size))
        print("qnx6: serial %d blocksize %d inodes %d (free %d) blocks %d (free %d)" % (q.serial, q.bs, q.ninodes, q.free_inodes, q.nblocks, q.free_blocks))
        print("inode table root: size %d levels %d" % (q.inode_root[0], q.inode_root[2]))
        r = q.inode(1)
        print("root inode: mode 0o%o size %d levels %d" % (r["mode"], r["size"], r["levels"]))
        print("root entries:", q.listdir(1))
    elif cmd == "ls":
        ino = q.lookup(sys.argv[4])
        i = q.inode(ino)
        print("inode %d mode 0o%o uid %d size %d" % (ino, i["mode"], i["uid"], i["size"]))
        if i["mode"] & 0o170000 == 0o040000:
            for n, e in q.listdir(ino):
                ii = q.inode(e)
                print("  %-28s ino %-6d mode 0o%-7o uid %-5d size %d" % (n, e, ii["mode"], ii["uid"], ii["size"]))
    elif cmd == "cat":
        out = sys.argv[5]
        if os.path.exists(out):
            raise SystemExit("ABORT: %s exists" % out)
        ino = q.lookup(sys.argv[4])
        i = q.inode(ino)
        data = q.read_inode(ino)
        with open(out, "xb") as fo:
            fo.write(data)
        print("wrote %s: %d bytes (inode size %d) sha256 %s" % (out, len(data), i["size"], hashlib.sha256(data).hexdigest()))


main()
