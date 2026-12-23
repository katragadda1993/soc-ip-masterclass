"""Transaction-level multi-die reference model; not cycle-accurate or protocol compliant."""
from dataclasses import dataclass, field
from enum import Enum

class Die(str, Enum):
    IO = "io"
    C0 = "compute0"
    C1 = "compute1"
    MEM = "memory"

class Op(str, Enum):
    READ = "read_shared"
    WRITE = "write_exclusive"

class ProtocolError(RuntimeError):
    pass

@dataclass(frozen=True)
class Token:
    tid: int
    source: Die
    address: int
    op: Op
    epoch: int
    data: bytes = b""

@dataclass
class CreditLink:
    capacity: int = 4
    epoch: int = 0
    inflight: dict = field(default_factory=dict)

    @property
    def available(self):
        return self.capacity - len(self.inflight)

    def issue(self, tid, epoch):
        if epoch != self.epoch:
            raise ProtocolError("stale request epoch")
        if self.available == 0:
            raise ProtocolError("backpressure: no credits")
        if tid in self.inflight:
            raise ProtocolError("duplicate transaction ID")
        self.inflight[tid] = epoch

    def complete(self, tid, epoch):
        if self.inflight.get(tid) != epoch or epoch != self.epoch:
            raise ProtocolError("unknown or stale completion")
        del self.inflight[tid]

    def reset(self, epoch):
        if epoch <= self.epoch:
            raise ValueError("epoch must increase")
        self.epoch = epoch
        self.inflight.clear()

@dataclass
class Entry:
    owner: Die | None = None
    sharers: set = field(default_factory=set)

class Directory:
    """Write-through, serialized directory abstraction at cache-line granularity."""
    def __init__(self, line_bytes=64):
        if line_bytes <= 0 or line_bytes & (line_bytes - 1):
            raise ValueError("line size must be a power of two")
        self.line_bytes = line_bytes
        self.data = {}
        self.entries = {}

    def _base(self, address):
        return address & ~(self.line_bytes - 1)

    def _entry(self, address):
        return self.entries.setdefault(self._base(address), Entry())

    def _line(self, address):
        return self.data.setdefault(self._base(address), bytearray(self.line_bytes))

    def _bounds(self, address, size):
        if size <= 0 or (address % self.line_bytes) + size > self.line_bytes:
            raise ProtocolError("invalid size or cache-line crossing")

    def read(self, agent, address, size=1):
        self._bounds(address, size)
        e = self._entry(address)
        if e.owner is not None and e.owner != agent:
            e.sharers.add(e.owner)
            e.owner = None
        if e.owner is None:
            e.sharers.add(agent)
        off = address - self._base(address)
        return bytes(self._line(address)[off:off + size])

    def write(self, agent, address, payload):
        self._bounds(address, len(payload))
        e = self._entry(address)
        invalidated = set(e.sharers)
        if e.owner is not None and e.owner != agent:
            invalidated.add(e.owner)
        invalidated.discard(agent)
        e.owner, e.sharers = agent, set()
        off = address - self._base(address)
        self._line(address)[off:off + len(payload)] = payload
        return tuple(sorted(invalidated, key=lambda d: d.value))

    def drop_agent(self, agent):
        for e in self.entries.values():
            e.sharers.discard(agent)
            if e.owner == agent:
                e.owner = None

    def state(self, address):
        e = self._entry(address)
        return Entry(e.owner, set(e.sharers))

class MultiDieSoC:
    HBM_BASE, HBM_SIZE = 0x80000000, 0x10000000
    def __init__(self, credits=4, line_bytes=64):
        self.epochs = {d: 0 for d in Die}
        self.links = {d: CreditLink(credits) for d in (Die.IO, Die.C0, Die.C1)}
        self.directory = Directory(line_bytes)
        self.next_tid = 1

    def begin(self, source, address, op, data=b""):
        if source not in self.links:
            raise ProtocolError("memory die cannot originate host requests")
        size = len(data) if op == Op.WRITE else 1
        if size <= 0 or address < self.HBM_BASE or address + size > self.HBM_BASE + self.HBM_SIZE:
            raise ProtocolError("address outside HBM aperture or invalid size")
        tid, epoch = self.next_tid, self.epochs[source]
        self.next_tid += 1
        self.links[source].issue(tid, epoch)
        return Token(tid, source, address, op, epoch, data)

    def finish(self, token):
        if token.epoch != self.epochs[token.source]:
            raise ProtocolError("stale transaction epoch")
        self.links[token.source].complete(token.tid, token.epoch)
        if token.op == Op.READ:
            result = self.directory.read(token.source, token.address)
            invalidated = ()
        else:
            result = b""
            invalidated = self.directory.write(token.source, token.address, token.data)
        return result, invalidated

    def read(self, source, address):
        return self.finish(self.begin(source, address, Op.READ))[0]

    def write(self, source, address, data):
        return self.finish(self.begin(source, address, Op.WRITE, data))[1]

    def reset_die(self, die):
        epoch = self.epochs[die] + 1
        self.epochs[die] = epoch
        if die in self.links:
            self.links[die].reset(epoch)
        if die in (Die.IO, Die.C0, Die.C1):
            self.directory.drop_agent(die)
        return epoch
