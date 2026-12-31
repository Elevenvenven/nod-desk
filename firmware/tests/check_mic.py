"""Nod D1 C2 first-board MIC check. HID only. Never opens an audio stream."""
import argparse
import sys
import time
from typing import NamedTuple


VID, PID, RELEASE = 0xCAFE, 0x4D12, 0x0202
PRODUCT = "Nod D1 C2"
SIZE = 32


class State(NamedTuple):
    locked: bool
    gate: bool
    permit: bool
    capture: bool
    muted: bool
    suspended: bool

    def confirmed(self, locked):
        active = not locked and self.capture and not self.muted
        return (not self.suspended and self.locked == locked
                and self.gate == self.permit == active)


def read_state(dev):
    # GET_REPORT requests a current snapshot instead of consuming potentially
    # stale periodic interrupt reports that predate the user's command.
    data = bytes(dev.get_input_report(0, SIZE + 1))
    if len(data) == SIZE + 1 and data[0] == 0:
        data = data[1:]  # some HIDAPI backends include the unnumbered ID
    if (len(data) != SIZE or data[:2] != b"N\x02" or data[7] != 0xC2
            or data[2] > 6 or data[3] > 60 or data[6] & ~4):
        raise ValueError("HID 回报长度、协议或 C2 版本不符")
    flags = data[4]
    return State(bool(flags & 64), bool(data[6] & 4), bool(flags & 1),
                 bool(flags & 2), bool(flags & 8), bool(flags & 128))


def check(hid, action, wait=time.sleep):
    rows = hid.enumerate(VID, PID)
    if len(rows) != 1:
        raise ValueError(f"发现 {len(rows)} 个匹配的 HID 接口，请仅连接一块 C2")
    row = rows[0]
    if (row.get("vendor_id") != VID or row.get("product_id") != PID
            or row.get("release_number") != RELEASE
            or row.get("product_string") != PRODUCT or not row.get("path")):
        raise ValueError("USB 设备身份或版本不符")
    dev = hid.device()
    dev.open_path(row["path"])
    try:
        if dev.get_product_string() != PRODUCT:
            raise ValueError("打开后的设备名称不符")
        state = read_state(dev)
        if action == "status":
            return state
        if action not in ("lock", "unlock") or state.suspended:
            raise ValueError("操作无效或设备已挂起")
        locked = action == "lock"
        # HIDAPI requires the zero report ID before the 32-byte payload.
        packet = (b"\x00N\x02\x05" + bytes([locked]) + b"LOCK").ljust(SIZE + 1, b"\x00")
        if dev.write(packet) != len(packet):
            raise OSError("HID 命令写入不完整")
        for _ in range(25):
            wait(0.04)
            state = read_state(dev)
            if state.confirmed(locked):
                return state
        raise OSError(f"锁定、门控或音频许可未确认，最后读回 {state}")
    finally:
        dev.close()


def self_test():
    """Exercise the same code without importing hid or enumerating real devices."""
    class Fake:
        def __init__(self, **changes):
            self.row = dict(vendor_id=VID, product_id=PID, release_number=RELEASE,
                            product_string=PRODUCT, path=b"test")
            self.row.update(changes)
            self.rows = [self.row]
            self.product = PRODUCT
            self.writes = []
            self.replies = [locked]
            self.written = SIZE + 1
            self.opened = False

        def enumerate(self, vendor, product):
            assert (vendor, product) == (VID, PID)
            return self.rows

        def device(self):
            return self

        def open_path(self, path):
            assert path == b"test"
            self.opened = True

        def close(self):
            self.opened = False

        def get_product_string(self):
            return self.product

        def get_input_report(self, number, size):
            assert self.opened and (number, size) == (0, 33)
            return list(self.replies.pop(0) if len(self.replies) > 1 else self.replies[0])

        def write(self, packet):
            self.writes.append(packet)
            return self.written

    def run(fake, action="unlock", reject=False, writes=0):
        try:
            result = check(fake, action, wait=lambda duration: None)
        except (ValueError, OSError):
            assert reject
        else:
            assert not reject
            if action != "status":
                assert result.confirmed(action == "lock")
        assert not fake.opened and len(fake.writes) == writes
        if writes:
            assert fake.writes == [b"\x00N\x02\x05" + bytes([action == "lock"]) + b"LOCK" + bytes(24)]

    def report(flags, gate=0):
        return bytes([78, 2, 0, 32, flags, 0, gate, 0xC2]) + bytes(24)

    locked, idle, live = report(64), report(0), report(3, 4)
    run(Fake(), "status")
    for name in ("vendor_id", "product_id", "release_number", "product_string", "path"):
        run(Fake(**{name: None}), reject=True)
    for count in (0, 2):
        fake = Fake()
        fake.rows *= count
        run(fake, reject=True)
    fake = Fake()
    fake.product = "Nod D1"
    run(fake, reject=True)
    for bad in (locked[:-1], locked + b"\x00", b"\x01" + locked,
                b"N\x01" + locked[2:], locked[:7] + b"\xB1" + locked[8:], report(128)):
        fake = Fake()
        fake.replies = [bad]
        run(fake, reject=True)
    fake = Fake()
    fake.written = 32
    run(fake, reject=True, writes=1)
    for action, replies, reject in (
        ("unlock", [locked, locked, b"\x00" + idle], False),
        ("unlock", [locked, report(2, 4), live], False),
        ("unlock", [locked, report(10)], False),
        ("unlock", [locked, report(2, 4)], True),
        ("unlock", [locked, locked], True),
        ("lock", [live, report(66, 4), report(66)], False),
        ("lock", [live, report(64, 4)], True),
        ("lock", [live, report(65)], True),
        ("lock", [live, locked[:-1]], True),
    ):
        fake = Fake()
        fake.replies = replies
        run(fake, action, reject, 1)
    print("PASS C2 identity, HID frames, session lock, gate and permit readback, timeouts (offline)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("status", "unlock", "lock"))
    parser.add_argument("--self-test", action="store_true", help="offline, no HID access")
    args = parser.parse_args()
    if args.self_test:
        if args.action or not __debug__:
            parser.error("请单独运行 --self-test，且不要使用 python -O")
        self_test()
        return 0
    if not args.action:
        parser.error("请选择 status、unlock 或 lock")
    try:
        import hid
        if args.action == "unlock":
            print("解锁后，已打开麦克风且未静音的应用可能立即收到声音。验收后请执行 lock。", flush=True)
        state = check(hid, args.action)
    except (ImportError, AttributeError):
        print('需要支持 GET_REPORT 的 hidapi，请运行 python -m pip install -U hidapi', file=sys.stderr)
        return 1
    except (ValueError, OSError, TypeError) as exc:
        print(f"无法确认麦克风状态。{exc}。如需确保停止拾音，请断开 USB。", file=sys.stderr)
        return 1
    print(PRODUCT, " ".join(f"{key}={int(value)}" for key, value in state._asdict().items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
