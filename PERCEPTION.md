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

## 知乎凭据配置
- service/zhihu_hot.py通过service/zhihu_auth.py读取知乎z_c0 Cookie；手动模式读取util/config.py的ZHIHU_AUTH。初始凭据配置位于default/spider Deployment的spider容器环境变量，更新后需等待滚动更新生效；凭据不得写入项目文档或提交。
- 2026-12-09 token更新：done。知乎预检HTTP 200、30条；滚动更新成功，新容器凭据与本次输入一致，实际ZhihuHot gRPC返回30条且error为空。记录不含凭据内容。
- 已确认决定：改用用户提供的独立账号，并在服务器上自动续期，不依赖本机或浏览器。新账号已通过热榜和refresh接口预检并切换Deployment配置。
- 自动续期实现与发布：done。使用已实测成功的web两步续期协议；启动及每6小时检查，到期前7天续期，失败至少6小时后再试。状态保存在ZHIHU_AUTH_STATE_PATH（默认/data/zhihu-auth/session.json），通过初始token摘要隔离账号，文件锁和原子替换处理并发，敏感文件600/目录700。失败告警仅写服务日志，未配置外部消息通知。
- 参考及验证入口：service/zhihu_auth.py（状态与续期）、service/zhihu_zse.py（请求编码）、tests/test_zhihu_auth.py（协议向量、失败路径、换号、并发和恢复）、README.md（运维配置）。36项相关测试通过，凭据处理独立审查无阻塞问题。
- 2026-12-09服务器真实验证：新账号经正式实现续期后Cookie变化，使用新Cookie返回30条热榜；状态写入/data现有持久卷，600/700权限正确，新管理器恢复同一Cookie并跳过未到期续期。
- 发布提交e9700873591aac6b27e1498f874b5071351d98e1；[镜像构建](https://github.com/NoahAmethyst/spider-server/actions/runs/48251037105)和[自动更新](https://github.com/NoahAmethyst/spider-server/actions/runs/48252733728)均成功。Deployment已启用ZHIHU_AUTO_REFRESH=true并配置上述状态路径。
- 线上Pod重建核验：spider-7554fbf77c-cmwjq就绪、重启0次，运行镜像sha256:ded8e243ba670fc479ff00743e9110da2f83c095af14dd980f90d4d53e4baed0；4个变更运行文件的摘要与发布源码一致。新Pod读到持久化已续期Cookie，与初始token不同且账号绑定正确；实际ZhihuHot gRPC返回30条，error为空。后续远期自动续期尚需随实际运行观察，非公开接口或身份验证变化仍可能需要人工介入。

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
