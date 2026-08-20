# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-08-20

### Added

- Modern typed client with separate signing and transport stages.
- HmacSHA256 and HmacSHA1 authentication.
- Correct Query/Form canonicalization, duplicate-key handling, and UTF-8 encoding.
- Exact-byte Content-MD5 generation for JSON, text, and binary bodies.
- Verified TLS, custom CA, and client-certificate support.
- Structured responses and explicit transport/HTTP exceptions.
- Compatibility imports for `aliyun.api.gateway.sdk` and `com.aliyun.api.gateway.sdk`.
- Test suite, type checks, linting, package build validation, and GitHub Actions publishing.

[Unreleased]: https://github.com/sampsonlor/aliyun-api-gateway-python3/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/sampsonlor/aliyun-api-gateway-python3/releases/tag/v0.1.0
