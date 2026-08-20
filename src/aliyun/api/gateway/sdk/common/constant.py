"""Constants retained for source compatibility with the Alibaba Cloud demo."""

from aliyun_api_gateway.constants import (
    ACCEPT as HTTP_HEADER_ACCEPT,
)
from aliyun_api_gateway.constants import (
    APPLICATION_JSON as CONTENT_TYPE_JSON,
)
from aliyun_api_gateway.constants import (
    APPLICATION_OCTET_STREAM as CONTENT_TYPE_STREAM,
)
from aliyun_api_gateway.constants import (
    CONTENT_MD5 as HTTP_HEADER_CONTENT_MD5,
)
from aliyun_api_gateway.constants import (
    CONTENT_TYPE as HTTP_HEADER_CONTENT_TYPE,
)
from aliyun_api_gateway.constants import (
    DATE as HTTP_HEADER_DATE,
)
from aliyun_api_gateway.constants import (
    FORM_URLENCODED as CONTENT_TYPE_FORM,
)
from aliyun_api_gateway.constants import (
    X_CA_KEY,
    X_CA_NONCE,
    X_CA_SIGNATURE,
    X_CA_SIGNATURE_HEADERS,
    X_CA_SIGNATURE_METHOD,
    X_CA_TIMESTAMP,
)

HTTP_HEADER_USER_AGENT = "User-Agent"
HTTP = "http"
HTTPS = "https"
GET = "GET"
POST = "POST"
PUT = "PUT"
DELETE = "DELETE"
HEAD = "HEAD"
HEADER = HEAD
PATCH = "PATCH"
OPTIONS = "OPTIONS"
CONTENT_TYPE_XML = "application/xml"
CONTENT_TYPE_TEXT = "text/plain"
FORM = "FORM"
STREAM = "STREAM"

# The misspelled symbol existed in one community fork.
X_CA_SIGNATURE_Method = X_CA_SIGNATURE_METHOD

SYSTEM_HEADERS = (
    X_CA_SIGNATURE,
    X_CA_SIGNATURE_HEADERS,
    X_CA_TIMESTAMP,
    X_CA_NONCE,
    X_CA_KEY,
    X_CA_SIGNATURE_METHOD,
)
HTTP_HEADERS = (
    HTTP_HEADER_ACCEPT,
    HTTP_HEADER_CONTENT_MD5,
    HTTP_HEADER_CONTENT_TYPE,
    HTTP_HEADER_USER_AGENT,
    HTTP_HEADER_DATE,
)
HTTP_PROTOCOL = (HTTP, HTTPS)
HTTP_METHOD = (GET, POST, PUT, DELETE, HEAD, PATCH, OPTIONS)
CONTENT_TYPE = (
    CONTENT_TYPE_FORM,
    CONTENT_TYPE_STREAM,
    CONTENT_TYPE_JSON,
    CONTENT_TYPE_XML,
    CONTENT_TYPE_TEXT,
)
BODY_TYPE = (FORM, STREAM)
