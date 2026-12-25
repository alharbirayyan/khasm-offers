"""Would the app on a phone trust the website of each flyer?

app_roots.pem is the same list of trusted authorities that the app carries (app/res/raw/mozilla_roots.pem).
If a website cannot be trusted with it, the flyer is marked "outside": the app then opens the shop's own page
instead of an error. The mark goes away by itself when the certificate is good again. Checks are never switched off.
"""
import pathlib, socket, ssl, urllib.request
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, pkcs7

ROOTS = pathlib.Path(__file__).with_name("app_roots.pem")


def issuer(cert):
    """The next certificate up, from the address written in this one. The app does the same when a website forgets to send it."""
    try:
        info = cert.extensions.get_extension_for_class(x509.AuthorityInformationAccess).value
    except x509.ExtensionNotFound:
        return None
    for d in info:
        if d.access_method == x509.AuthorityInformationAccessOID.CA_ISSUERS and d.access_location.value.startswith("http"):
            raw = urllib.request.urlopen(d.access_location.value, timeout=20).read(200_000)
            for load in (x509.load_der_x509_certificate, x509.load_pem_x509_certificate, lambda b: pkcs7.load_der_pkcs7_certificates(b)[0]):
                try:
                    return load(raw)
                except ValueError:
                    pass
    return None


def trusted(host, port=443, roots=ROOTS):
    """(True, ""), (False, why), or (None, why) if the website could not be reached."""
    def connect(ctx):
        with socket.create_connection((host, port), timeout=20) as s, ctx.wrap_socket(s, server_hostname=host) as t:
            return t.getpeercert(True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(roots)
    try:
        connect(ctx)
        return True, ""
    except ssl.SSLCertVerificationError as e:
        why = e.verify_message
    except OSError as e:
        return None, str(e)
    try:
        look = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # only to read the certificate itself, nothing is downloaded with this
        look.check_hostname, look.verify_mode = False, ssl.CERT_NONE
        cert, extra = x509.load_der_x509_certificate(connect(look)), []
        for _ in range(4):
            cert = issuer(cert)
            if cert is None or cert.issuer == cert.subject:  # a root must come from the list, never from a website
                break
            extra.append(cert.public_bytes(Encoding.PEM).decode())
        if extra:
            ctx.load_verify_locations(cadata="".join(extra))
            connect(ctx)
            return True, ""
    except ssl.SSLCertVerificationError as e:
        why = e.verify_message
    except (OSError, ValueError) as e:
        return None, str(e)
    return False, why


def mark(flyers, check=trusted):
    seen = {}
    for f in flyers:
        links = [f["pdf"]] if f.get("pdf") else [s[0] for s in f.get("strips") or []]
        if not links:
            continue
        hosts = {urlsplit(u).hostname for u in links}
        for h in hosts - seen.keys():
            seen[h] = check(h)
            print(f"certificate of {h}: {({True: 'good', False: 'NOT TRUSTED BY THE APP', None: 'not checked'})[seen[h][0]]} {seen[h][1]}".rstrip())
        got = [seen[h][0] for h in hosts]
        if False in got:
            f["outside"] = True
        elif None not in got:
            f.pop("outside", None)
