# Migration guide

## 从历史 demo/包迁移

历史 API 仍受兼容层支持，但以下行为有意修复：

| 项目 | 历史行为 | 当前行为 |
| --- | --- | --- |
| `time_out` | 示例使用 `30000`，底层却可能按秒处理 | 兼容层明确按毫秒处理；现代 API 按秒处理 |
| TLS | 某些 Python 3 示例创建不校验证书的 SSLContext | 默认使用 `ssl.create_default_context()` 校验证书和主机名 |
| 网络异常 | 返回 `(None, None, None)`，丢失根因 | 抛出 `ApiGatewayTransportError` 并保留原异常链 |
| JSON | 签名时和发送时可能分别序列化 | 只序列化一次，MD5 针对同一组字节 |
| Query | 手工 `split("=")`，空值或值中含 `=` 会出错 | 使用标准 URL 解析，保留空值和重复键 |
| 默认参数 | 多个 Request 共享同一个 Header 字典 | 每个 Request 独立保存 Header |
| 签名算法 Header | 部分 fork 定义但未发送 | 始终发送并签名 `X-Ca-Signature-Method` |
| HTTP 状态 | 返回三元组 | 现代 API 返回带辅助方法的 `ApiGatewayResponse` |

## 最小改动：继续使用旧接口

安装本包后，原始 `aliyun.api.gateway.sdk` 导入可保持不变。使用 `com.aliyun...` 的项目也有兼容入口。

注意：兼容层不再吞掉网络异常。依赖 `(None, None, None)` 的调用方需要改为捕获
`ApiGatewayTransportError`。

## 推荐改动：使用现代接口

```python
from aliyun_api_gateway import ApiGatewayClient, ApiGatewayRequest

client = ApiGatewayClient("https://example.com", "app-key", "app-secret", timeout=30)
request = ApiGatewayRequest("POST", "/v1/items", json_body={"name": "test"})
response = client.send(request)
response.raise_for_status()
```

字段对应关系：

| 旧接口 | 现代接口 |
| --- | --- |
| `Request(host=...)` | `ApiGatewayClient(base_url=...)` |
| `Request(url=...)` | `ApiGatewayRequest(path=...)` |
| `time_out=30000` | `timeout=30` |
| `set_body(dict)` + JSON Content-Type | `json_body=dict` |
| `set_body(dict)` + Form Content-Type | `form=dict` |
| `set_body(bytes)` | `body=bytes` |
| `(status, headers, body)` | `ApiGatewayResponse` |
