# 项目知识

## 概览
Python gRPC 服务，提供新闻、热榜、壁纸等数据抓取接口。
依据：README.md、protocol/spider.proto、server/server.py。

## 主题索引
- README.md：支持能力概览，了解项目时阅读。
- protocol/spider.proto：RPC 和消息契约，调整接口时阅读。
- server/server.py：请求处理与错误返回，排查接口时阅读。
- service/d36kr.py：36氪来源与解析，排查36氪数据时阅读。
- tests/test_d36kr.py、tests/fixtures/d36kr_recent.html：36氪解析和 RPC 回归测试，以及真实页面文章结构样本。
- requirements.txt、Dockerfile：依赖与容器运行环境。
- .github/workflows/：构建与更新 Pod 流程，执行发布前核对。

## 当前任务状态
- 36氪空结果原因排查：done。
- 证据：2026-10-15 来源页 HTTP 200，含10篇文章；旧选择器匹配0项。
  用真实 HTML 复现原函数及 RPC 方法，列表为空且 error 为空。
- 已确认决定：采用“36氪出海热榜”名称，以 https://letschuhai.com/recent/ 最新文章为数据源；按页面顺序返回标题、绝对链接和从1开始的序号，保留现有 RPC 契约。
- 最新 HTML 适配：done。真实页面文章结构与合成异常样本的9项新增回归测试通过；全量86项测试通过；实抓返回10条，RPC处理的size=3返回3条且error为空；独立代码审查无阻塞问题。
- 发布：in progress。用户已授权实现、测试、提交及发布；目标为origin/master的既有GitHub Actions流程和default命名空间spider部署。
- 项目整体目标、非目标、需求清单和优先级待确认。
