"""XML-RPC Bully election node with periodic leader heartbeats."""
import argparse
import datetime
import threading
import time
from http.client import HTTPConnection
from socketserver import ThreadingMixIn
from xmlrpc.client import ServerProxy, Transport
from xmlrpc.server import SimpleXMLRPCServer


class TimeoutTransport(Transport):
    def __init__(self, timeout=0.8):
        super().__init__()
        self.timeout = timeout

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


class ThreadedXMLRPCServer(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True
    allow_reuse_address = True


class Node:
    def __init__(self, node_id, count, base_port, host, log_path):
        self.node_id = node_id
        self.count = count
        self.base_port = base_port
        self.host = host
        self.log_path = log_path
        self.leader = None
        self.lock = threading.RLock()
        self.log_lock = threading.Lock()
        self.election_lock = threading.Lock()
        self.election_running = False
        self.stop_event = threading.Event()

    def log(self, message):
        stamp = datetime.datetime.now().isoformat(timespec="milliseconds")
        with self.log_lock, open(self.log_path, "a", encoding="utf-8") as output:
            output.write(f"{stamp} node={self.node_id} {message}\n")

    def peer(self, peer_id):
        return ServerProxy(
            f"http://{self.host}:{self.base_port + peer_id}",
            transport=TimeoutTransport(), allow_none=True
        )

    def ping(self, sender_id):
        self.log(f"RECEIVED HEARTBEAT from node={sender_id}")
        return {"alive": True, "leader": self.leader}

    def election(self, sender_id):
        self.log(f"RECEIVED ELECTION from node={sender_id}")
        if sender_id < self.node_id:
            threading.Thread(target=self.start_election, daemon=True).start()
        return True

    def coordinator(self, candidate_id):
        with self.lock:
            if self.leader is None or candidate_id >= self.leader:
                self.leader = candidate_id
        self.log(f"RECEIVED COORDINATOR leader={candidate_id}")
        return True

    def become_leader(self):
        with self.lock:
            self.leader = self.node_id
        self.log("BECAME LEADER")
        for peer_id in range(self.count):
            if peer_id == self.node_id:
                continue
            try:
                self.log(f"SENT COORDINATOR to node={peer_id}")
                self.peer(peer_id).coordinator(self.node_id)
            except Exception as error:
                self.log(f"COORDINATOR delivery to node={peer_id} failed: {error}")
        return True

    def start_election(self):
        with self.election_lock:
            if self.election_running or self.stop_event.is_set():
                return
            self.election_running = True
        threading.Thread(target=self._run_election, daemon=True).start()

    def _run_election(self):
        retry = False
        try:
            self.log("STARTED ELECTION")
            higher_responded = False
            for peer_id in range(self.node_id + 1, self.count):
                try:
                    self.log(f"SENT ELECTION to node={peer_id}")
                    if self.peer(peer_id).election(self.node_id):
                        higher_responded = True
                        self.log(f"RECEIVED OK from node={peer_id}")
                except Exception as error:
                    self.log(f"ELECTION to node={peer_id} failed: {error}")
            if not higher_responded:
                self.become_leader()
            else:
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and not self.stop_event.is_set():
                    with self.lock:
                        if self.leader is not None and self.leader > self.node_id:
                            return
                    time.sleep(0.1)
                with self.lock:
                    has_higher_leader = self.leader is not None and self.leader > self.node_id
                if not has_higher_leader:
                    retry = True
        finally:
            with self.election_lock:
                self.election_running = False
        if retry and not self.stop_event.is_set():
            threading.Timer(0.2, self.start_election).start()

    def monitor(self):
        missed = 0
        while not self.stop_event.wait(1.0):
            with self.lock:
                leader = self.leader
            if leader == self.node_id:
                missed = 0
                continue
            try:
                response = self.peer(leader).ping(self.node_id) if leader is not None else None
                if response and response.get("alive"):
                    missed = 0
                else:
                    missed += 1
            except Exception:
                missed += 1
                self.log(f"MISSED HEARTBEAT leader={leader} count={missed}")
            if missed >= 3:
                self.log(f"HEARTBEAT TIMEOUT leader={leader}; starting election")
                missed = 0
                self.start_election()

    def serve(self):
        server = ThreadedXMLRPCServer(
            (self.host, self.base_port + self.node_id),
            allow_none=True, logRequests=False
        )
        server.register_function(self.ping, "ping")
        server.register_function(self.election, "election")
        server.register_function(self.coordinator, "coordinator")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.log(f"LISTENING port={self.base_port + self.node_id}")
        threading.Thread(target=self.monitor, daemon=True).start()
        if self.node_id == self.count - 1:
            time.sleep(0.2)
            self.become_leader()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop_event.set()
            server.shutdown()
            self.log("STOPPED")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int, required=True)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--base-port", type=int, default=9000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--log", default="election_log.txt")
    args = parser.parse_args()
    if not 0 <= args.id < args.count:
        parser.error("--id must be between zero and count minus one")
    Node(args.id, args.count, args.base_port, args.host, args.log).serve()


if __name__ == "__main__":
    main()
