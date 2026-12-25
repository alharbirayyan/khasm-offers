"""Real small websites on this computer, with made-up certificates."""
import http.server, pathlib, ssl, tempfile, threading, unittest
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

from collector.certs import ROOTS, mark, trusted

DIR, NOW = pathlib.Path(tempfile.mkdtemp()), datetime.now(timezone.utc)


def make(name, by=None, ca=True, days=30, link=None):
    key, subject = ec.generate_private_key(ec.SECP256R1()), x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    b = (x509.CertificateBuilder().subject_name(subject).issuer_name(by[0].subject if by else subject).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(NOW - timedelta(60)).not_valid_after(NOW + timedelta(days))
         .add_extension(x509.BasicConstraints(ca, None), True))
    if not ca:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False)
    if link:
        b = b.add_extension(x509.AuthorityInformationAccess([x509.AccessDescription(x509.AuthorityInformationAccessOID.CA_ISSUERS, x509.UniformResourceIdentifier(link))]), False)
    return b.sign(by[1] if by else key, hashes.SHA256()), key


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=str(DIR))

    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a):
        pass


def serve(chain=None, key=None):
    s = Server(("127.0.0.1", 0), Quiet)
    if chain:
        f = DIR / f"{s.server_port}.pem"
        f.write_bytes(b"".join(c.public_bytes(Encoding.PEM) for c in chain) + key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(f)
        s.socket = ctx.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_port


class Certs(unittest.TestCase):
    def test_websites(self):
        plain = serve()
        root, other = make("Good root"), make("Unknown root")
        mid = make("Middle", root)
        (DIR / "mid.der").write_bytes(mid[0].public_bytes(Encoding.DER))
        (DIR / "other.der").write_bytes(other[0].public_bytes(Encoding.DER))
        (DIR / "roots.pem").write_bytes(root[0].public_bytes(Encoding.PEM))
        def ask(site, *more):
            return trusted("localhost", serve([site[0], *more], site[1]), DIR / "roots.pem")[0]
        self.assertIs(ask(make("a", mid, False), mid[0]), True)
        self.assertIs(ask(make("b", mid, False, link=f"http://127.0.0.1:{plain}/mid.der")), True)      # the website forgot the middle one
        self.assertIs(ask(make("c", other, False, link=f"http://127.0.0.1:{plain}/other.der")), False)  # a root offered by a website is never accepted
        self.assertIs(ask(make("d", mid, False, days=-1), mid[0]), False)                                # out of date
        self.assertIs(trusted("localhost", 1, DIR / "roots.pem")[0], None)

    def test_marks(self):
        f = [{"pdf": "https://bad/x.pdf"}, {"pdf": "https://good/x.pdf", "outside": True}, {"pdf": "https://down/x.pdf", "outside": True}, {"pdf": None, "strips": [["https://bad/1.jpg", 3]]}, {"pdf": None, "outside": True}]
        mark(f, lambda h: ({"bad": False, "good": True, "down": None}[h], ""))
        self.assertEqual([x.get("outside", False) for x in f], [True, False, True, True, True])

    def test_list(self):
        self.assertGreater(ROOTS.read_text("utf-8").count("BEGIN CERTIFICATE"), 100)


if __name__ == "__main__":
    unittest.main()
