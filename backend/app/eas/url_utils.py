from urllib.parse import urlparse, urlunparse


def derive_eas_url(owa_url: str) -> str:
    """
    Convert an OWA URL to the standard EAS endpoint.
    https://mail.example.com/owa/  →  https://mail.example.com/Microsoft-Server-ActiveSync
    """
    parsed = urlparse(owa_url)
    return urlunparse((parsed.scheme, parsed.netloc, "/Microsoft-Server-ActiveSync", "", "", ""))
