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
- 发布：done（2026-10-15）。修复提交ed5c691a5131830644eb80b5bbea0e21ad9199a0已推送origin/master；[镜像构建](https://github.com/NoahAmethyst/spider-server/actions/runs/38688814440)与[自动更新](https://github.com/NoahAmethyst/spider-server/actions/runs/38688906913)均成功。
- 线上核验：default/spider的新Pod为spider-5c9b4979bb-kptcg，Ready、重启0次。运行镜像摘要为sha256:560537fc43f615c371f0cdfb9964abe74abbcbd6ceb4400292d55de1e7e96efe；容器内service/d36kr.py的SHA256为da0bba5e56d7d4bdc1332c07d814d4edca4b8fc7d65dcd2aa1b9a81585559f26，与修复源码一致。
- 对容器内实际运行的127.0.0.1:9090发送gRPC请求：D36KrHot返回10条且error为空，rank连续；size=3返回3条。未验证外部客户端的展示名称；RPC名称保持兼容。
- 项目整体目标、非目标、需求清单和优先级待确认。
