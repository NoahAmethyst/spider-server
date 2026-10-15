# 项目规则

## Dev environment tips
- Python gRPC 抓取服务，依赖见 requirements.txt，入口为 main.py。
- 仓库主目录存在 .venv；Dockerfile 使用 Python 3.11.2 Alpine。
- 标准开发 Python 版本待确认。

## Dev Rules
- 服务实现位于 service/，RPC 处理位于 server/server.py。
- 接口定义位于 protocol/spider.proto。
- 项目知识入口为 PERCEPTION.md。

## Testing instructions
- 已有 tests/test_bing_daily_img.py，使用 pytest。
- 完整测试范围和标准验证命令待确认。

## PR instructions
- 现有 CI 对 master 的 push 和 pull_request 构建并推送镜像。
- 构建成功后另有更新 Pod 的工作流。
- PR 审核要求待确认；CI 配置不代表提交或部署授权。
