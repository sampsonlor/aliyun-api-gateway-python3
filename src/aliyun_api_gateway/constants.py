"""Protocol constants used by Alibaba Cloud API Gateway APP authentication."""

ACCEPT = "Accept"
CONTENT_MD5 = "Content-MD5"
CONTENT_TYPE = "Content-Type"
DATE = "Date"

X_CA_KEY = "X-Ca-Key"
X_CA_NONCE = "X-Ca-Nonce"
X_CA_SIGNATURE = "X-Ca-Signature"
X_CA_SIGNATURE_HEADERS = "X-Ca-Signature-Headers"
X_CA_SIGNATURE_METHOD = "X-Ca-Signature-Method"
X_CA_TIMESTAMP = "X-Ca-Timestamp"

HMAC_SHA256 = "HmacSHA256"
HMAC_SHA1 = "HmacSHA1"

APPLICATION_JSON = "application/json"
APPLICATION_OCTET_STREAM = "application/octet-stream"
FORM_URLENCODED = "application/x-www-form-urlencoded"

BASE_SIGNATURE_HEADERS = frozenset(
    {ACCEPT.lower(), CONTENT_MD5.lower(), CONTENT_TYPE.lower(), DATE.lower()}
)
PROTECTED_AUTH_HEADERS = frozenset(
    {
        X_CA_KEY.lower(),
        X_CA_NONCE.lower(),
        X_CA_SIGNATURE.lower(),
        X_CA_SIGNATURE_HEADERS.lower(),
        X_CA_SIGNATURE_METHOD.lower(),
        X_CA_TIMESTAMP.lower(),
    }
)
